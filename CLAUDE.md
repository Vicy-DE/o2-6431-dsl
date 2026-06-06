# CLAUDE.md — Project guide for the O2 Box 6431 OpenWrt build

This repo builds an **OpenWrt** firmware for the **O2 Box 6431** (internal model
**Arcadyan VGV7510KW22**, Lantiq xRX200 / VR9), with a **vectoring-capable VDSL2
firmware** baked into the image for German Annex B lines.

It is a build/ops project, not application code: Markdown docs, a `build.sh`
wrapper, a DSL-firmware extractor (`extract_dsl_fw.py`), a reproducible
`diffconfig`, and pre-built images under `output/`.

> History: the docs and scripts here were originally drafted with GitHub Copilot.
> There were never any Copilot *config* files (no `.github/copilot-instructions.md`,
> no `.vscode/`). "Porting to Claude" meant adding this guide and correcting the
> AI-generated inaccuracies — see the changelog at the bottom.

## The live device (read this before flashing anything)

There is a **real router in service** that this repo targets:

| Fact | Value |
|---|---|
| LuCI / SSH | `http://192.168.178.116/cgi-bin/luci/` — user `root` (password not stored here; keep it in your password manager) |
| SSH host key | `ssh-ed25519 SHA256:Z5oHIZPaEyIp4IgIhvjkaAafPe3VdmOwHUVpUSimtGs` |
| Current OS | OpenWrt **24.10.5** r29087 (upgraded 2026-06-06 from 23.05.2) |
| Flash layout | **NOR** (`board_name: arcadyan,vgv7510kw22-nor`) — U-Boot installed, `sysupgrade`-capable. No BRN/brnboot migration needed. |
| **Network lifeline** | `radio0` is a **WiFi *station*** (`mode 'sta'`, iface `wwan`) joined to upstream **"FRITZ!Box 6340 Cable"** (`encryption sae-mixed`). The box gets its IP by DHCP over that link — that's why it's `…116`. |

**⚠ The WiFi-client uplink is the ONLY way to reach the box.** It is not an AP;
there is no wired management path in use. If a flash drops or fails to
re-establish that STA association, the device falls off the network and needs
physical/serial recovery. Therefore:

- Any rebuilt image **must** include the WiFi driver + WPA3-SAE supplicant so the
  STA reconnects: `kmod-rt2800-pci`, `rt2800-pci-firmware`, `wpad-basic-mbedtls`
  (basic/mini wpad without SAE will NOT reconnect to `sae-mixed`).
- The uplink is extended to the LAN ports by **`relayd`** (baked into the image):
  the `Bridge` interface (`proto 'relay'`, networks `lan`+`wwan`) makes the box a
  relay bridge / WiFi repeater. In 24.10 the `relayd` package ships only the daemon
  + init script (no `/lib/netifd/proto/relay.sh`), so netifd shows the `Bridge`
  interface as `NO_DEVICE` — that is **cosmetic**; the relayd init script reads the
  `proto relay` interface and runs `relayd -I br-lan -I phy0-sta0 -B -D` itself.
- Always `sysupgrade` **keeping config** (do **not** pass `-n`) so
  `/etc/config/wireless` + `/etc/config/network` survive.
- DSL is **not** in use on this box right now (uplink is the cable Fritz!Box), so
  the flash does not risk a live internet line — only the WiFi lifeline.

Non-interactive SSH from Windows (the host key prompt can't be answered headless):

```powershell
plink -ssh -batch -hostkey SHA256:Z5oHIZPaEyIp4IgIhvjkaAafPe3VdmOwHUVpUSimtGs `
  -pw "<root-password>" root@192.168.178.116 "<command>"
```

## Building

OpenWrt only builds on Linux. This machine uses **WSL (Debian)** with a prepared
tree at **`~/openwrt`** (user `layer`): v24.10.5, feeds installed, toolchain
already built. Builds are therefore **incremental (minutes)**, not the 1–3 h
first-build.

```bash
wsl bash -lc 'cd ~/openwrt && make defconfig && make -j"$(nproc)"'
```

### ⚠ WSL gotcha: sanitize PATH or the build fails at the very end

WSL appends the Windows `PATH`, which contains a *relative* fragment
(`Files/Git/mingw64/bin`, from `C:\Program Files\Git\…`). GNU `find -execdir`
(used in the final rootfs timestamp step of `package/install`) **refuses to run**
with a relative entry in `PATH`, so the build dies right before producing images,
with a misleading `package/install Error 1`. Always build with a clean PATH:

```bash
wsl bash -lc 'export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin; \
  cd ~/openwrt && make -j"$(nproc)"'
```

(Permanent fix: set `appendWindowsPath=false` under `[interop]` in `/etc/wsl.conf`,
then `wsl --shutdown`.)

Never build on the `/mnt/c` Windows mount (case-insensitive + slow). Don't build
as root. Don't `make clean` (wipes the prebuilt toolchain → hours to rebuild).

### Output

Built images land in `~/openwrt/bin/targets/lantiq/xrx200/` and are copied to
`./output/`. The one we flash:

- `openwrt-lantiq-xrx200-arcadyan_vgv7510kw22-nor-squashfs-sysupgrade.bin`

Fits easily: the NOR `firmware` partition is `0xF60000` = 15,728,640 B (~15 MiB);
the image is ~8.8 MiB. ("Make it fit" was only ever a constraint for the 7 MiB
**BRN** image, which this NOR device does not use.)

## DSL vectoring firmware (the "permanent" part)

The custom package **`package/firmware/dsl-vrx200-vectoring-fw`** (in the
`~/openwrt` tree) bakes the extracted Fritz!Box 7490 firmware
(**v5.9.1.4 / 5.9.0.D**, Annex B + vectoring) into the squashfs at
**`/lib/firmware/vdsl.bin`**. This is the permanent solution: the firmware is part
of the image and survives reboots/sysupgrades — no manual `scp` or runtime
download.

To make the DSL daemon use it, point the config at that exact path:

```
config dsl 'dsl'
    option firmware '/lib/firmware/vdsl.bin'
```

The raw binary is also in `output/vr9-B-dsl.bin`, and standalone `.ipk`s are in
`output/` for installing on stock OpenWrt images.

## Telephony / fax (the "Faxinator" analog FXS port)

The 6431 has 3 Lantiq FXS ports. The fax machine plugs into **FON1 = `LANTIQ/1`**.
asterisk bridges it to the FRITZ!Box 7490 over SIP with a **T.38** fax gateway.

> **Flash-RAM limit:** a full image with asterisk baked in is ~14 MB and will NOT
> sysupgrade on this 62 MB-RAM box (sysupgrade holds the image in RAM during its
> pivot → OOM/watchdog reset). So we flash a **slim ~8.5 MB image** (firmwares +
> kmods only, no LuCI/asterisk → see `diffconfig`) and add asterisk with **opkg**
> afterwards (writes incrementally, no RAM spike):
>
> ```
> opkg update
> opkg install asterisk-chan-lantiq asterisk-res-fax-spandsp asterisk-codec-alaw asterisk-chan-sip
> sed -i 's/^noload = chan_sip.so/load = chan_sip.so/' /etc/asterisk/modules.conf   # default noloads it
> ```
> Use **chan_sip**, not pjsip (pjproject libs overflow the ~7 MB overlay).

Config lives in `config/asterisk/` (`lantiq.conf`, `sip.conf`, `extensions.conf`).
Remaining manual step: create a **LAN/IP-Telefon** on the 7490 for number 3100374,
put its SIP user/pass into `sip.conf`, `asterisk -rx "sip reload"`, and check
`sip show registry` = Registered. asterisk runs fine on the box (~26 MB RAM free).

## Flash procedure (NOR sysupgrade, keep config)

```bash
# 1. Back up config first (busybox here has no base64/od/scp — dump as text)
plink ... root@192.168.178.116 'for f in /etc/config/*; do echo "## $f"; cat "$f"; done' > backups/all-etc-config.txt

# 2. Stage image (scp/pscp is blocked by this dropbear — stream via plink stdin):
#    PowerShell: Start-Process plink -ArgumentList ...,'cat > /tmp/sysupgrade.bin' -RedirectStandardInput <img> -Wait
#    then verify: plink ... "sha256sum /tmp/sysupgrade.bin"

# 3. Flash KEEPING config (no -n).
plink ... root@192.168.178.116 "sysupgrade /tmp/sysupgrade.bin"

# 4. Box reboots, STA re-associates, DHCP → reachable again at …116
```

> **Compat gate (23.05 → 24.10):** the lantiq target bumped compat 1.0 → 1.1
> (swconfig→DSA). `sysupgrade` refuses by default and asks you to wipe config.
> **Do NOT pass `-n`** (that wipes the WiFi lifeline). This box was already on DSA
> (`br-lan` + named ports, no `swconfig`), so a forced keep-config upgrade
> (`sysupgrade -F /tmp/sysupgrade.bin`) was safe and the STA re-associated with the
> same DHCP lease. dropbear host keys are preserved across sysupgrade, so the
> pinned `-hostkey` keeps working. A same-major (23.05.x) flash needs no `-F`.

## Doc map

- `README.md` — overview + build + flashing summary
- `QUICKSTART.md` — copy/paste build
- `FLASHING.md` — BRN (first install) and NOR (U-Boot/serial) flashing detail
- `DSL_FIRMWARE.md` — DSL firmware versions, extraction, German Annex B config
- `extract_dsl_fw.py` — extracts VRX200 DSL fw from a Fritz!Box `.image`

## Changelog (Copilot → Claude cleanup)

- Added this `CLAUDE.md`.
- Corrected the claim that `ltq-vdsl-vr9-vectoring-fw-installer` was removed in
  24.10 — it is still present and builds in 24.10.5.
- Reconciled the DSL firmware path: the baked-in vectoring fw is at
  `/lib/firmware/vdsl.bin` (was inconsistently `vr9-B-dsl.bin` /
  `lantiq-vrx200-b.bin` across docs).
- Documented the real device state (already NOR; WiFi-STA uplink) and the WSL
  PATH build gotcha.
