# faxterix — rebuild recipe

`faxterix` is the stock OpenWrt `asterisk` package **renamed and built with two
upstream couplings cut**, so the resulting `.ipk`s drop OpenSSL (~3.6 MB) and
pjproject (~2.0 MB) while *gaining* a working RTP engine.

It is a **separate package name** (`faxterix`, `faxterix-chan-sip`, …) so that
`opkg upgrade` can never silently replace it with the official OpenSSL/pjproject
build. It declares `PROVIDES:=asterisk` + `CONFLICTS:=asterisk`, and installs the
**same runtime layout** (`/usr/sbin/asterisk`, `/etc/asterisk/*`,
`/etc/init.d/asterisk`) — so configs, the init script and `asterisk -rx` all keep
working unchanged.

## How it is packaged

Copy the feed package into your own tree so the feed stays pristine:

```bash
cp -a feeds/telephony/net/asterisk            package/faxterix-pkg
cp -a feeds/telephony/net/asterisk-chan-lantiq package/faxterix-chan-lantiq
```

In `package/faxterix-pkg/Makefile`:

```diff
-PKG_NAME:=asterisk
+PKG_NAME:=faxterix
 PKG_SOURCE:=asterisk-$(PKG_VERSION).tar.gz
+# the tarball still unpacks to asterisk-<ver>
+PKG_BUILD_DIR:=$(BUILD_DIR)/asterisk-$(PKG_VERSION)
```

and in the base `Package/$(PKG_NAME)` block add:

```
  PROVIDES:=asterisk
  CONFLICTS:=asterisk
```

In `package/faxterix-chan-lantiq/Makefile`:

```diff
-PKG_NAME:=asterisk-chan-lantiq
+PKG_NAME:=faxterix-chan-lantiq
-  DEPENDS:=+asterisk +kmod-ltq-vmmc
+  DEPENDS:=+faxterix +kmod-ltq-vmmc
```

> Renaming `PKG_NAME` renames every sub-package via `$(PKG_NAME)-…`, but the
> **installed file names are literal** in the Makefile (line ~522
> `install/sbin,$(1),asterisk`), so the binary stays `/usr/sbin/asterisk`.

## The three size edits

Apply these to `package/faxterix-pkg/Makefile`.

### 1. Remove the OpenSSL dependency

```diff
-  DEPENDS:=+ASTERISK_LIBXSLT_SUPPORT:libxslt +libstdcpp +jansson +libcap +libedit +libopenssl +libsqlite3 +libuuid +libxml2 +zlib
+  DEPENDS:=+ASTERISK_LIBXSLT_SUPPORT:libxslt +libstdcpp +jansson +libcap +libedit +libsqlite3 +libuuid +libxml2 +zlib
```

### 2. Drop `res_crypto` (the only always-on module needing OpenSSL)

```diff
 AST_EMB_MODULES:=\
 	app_dial app_echo app_macro app_playback \
 	func_callerid func_logic func_strings func_timeout \
-	pbx_config res_crypto res_timing_timerfd
+	pbx_config res_timing_timerfd
```

### 3. Stop configure finding OpenSSL, and decouple RTP from pjproject

Add to `CONFIGURE_ARGS` (next to `--without-pjproject-bundled`):

```
	--without-ssl \
	--without-crypto \
```

Remove the pjproject deps from the RTP module:

```diff
-$(eval $(call BuildAsteriskModule,res-rtp-asterisk,RTP stack,Asterisk RTP stack.,+libpjsip +libpjmedia +libpjnath +libpjsip-simple +libpjsip-ua +libpjsua +libpjsua2,rtp.conf,res_rtp_asterisk,,))
+$(eval $(call BuildAsteriskModule,res-rtp-asterisk,RTP stack,Asterisk RTP stack.,,rtp.conf,res_rtp_asterisk,,))
```

…and stop `res-rtp-asterisk` from forcing `--with-pjproject`:

```diff
-ifeq ($(CONFIG_PACKAGE_$(PKG_NAME)-pjsip)$(CONFIG_PACKAGE_$(PKG_NAME)-res-pjproject)$(CONFIG_PACKAGE_$(PKG_NAME)-res-rtp-asterisk),)
+ifeq ($(CONFIG_PACKAGE_$(PKG_NAME)-pjsip)$(CONFIG_PACKAGE_$(PKG_NAME)-res-pjproject),)
 CONFIGURE_ARGS+= \
 	--without-pjproject
```

> Do **not** patch `#define DO_SSL` in `include/asterisk/iostream.h` — it is
> already wrapped in `#if defined(HAVE_OPENSSL)`. Steps 1+3 are sufficient.

### Build

Select as modules (`=m`) so the image is untouched, and make sure
`faxterix-pjsip` / `faxterix-res-pjproject` stay **unselected** (otherwise
`--with-pjproject` comes back):

```
CONFIG_PACKAGE_faxterix=m
CONFIG_PACKAGE_faxterix-chan-lantiq=m
CONFIG_PACKAGE_faxterix-chan-sip=m
CONFIG_PACKAGE_faxterix-res-rtp-asterisk=m
CONFIG_PACKAGE_faxterix-res-fax=m
CONFIG_PACKAGE_faxterix-res-fax-spandsp=m
CONFIG_PACKAGE_faxterix-codec-alaw=m
```

```bash
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
make defconfig
make package/faxterix-pkg/compile package/faxterix-chan-lantiq/compile -j"$(nproc)"
```

### Verify the result

```bash
grep -E "HAVE_OPENSSL|HAVE_CRYPTO|HAVE_PJPROJECT" \
  build_dir/target-mips_24kc_musl/asterisk-20.8.1/include/asterisk/autoconfig.h
# -> must print nothing

readelf -d .../res/res_rtp_asterisk.so | grep NEEDED
# -> only libgcc_s + libc
```

Built artifacts are collected in `output/faxterix/` with `install.sh`.
