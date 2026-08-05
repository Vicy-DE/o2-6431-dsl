# faxterix — rebuild recipe

`faxterix` is not a separate source package: it is the **stock OpenWrt `asterisk`
package built with two upstream couplings cut**, so the resulting `.ipk`s drop
OpenSSL (~3.6 MB) and pjproject (~2.0 MB) while *gaining* a working RTP engine.

Apply these three edits to `feeds/telephony/net/asterisk/Makefile` in an
OpenWrt 24.10.5 tree, then build.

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
`asterisk-pjsip` / `asterisk-res-pjproject` stay **unselected** (otherwise
`--with-pjproject` comes back):

```
CONFIG_PACKAGE_asterisk=m
CONFIG_PACKAGE_asterisk-chan-lantiq=m
CONFIG_PACKAGE_asterisk-chan-sip=m
CONFIG_PACKAGE_asterisk-res-rtp-asterisk=m
CONFIG_PACKAGE_asterisk-res-fax=m
CONFIG_PACKAGE_asterisk-res-fax-spandsp=m
CONFIG_PACKAGE_asterisk-codec-alaw=m
```

```bash
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
make defconfig
make package/feeds/telephony/asterisk/{clean,compile} -j"$(nproc)"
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
