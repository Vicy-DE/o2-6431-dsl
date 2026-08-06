# Two-box design: DSL+VPN box · Fax+DECT box

**Built and measured 2026-08-05.** Splitting the roles across two boxes removes the
16 MiB squeeze entirely — each device gets the full ~7.1 MiB overlay for one job.

---

## 0. Headline finding — the fax setup could not pass media (now fixed)

The stock-asterisk install had **no RTP engine at all**:

```
res_rtp_asterisk.so   -> MISSING
asterisk -rx "rtp show settings"  -> No such command
libpj*                -> not installed
```

SIP **registration** worked (pure signalling, which is all that had ever been
verified), but a real call would have failed at media setup. The reason it was
never installed: in stock OpenWrt, `asterisk-res-rtp-asterisk` hard-depends on the
**pjproject** libraries (~2.0 MB) — the very thing that overflowed the overlay.

**faxterix fixes exactly this**, and comes out smaller than the broken setup.

> **DEPLOYED 2026-08-06.** `faxterix` is installed and running on the live box.
> `res_rtp_asterisk.so … Running`, `rtp show settings` responds (ports 10000–20000),
> the SIP trunk is `Registered` / peer `OK (8 ms)`, fax reports
> `SEND RECEIVE T.38 G.711 GATEWAY`, `libcrypto` confirmed absent, and the overlay
> dropped from **6,424 KiB (88 %) to 4,988 KiB (68 %)**.

---

## 1. faxterix — a slimmed asterisk (BUILT, verified)

Two upstream couplings were cut in the OpenWrt package:

| Change | Why it is safe |
|---|---|
| `--without-ssl --without-crypto` | `DO_SSL` is already wrapped in `#if defined(HAVE_OPENSSL)`; core is fully guarded (`tcptls.c` 10, `iostream.c` 11 guards) and **`chan_sip.c` has 0 SSL references**. We use plain SIP on the LAN — no TLS, no SRTP. SIP digest auth is MD5 from asterisk's own code. |
| drop `res_crypto` from `AST_EMB_MODULES` | It is the only always-on module needing OpenSSL (IAX2 RSA keys — unused here). |
| decouple `res-rtp-asterisk` from pjproject | pjproject is an *optional* `<use>` in `res_rtp_asterisk.c`, behind **35 `#ifdef HAVE_PJPROJECT`** blocks, providing only ICE/STUN/TURN NAT traversal — pointless on a LAN. OpenWrt's Makefile forced `--with-pjproject` merely because the module was selected. |

**Verified after the build:**

```
autoconfig.h : HAVE_OPENSSL / HAVE_CRYPTO / HAVE_PJPROJECT  -> none defined
asterisk     : NEEDED = libasteriskssl, libxml2, libsqlite3, libjansson,
               libuuid, libcap, libedit, libstdc++, libgcc, libc   (no libcrypto/libssl)
res_rtp_asterisk.so : NEEDED = libgcc, libc only                   (no pjproject)
```

### Footprint

| | apparent | on JFFS2 overlay | RTP? |
|---|---|---|---|
| Current stock-asterisk set | 13,652 KiB | **6,424 KiB** (88 % full) | ❌ none |
| **faxterix set** | **10,630 KiB** | **~5,000 KiB** | ✅ works |

Dropped: `libopenssl3` **3,630 KiB** + pjproject libs **2,050 KiB**.
Result: **~1.4 MiB smaller *and* functional**, leaving ~2.3 MiB free instead of 872 KiB.

Deliverable: `output/faxterix/` (11 .ipk, 1,477,375 B total) + `install.sh`.

---

## 2. Can the Gigaset N510 run in parallel with the fax? — **Yes**

```
 FRITZ!Box 7490 (192.168.178.1)
        ▲  chan_sip: OUTBOUND registration  ("faxinator" trunk)
        │
 ┌──────┴───────────────────────────────────────┐
 │  Fax box — asterisk (faxterix)               │
 │    chan_lantiq ── LANTIQ/1 ──► FAX machine   │
 │    chan_sip (REGISTRAR) ◄── N510 IP PRO      │
 │                              └─ DECT ×4      │
 └──────────────────────────────────────────────┘
```

asterisk runs **both roles on the same chan_sip and the same port 5060**:
outbound registrant to the 7490, and registrar for the N510's accounts
(`host=dynamic`). Registration direction is per-peer — this is ordinary asterisk.

**Requirements, all satisfied by faxterix:**

| Need | Status |
|---|---|
| RTP engine for handset audio | ✅ `res_rtp_asterisk` (this is *the* fix) |
| `bridge_simple` — two-party bridging | ✅ included |
| G.711a codec (N510 does alaw/ulaw/G.726/G.722) | ✅ `codec_alaw` |
| `app_dial` | ✅ embedded in base |
| SIP registrar for handsets | ✅ native to chan_sip |
| TLS/SRTP | ❌ not needed on LAN → **OpenSSL removal does not affect the N510** |
| RAM | 1 trunk + 4 peers ≈ negligible (~26 MB free) |

**Parallelism is real:** the fax on `LANTIQ/1` and a DECT call are separate
channels. The ceiling is the FRITZ!Box/ISP external-line limit (typically 2
simultaneous external calls), not asterisk.

**Critical dialplan rule:** route inbound by **dialed number**, so voice never
lands on the fax. The current dialplan sends *any* number to `LANTIQ/1` — that
must change once handsets exist. See `config/asterisk/extensions-with-dect.conf`:
fax DID → `LANTIQ/1` with `FAXOPT(gateway)=yes`; everything else → handsets;
internal 100 = fax, 101–104 = handsets. Handset peers set `faxdetect=no`.

> **Simpler alternative worth considering:** register the N510 **directly to the
> FRITZ!Box 7490** as IP telephones. Zero asterisk involvement, works today. Only
> take the asterisk route if you intend to retire the 7490.

---

## 3. DSL box — DSL + OpenVPN server

The official images ship **no DSL support at all** (verified: 24.10.5
`config.buildinfo` has no `ltq-vdsl-*`/`dsl-vrx200-*`; device packages are only
`kmod-rt2800-pci, wpad-basic-mbedtls, kmod-usb-dwc2, kmod-ltq-tapi, kmod-ltq-vmmc, iwinfo`).
`output/dsl-bundle/dsl-vr9-bundle_1.0-r1_all.ipk` is a meta-package that pulls the
whole VR9 xDSL stack from the official feed and installs the vectoring firmware,
plus a `uci-defaults` snippet that points the daemon at `/lib/firmware/vdsl.bin`.

It deliberately **omits** `dsl-vrx200-firmware-xdsl-a` + `-b-patch` (~1.15 MB of
*non-vectoring* firmware) — redundant once `vdsl.bin` is present.

### OpenVPN server — use the mbedTLS build

`openvpn-mbedtls` is ~180 KB and depends on `kmod-tun` + `libmbedtls`, **which the
image already carries for WPA3/wpad** — so it costs essentially nothing extra.
Do **not** use `openvpn-openssl`: it would drag in the same `libopenssl3`
(3,630 KiB) that we just removed from asterisk.

```sh
opkg install openvpn-mbedtls luci-app-openvpn   # luci-app only if LuCI present
```

### DSL box budget

| Item | Overlay cost |
|---|---|
| DSL stack + vectoring fw (bundle) | ~1,300 KiB |
| `openvpn-mbedtls` + `kmod-tun` | ~250 KiB |
| VPN keys/certs, config | ~50 KiB |
| **Total** | **~1,600 KiB of 7,296 KiB** |

**Leaves ~5.6 MiB free** — comfortable, and you can keep the **stock image with
LuCI** on this box.

---

## 4. Final allocation

| | **DSL box** | **Fax box** |
|---|---|---|
| Image | stock 24.10.5 (LuCI included), ~8.25 MiB | slim custom, 8.25 MiB (no LuCI) |
| Installed | `dsl-vr9-bundle` + `openvpn-mbedtls` | `faxterix` (11 ipk) |
| Overlay used | ~1.6 MiB / 7.1 MiB | ~5.0 MiB / 7.1 MiB |
| Free | **~5.6 MiB** | **~2.3 MiB** |
| Roles | VDSL2 vectoring, PPPoE, router, **OpenVPN server**, LuCI | FXS fax (T.38), SIP trunk, **N510 DECT registrar** |

Both fit with real headroom. The one-box squeeze — where LuCI and asterisk were
~150 KiB from coexisting — disappears once the roles are split.

---

## 5. Caveats

* **Upgrade-safe by name.** The packages are named `faxterix*` and declare
  `PROVIDES:=asterisk` + `CONFLICTS:=asterisk`, so `opkg upgrade` cannot silently
  swap in the official OpenSSL/pjproject build. To *deliberately* revert, remove
  `faxterix` and `opkg install asterisk`.
* **Deployed, but not yet call-tested.** Installed and verified running on the box
  (modules loaded, trunk registered, T.38 advertised). **No fax has actually been
  sent or received yet** — end-to-end T.38 also depends on the far side. Note the
  previous setup could never have passed a call at all (no RTP engine), so this is
  the first configuration capable of being tested.
* **`libasteriskssl.so` is still linked.** That is asterisk's own thin shim, not
  OpenSSL; with `HAVE_OPENSSL` undefined it contains no crypto. `libcrypto`/`libssl`
  are genuinely absent from the box.
* **The N510 is not purchased.** Handset compatibility is per model (see
  `DECT_HARDWARE.md`); the two "Gigaset" handsets on the 7490 have never been
  identified.
* Rebuild recipe for faxterix lives in `package/faxterix/README.md`.
