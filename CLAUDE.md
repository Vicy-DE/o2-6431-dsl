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

The mechanism is subtler than "Windows PATH has a relative entry" — the imported
PATH is entirely *absolute*, but ~29 of its entries **contain spaces** (e.g.
`/mnt/c/Program Files/Git/mingw64/bin`). **OpenWrt then breaks them itself**:
`include/toplevel.mk` + `rules.mk` "sanitize" `PATH` by swapping `:` for spaces,
filtering through make's `$(filter-out …)` (which word-splits on all whitespace)
and rejoining with `:` — so each space becomes a new separator and ~51 *relative*
entries appear, the first being `Files/Git/mingw64/bin`. GNU `find -execdir` (used
in the final rootfs timestamp step of `package/install`, `include/rootfs.mk`)
**refuses to run** with a relative entry in `PATH`, so the build dies right before
producing images with a misleading `package/install Error 1`.

> Don't bother hunting the bad entry with `echo $PATH | tr : '\n' | grep -v '^/'` —
> it finds nothing: the *login* PATH is clean, make manufactures the relative
> entries at build time.

Always build with a clean, **space-free** PATH:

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

Fits easily: the NOR `firmware` partition is `0xF60000` = **16,121,856 B**
(15,744 KiB = 15.375 MiB) — confirmed by `mtd3: 00f60000 … "firmware"` in
`/proc/mtd` and `reg = <0x80000 0xf60000>` in the device's DTS. Note OpenWrt caps
the *image* below that: `IMAGE_SIZE := 15232k` (15,597,568 B) in
`target/linux/lantiq/image/vr9.mk`, and `check-size` deletes anything larger. The
deployed slim image is 8,651,897 B. ("Make it fit" was only ever a constraint for
the 7 MiB **BRN** image — `IMAGE_SIZE := 7168k` = 7,340,032 B — which this NOR
device does not use.)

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

The 6431 has **2** Lantiq FXS channels (not 3): one XWAY SLIC120 (PEF 42068), a
dual-channel SLIC, and `chan_lantiq` is built with `TAPI_AUDIO_PORT_NUM_MAX 2`.
Only **one line is functional** — o2's manual lists "1 analoge Nebenstelle" and
marks the second socket "Leitung 2: ohne Funktion". The fax plugs into the **F
jack of Leitung 1** = **`LANTIQ/1`**. (The nine `/dev/vmmc10`–`18` nodes are 1
control node + 8 generic driver slots, a compile-time constant — they are *not* a
port count; that is what misled the old docs and the OpenWrt wiki into "3x FXS".)
Do **not** set `channels` > 2 in `lantiq.conf`: it is `atoi()`-parsed and unclamped,
so a bigger value overruns the fixed `ch_fd[2]`/`ch_led[2]` arrays.
asterisk bridges it to the FRITZ!Box 7490 over SIP with a **T.38** fax gateway.

> **Flash size limit:** a full image with asterisk baked in is 14,419,065 B and
> would not sysupgrade on this box — 3/3 attempts rebooted onto the old image even
> though the image was valid (`sysupgrade -T` passed, sha256 verified on the box,
> fits the partition). Treat the cause as **unconfirmed memory pressure, not a
> proven OOM**: `MemTotal` is 51,856 kB (~50.6 MiB — the `mem=62M` cmdline value is
> only nominal) with no swap, and `/tmp` is a 25.3 MiB tmpfs, so the staged image is
> RAM-resident (27% of RAM) until `mtd` streams it out; memory is the only factor
> that scales with image size (~9 MB images flashed first try). But note sysupgrade
> does *not* duplicate the image at the pivot (`supivot()` `mount -o move`s the same
> `/tmp`), and the "Watchdog has previously reset the system" log line is a latched
> xRX200 RCU bit that is never cleared — it is *not* per-boot evidence. So we flash a
> **slim 8,651,897 B image** (firmwares + kmods only, no LuCI/asterisk → see
> `diffconfig`) and add asterisk with **opkg** afterwards (writes incrementally into
> the overlay, no large RAM-resident file):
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
