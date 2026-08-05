# O2 Box 6431 — OpenWrt Project Documentation

**Status:** live and in service · **Verified:** 2026-08-05 against the running device,
the OpenWrt 24.10.5 source tree, and upstream sources.

This is the authoritative reference for this project. Every factual claim below was
fact-checked (see [§12 Verification](#12-verification-record)); statements that the
older docs got wrong are called out in [§11 Corrections](#11-corrections-what-the-old-docs-got-wrong).

---

## 1. What this project is

A build/ops project — **not** application code — that produces an **OpenWrt** firmware
image for the **O2 Box 6431** (internal model **Arcadyan VGV7510KW22**, Lantiq xRX200 /
VR9), with:

* a **vectoring-capable VDSL2 firmware** baked into the image for German Annex B lines,
* a **WiFi-client (STA) uplink + relayd** repeater bridge as the box's only network path,
* an **analog fax line ("Faxinator")** on the built-in FXS port via asterisk with a T.38 gateway,
* a **phone LED** that lights during an active call.

Repo contents: Markdown docs, a `build.sh` wrapper, a DSL-firmware extractor
(`extract_dsl_fw.py`), a reproducible `diffconfig`, a custom OpenWrt package under
`package/firmware/`, device configs under `config/asterisk/`, and pre-built images in
`output/` (git-ignored).

> **History.** The original docs/scripts were drafted with GitHub Copilot. There were
> never any Copilot *config* files (no `.github/copilot-instructions.md`, no `.vscode/`).
> "Porting to Claude" meant adding a project guide and correcting AI-generated
> inaccuracies — several of which were only caught by the 2026-08-05 audit.

---

## 2. Hardware reference

| Property | Value |
|---|---|
| Device / model | O2 Box 6431 (`o2 Box 6431` as reported by the firmware) |
| Internal model | Arcadyan VGV7510KW22 |
| Architecture | MIPS, big-endian (`mips_24kc`) |
| SoC | Lantiq XWAY **VRX288** (xRX200 / "VR9") v1.1 / v1.2 — this unit is **rev 1.2** |
| CPU | MIPS **34Kc** @ 500 MHz — **one core**, *not* dual-core (see note) |
| RAM | **64 MiB DDR2 installed**; kernel ceiling 62 MiB; `MemTotal` ≈ 50.6 MiB (see §2.1) |
| Flash | 16 MiB NOR (MXIC MX29GL128EL) |
| WiFi | Ralink/MediaTek RT3062F, 802.11b/g/n 2T2R (2.4 GHz only) |
| DSL | Lantiq **VRX208** (VDSL2 / ADSL2+) |
| Ethernet | 4× LAN (`lan1`–`lan4`, DSA) + 1× WAN (IC+ IP101A) |
| USB | 1× USB 2.0 |
| Phone | **2× FXS channels max, 1 usable line** — one XWAY **SLIC120** (PEF 42068), dual-channel (see §2.2) |
| OpenWrt target / subtarget | `lantiq` / `xrx200` |
| Profiles | `arcadyan_vgv7510kw22-brn` (initial flash) · `arcadyan_vgv7510kw22-nor` (this box) |
| Supported since | OpenWrt 18.06.0 |

> **CPU — "dual core" is wrong.** The 34Kc implements the MIPS **MT ASE** (2 VPEs /
> hardware threads sharing one pipeline and caches). This device boots with
> `nosmp maxvpes=1 maxtcs=1`, so Linux sees a single CPU (`/proc/cpuinfo` has one
> `processor : 0`, `core : 0`, BogoMIPS 331.77). **VPE1 plus 2 MB of RAM**
> (`vpe1_load_addr=0x83e00000 vpe1_mem=2M`) are reserved for the Lantiq **VMMC voice
> firmware that drives the FXS port** — i.e. the "second core" is what makes telephony
> work. Device databases listing "2 × 500 MHz" are counting VPEs; OpenWrt's ToH derives
> that field from the number of `processor:` blocks.

### 2.1 RAM — three different numbers, don't mix them up

| Number | Value | Meaning |
|---|---|---|
| Physically installed | **64 MiB** DDR2 | `mem=62M` + `vpe1_mem=2M`; DT declares `memory@0 { reg = <0x0 0x4000000>; }` |
| Kernel ceiling | **62 MiB** | hardcoded `bootargs` in the board DTSI; the top 2 MiB are carved out for VPE1 (and, with `nosmp`, simply unused) |
| `MemTotal` | **51,856 kB ≈ 50.6 MiB** | what Linux actually manages after the resident kernel image + page metadata |
| Free at runtime | `MemFree` 10,388 kB / **`MemAvailable` 3,252 kB** | measured on the live box with asterisk + relayd resident |

`MemTotal` (≈50.6 MiB) is the number that matters for flashing — **not** 62 or 64. There
is **no swap**, and `/tmp` is a tmpfs capped at half of `MemTotal` (**25.3 MiB**).

### 2.2 FXS / telephony ports — 2 channels, 1 usable line

The board carries **one XWAY SLIC120 (PEF 42068 V V1.2)**, a **dual-channel** SLIC, so
**2 FXS channels** is the hardware maximum — `chan_lantiq` is likewise compiled with
`TAPI_AUDIO_PORT_NUM_MAX 2`. Only **one line is documented as functional**: o2's manual
specifies *"1 analoge Nebenstelle"* and labels the second TAE socket
*"Leitung 2: ohne Funktion"* (Leitung 1's **F** and **N** jacks are two jacks on that one
line). The fax therefore plugs into the **F jack of Leitung 1** = **`LANTIQ/1`**.

* With `channels = 2` in `lantiq.conf`, the driver opens `/dev/vmmc10` (device control)
  plus `/dev/vmmc11` and `/dev/vmmc12` = `LANTIQ/1` and `LANTIQ/2`.
* **Do not raise `channels` above 2** — the value is `atoi()`-parsed and never clamped, so
  a larger number overruns the fixed `ch_fd[2]` / `ch_led[2]` arrays.
* The nine nodes `/dev/vmmc10`–`/dev/vmmc18` are 1 control node + 8 generic driver slots
  (`VMMC_MAX_CH_NR 8`, a compile-time constant shared across Lantiq SoCs). **They say
  nothing about how many physical ports the board has** — this is what misled the older
  docs (and the OpenWrt wiki) into claiming "3× FXS".

---

## 3. Flash layout

From `/proc/mtd` on the live device, cross-checked against
`vr9_arcadyan_vgv7510kw22-nor.dts` (`reg = <0x80000 0xf60000>;`):

| mtd | Offset | Size (hex) | Size | Name |
|---|---|---|---|---|
| mtd0 | `0x000000` | `0x020000` | 128 KiB | `board_config` (MAC, WiFi calibration) |
| mtd1 | `0x020000` | `0x060000` | 384 KiB | `uboot` |
| mtd2 | `0x060000` | `0x020000` | 128 KiB | `u-boot-env` |
| mtd3 | `0x080000` | **`0xF60000`** | **15,744 KiB = 16,121,856 B (15.375 MiB)** | `firmware` (kernel + rootfs) |
| mtd4 | — | `0x3218AF` | 3,283,631 B | `kernel` (dynamic, inside `firmware`) |
| mtd5 | — | `0xC3E751` | 12,838,225 B | `rootfs` (dynamic, inside `firmware`) |
| mtd6 | — | `0x720000` | 7,471,104 B (7,296 KiB ≈ 7.1 MiB) | `rootfs_data` → JFFS2 `/overlay` |

128 + 384 + 128 + 15,744 KiB = **16,384 KiB = exactly 16 MiB** ✓

> **Two different "size limits" — both real:**
> * **Partition size:** `0xF60000` = **16,121,856 B** (15,744 KiB) — the physical `firmware` mtd.
> * **Image cap:** OpenWrt enforces `IMAGE_SIZE := 15232k` (**15,597,568 B**) for the NOR
>   profile in `target/linux/lantiq/image/vr9.mk` — 512 KiB below the partition — and
>   `check-size` **deletes** any sysupgrade image that exceeds it.
> * The **BRN** profile is capped at `IMAGE_SIZE := 7168k` = **7,340,032 B = exactly 7 MiB**.
>   Our package set overflows this, so no BRN factory image is produced (build warns
>   *"Image file … is too big: 12662794 > 7340032"*). Irrelevant here — this box boots NOR.

---

## 4. The live device (state as of 2026-08-05)

| Fact | Value |
|---|---|
| Address | `192.168.178.116` — LuCI removed in the slim image; access is **SSH only** |
| SSH host key | `ssh-ed25519 SHA256:Z5oHIZPaEyIp4IgIhvjkaAafPe3VdmOwHUVpUSimtGs` |
| Credentials | user `root` — **password not stored in this repo**; keep it in your password manager |
| OS | OpenWrt **24.10.5** `r29087-d9c5716d1d`, kernel **6.6.119**, rootfs squashfs |
| Board | `arcadyan,vgv7510kw22-nor` — NOR, U-Boot installed, `sysupgrade`-capable |
| Uptime | 59 days (since the 2026-06-06 slim-image flash) — no unplanned reboots |
| Storage | `/rom` 5.3 MiB (squashfs) · `/overlay` 7.1 MiB, **6.3 MiB used, 872 KiB free (88 %)** |
| Uplink | WiFi **station** on `phy0-sta0`, −54 dBm, ch 11, HT20, 144.4 Mbit/s |

**Non-interactive SSH from Windows** (the host-key prompt can't be answered headless):

```powershell
plink -ssh -batch -hostkey SHA256:Z5oHIZPaEyIp4IgIhvjkaAafPe3VdmOwHUVpUSimtGs `
  -pw "<root-password>" root@192.168.178.116 "<command>"
```

> `/overlay` is **88 % full**. asterisk + its libraries consume most of it. Before
> installing anything else, check `df /overlay` — there is under 1 MiB of headroom.

---

## 5. Network architecture — the WiFi lifeline

```
 [FRITZ!Box 6340 Cable]  ← 2.4 GHz WPA3/sae-mixed →  [O2 Box 6431]
   192.168.178.1                                      phy0-sta0 = wwan (DHCP .116)
   DHCP + DNS + NTP                                       │  relayd -B -D
                                                     br-lan (lan1..lan4)
```

* `radio0` is a **station (client)**, not an AP: `mode 'sta'`, `network 'wwan'`,
  SSID `FRITZ!Box 6340 Cable`, `encryption 'sae-mixed'`.
* `wwan` gets **192.168.178.116** by DHCP from `192.168.178.1` (lease 864,000 s), which is
  also its gateway, DNS and NTP server.
* There is **no AP and no wired uplink in use**; `wan` is `proto 'pppoe'` with placeholder
  credentials (`username`/`password`) and no `pppoe-wan` device exists — DSL is **not in
  service**.

**⚠ This WiFi-client link is the ONLY way to reach the box.** If a flash fails to
re-establish the STA association, the device is unreachable and needs physical/serial
recovery. Therefore:

* Any image **must** include `kmod-rt2800-pci`, `rt2800-pci-firmware` and
  **`wpad-basic-mbedtls`**. The `-mbedtls`/`-openssl`/`-wolfssl` variants get
  `CONFIG_SAE=y`; plain `wpad-basic` and `wpad-mini` **do not** and cannot join a
  `sae-mixed` network.
* Always `sysupgrade` **keeping config** — never pass `-n`.

### 5.1 relayd (the repeater bridge)

The `Bridge` interface (`proto 'relay'`, networks `lan` + `wwan`) extends the WiFi uplink
to the LAN ports. Verified running:

```
/usr/sbin/relayd -I br-lan -I phy0-sta0 -B -D
```

> **Cosmetic gotcha:** OpenWrt 24.10's `relayd` package ships **only** the daemon and its
> init script — there is **no `/lib/netifd/proto/relay.sh`** (`/lib/netifd/proto/` contains
> only `dhcp.sh`, `dhcpv6.sh`, `ppp.sh`). netifd therefore reports the `Bridge` interface as
> `NO_DEVICE`/down. **This is harmless** — the relayd init script reads the `proto relay`
> section from `/etc/config/network` itself and launches the daemon. Don't "fix" it.

---

## 6. Building

OpenWrt builds only on Linux. This machine uses **WSL (Debian)** with a prepared tree at
**`~/openwrt`** (user `layer`): v24.10.5, feeds installed, toolchain already built — so
rebuilds are **incremental (minutes)**, not the 1–3 h first build.

```bash
wsl bash -lc 'export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin; \
  cd ~/openwrt && make defconfig && make -j"$(nproc)"'
```

Rules: never build on `/mnt/c` (case-insensitive + slow) · never build as root · never
`make clean` (wipes the prebuilt toolchain → hours).

### 6.1 ⚠ The WSL PATH trap — sanitize PATH or the build dies at the last step

The real mechanism is subtler than "Windows PATH has a relative entry":

1. WSL imports the Windows `PATH` (`appendWindowsPath` defaults to `true`). Every imported
   entry is **absolute** — but **29 of ~63 contain spaces**, e.g.
   `/mnt/c/Program Files/Git/mingw64/bin`.
2. **OpenWrt then breaks them itself.** `include/toplevel.mk` and `rules.mk` "sanitize"
   `PATH` by swapping `:` for spaces, filtering through make's `$(filter-out …)` (which
   word-splits on *all* whitespace), then rejoining with `:`. Each space becomes a new
   separator: 63 entries become 114, of which **51 are now relative** — the first being
   `Files/Git/mingw64/bin`. `rules.mk` exports that mangled `PATH` to every recipe.
3. `include/rootfs.mk` runs `find … -mindepth 1 -execdir touch -hcd "@$(SOURCE_DATE_EPOCH)" "{}" +`
   for reproducible timestamps, and **GNU find refuses `-execdir` when `PATH` holds a
   relative entry**:

```
find: The relative path 'Files/Git/mingw64/bin' is included in the PATH environment
variable, which is insecure in combination with the -execdir action of find.
make[1]: *** [package/Makefile:102: package/install] Error 1
```

So the build dies **right before producing images**, with a misleading
`package/install Error 1`.

> **Don't** try to hunt the bad entry with `echo $PATH | tr : '\n' | grep -v '^/'` — it
> finds nothing, because the *login* PATH is clean. make manufactures the relative entries
> at build time. Fix it by exporting a clean, **space-free** PATH (above), or permanently
> with `appendWindowsPath=false` under `[interop]` in `/etc/wsl.conf` + `wsl --shutdown`.

### 6.2 Image strategy — slim image + opkg, and why

| Image | Size | Fate |
|---|---|---|
| Full (LuCI + asterisk baked in) | **14,419,065 B** (13.75 MiB) | ❌ never flashed successfully (3/3 attempts) |
| **Slim (deployed)** | **8,651,897 B** (8.25 MiB) | ✅ flashed first try |
| — sha256 | `d6e4791124f3c9531e764a6f247cac0fc3101fe2121441e14aa4ac342deb0b7d` | |

The full image is *valid* (`sysupgrade -T` passed, sha256 verified on the box, and it fits
the partition with 1.62 MiB spare) — yet three attempts (one over SSH, two detached with
`setsid`) all rebooted back onto the untouched old image.

> **Cause: unconfirmed memory pressure — not a proven OOM.** Be precise here, because the
> obvious story is wrong:
> * The box has `MemTotal` 51,856 kB with **no swap**, and `/tmp` is a **25.3 MiB tmpfs**
>   (half of RAM). The staged image is RAM-resident and unswappable from staging until
>   `mtd` streams it out — 13.75 MiB ≈ **27 % of total RAM**.
> * Memory is the only factor that scales with image size: the ~9 MB images flashed first
>   try, the 13.75 MB one failed 3/3. OpenWrt's sysupgrade has **no free-memory pre-flight
>   check**, so it fails silently.
> * But sysupgrade does **not** duplicate the image at the ramfs pivot — `supivot()`
>   `mount -o move`s the same `/tmp`, and `default_do_upgrade` streams `get_image … | mtd write -`.
> * And the `"Watchdog has previously reset the system"` log line is **not** evidence for
>   any particular boot — it's a latched xRX200 RCU reset-status bit that `lantiq_wdt` never
>   clears. A failed stage2 produces this clean revert by itself, since PID 1 `upgraded`
>   holds the watchdog open and reboots whenever stage2 exits non-zero.
> * The exact failure point was never captured (`/tmp` is wiped on reboot; the persistent
>   `/root/su.log` never reached flash).

**Practical rule:** keep the flashed image small; add heavy userspace with `opkg`
afterwards, which writes incrementally into the overlay with no large RAM-resident file.

### 6.3 `diffconfig`

The committed `diffconfig` reproduces the **slim** image. It is deliberately tiny — the
WiFi driver, wpad, DSL kmods and voice kmods are **device-profile defaults** and don't need
listing:

```
CONFIG_TARGET_lantiq=y
CONFIG_TARGET_lantiq_xrx200=y
CONFIG_TARGET_MULTI_PROFILE=y
CONFIG_TARGET_DEVICE_lantiq_xrx200_DEVICE_arcadyan_vgv7510kw22-brn=y
CONFIG_TARGET_DEVICE_lantiq_xrx200_DEVICE_arcadyan_vgv7510kw22-nor=y
CONFIG_PACKAGE_dsl-vrx200-vectoring-fw=y
CONFIG_PACKAGE_relayd=y
```

**Prerequisite:** `dsl-vrx200-vectoring-fw` is a **custom package** — copy
`package/firmware/dsl-vrx200-vectoring-fw/` into the tree and drop
`output/vr9-B-dsl.bin` in as `files/vdsl.bin` before `make defconfig`.

---

## 7. DSL vectoring firmware

The custom package **`package/firmware/dsl-vrx200-vectoring-fw`** installs the extracted
FRITZ!Box 7490 firmware to **`/lib/firmware/vdsl.bin`**, baked into the squashfs. Verified
on the device: the file exists (**908,916 B**), is **not** in `/overlay/upper` (i.e. it is
embedded in the read-only image, surviving reboots and sysupgrades), and package
`dsl-vrx200-vectoring-fw 5.9.1.4-r1` is installed.

To use it, point the DSL config at that exact path:

```
config dsl 'dsl'
    option annex 'b'
    option firmware '/lib/firmware/vdsl.bin'
```

> **⚠ Hash/size discrepancy in `DSL_FIRMWARE.md` and `extract_dsl_fw.py`.** Those files
> document release `5.9.1.4.0.7-5.9.0.D.0.2` as **908,888 B / SHA1 `ab8aeaf0…31e3`**. The
> firmware this project actually ships (`output/vr9-B-dsl.bin`, and `/lib/firmware/vdsl.bin`
> on the box) is **908,916 B / SHA1 `44bea59174182a6b257f71dd81434fa366ae95b0`** — 28 bytes
> larger, different hash. **The version is nonetheless correct**: `strings` on the shipped
> binary yields exactly `F!V2@(#)5.9.1.4.0.7` and `F!V2@(#)5.9.0.D.0.2`. So it is the right
> firmware release in a slightly different container/extraction, and the documented
> hash/size simply do not describe our file. Don't use `extract_dsl_fw.py`'s
> `KNOWN_HASHES` to validate it — it will not match.

**Not used here:** `ltq-vdsl-vr9-vectoring-fw-installer` (v6.8.6-r4) is still present in
24.10.5 and is in fact installed on the box, but it fetches/extracts Speedport firmware at
runtime — we don't rely on it, because our firmware is baked in.

---

## 8. Telephony — the "Faxinator" analog fax line

A physical fax machine plugs into **Leitung 1 (F jack)** = **`LANTIQ/1`**, and asterisk
bridges it to the FRITZ!Box 7490 over SIP with a **T.38** fax gateway.

**Verified working on 2026-08-05:**

| Component | State |
|---|---|
| asterisk | **20.8.1**, installed via **opkg into `/overlay`** (not embedded), enabled at boot |
| `chan_lantiq.so` | Running — FXS/TAPI |
| `chan_sip.so` | Running (deprecated upstream, but light) |
| `res_fax.so` + `res_fax_spandsp.so` | Running |
| SIP registration | `192.168.178.1:5060` user **`faxinator`** → **Registered** |
| SIP peer | `fritzbox/faxinator` → **OK (11 ms)** |
| Fax capabilities | Spandsp: **SEND RECEIVE T.38 G.711 GATEWAY** |

### 8.1 Why chan_sip and not pjsip

pjsip pulls the pjproject libraries (~3 MB) and **overflowed the ~7 MiB overlay** — the
install failed part-way. `chan_sip` is ~200 KB and still does SIP + T.38. Note
`/etc/asterisk/modules.conf` ships `noload = chan_sip.so`; it must be flipped to
`load = chan_sip.so` (already done — line 48 on the box).

### 8.2 Install recipe (after a fresh slim flash)

```sh
opkg update
opkg install asterisk-chan-lantiq asterisk-res-fax-spandsp asterisk-codec-alaw asterisk-chan-sip
sed -i 's/^noload = chan_sip.so/load = chan_sip.so/' /etc/asterisk/modules.conf
# copy config/asterisk/{lantiq,sip,extensions}.conf to /etc/asterisk/ and fill in FB_USER/FB_PASS
uci set asterisk.general.enabled='1'; uci commit asterisk
/etc/init.d/asterisk enable && /etc/init.d/asterisk restart
```

The kernel side needs nothing: `kmod-ltq-tapi`, `kmod-ltq-vmmc` and the voice firmware
(`/lib/firmware/voice_ar9_firmware.bin`, 533,152 B, plus `vr9_bbd_fxs.bin` coefficients)
are **embedded in the image**, so there are no vermagic/ABI mismatches.

### 8.3 FRITZ!Box side (one-time, manual)

On `http://fritz.box` → *Telefonie → Telefoniegeräte → Neues Gerät → Telefon →
LAN/WLAN (IP-Telefon)*: create a device, set a SIP username + password, assign the fax
number (3100374) for incoming **and** outgoing. Put those credentials into
`/etc/asterisk/sip.conf` (`FB_USER`/`FB_PASS` placeholders in the repo copy), then
`asterisk -rx "sip reload"`.

### 8.4 Dialplan

```
[from-fritzbox]              ; inbound → ring the fax
exten => _X.,1,NoOp(Inbound to fax ${EXTEN})
 same => n,Dial(LANTIQ/1,60)
 same => n,Hangup()

[from-fxs]                   ; fax dials out → via the FRITZ!Box trunk
exten => _X.,1,NoOp(Outbound fax ${EXTEN})
 same => n,Dial(SIP/${EXTEN}@fritzbox,90)
 same => n,Hangup()
```

`faxdetect=yes` + `t38pt_udptl=yes,redundancy` on the `[fritzbox]` peer switch the call to
T.38 on CNG tone; `echocancel = off` in `lantiq.conf` is important for fax reliability.

> **Reality check.** The on-box stack is confirmed working, but end-to-end fax over VoIP
> (analog → T.38 → SIP → WiFi relay → 7490 → DSL) also depends on the far side. If a
> transmission is flaky: 9600 baud, ECM off, keep `directmedia=no`. The bulletproof
> fallback is the 7490's own FON port.

### 8.5 Phone LED on active call

`green:telefon` lights whenever asterisk has an active channel. asterisk runs as the
non-root `asterisk` user and cannot write `/sys/class/leds`, so a small **root procd
service** does it:

* `/usr/bin/telled-monitor` — polls `core show channels` every 2 s, self-correcting
  (re-asserts the LED each poll), sets the LED trigger to `none` first.
* `/etc/init.d/telled` — procd service, `respawn`, enabled at boot.

Both are committed in `config/asterisk/`. Verified running (pid 7146) and enabled.
Available LEDs: `green:{dsl,info,internet,power,telefon,wlan}`, `red:{info,internet,power}`,
plus `rt2800pci-phy0::{assoc,quality,radio}`.

---

## 9. Flash procedure (NOR sysupgrade, keeping config)

```bash
# 1. Back up config as TEXT (this busybox has no base64/od, and scp/pscp is blocked)
plink ... root@192.168.178.116 'for f in /etc/config/*; do echo "## $f"; cat "$f"; done' \
  > backups/all-etc-config.txt

# 2. Stage the image by streaming it over plink stdin, in ~1-2 MB chunks with retries
#    (a single 14 MB stream repeatedly stalled/dropped on this weak WiFi link):
#    Start-Process plink -ArgumentList ...,'cat > /tmp/chunk.tmp' -RedirectStandardInput <chunk> -Wait
#    then on the box:  cat /tmp/chunk.tmp >> /tmp/sysupgrade.bin
# 3. ALWAYS verify before flashing:
plink ... "sha256sum /tmp/sysupgrade.bin"

# 4. Flash detached so an SSH drop can't kill it mid-flight (busybox has no nohup):
plink ... "setsid sysupgrade -v /tmp/sysupgrade.bin </dev/null >/tmp/su.log 2>&1 &"

# 5. Box reboots (~90-150 s), STA re-associates, DHCP → reachable again at .116
```

> **Lessons learned the hard way**
> * `scp`/`pscp` is refused by this dropbear → stream via `plink` stdin.
> * A single large stream drops on this link → **chunk + verify + resume**.
> * `sysupgrade` run in a foreground SSH session died when the link dropped, leaving the
>   box half-torn-down until the watchdog reset it → use **`setsid`**.
> * `/tmp` is tmpfs — a staged image does **not** survive a reboot.
> * Keep the image small (§6.2).

### 9.1 Compat gate 23.05 → 24.10 (historical)

The lantiq target bumped compat `1.0 → 1.1` (swconfig → DSA), so `sysupgrade` refused and
demanded a config wipe. **Do not pass `-n`** (it would wipe the WiFi lifeline). This box was
already on DSA (`br-lan` + named ports, no `swconfig` binary), so a forced keep-config
upgrade (`sysupgrade -F`) was safe: the STA re-associated with the same DHCP lease. dropbear
host keys survive sysupgrade, so the pinned `-hostkey` keeps working.

---

## 10. Maintenance / upgrade path

> **⚠ Time-sensitive (checked 2026-08-05).** OpenWrt **24.10 is now the security-only
> "oldstable" branch and reaches EOL on ~2026-09-05.** The current stable series is
> **25.12** (25.12.0 released 2026-03-05; latest patch **25.12.5**, 2026-07-01). Within
> 24.10, the latest patch is **24.10.8** (2026-07-26) — this box runs **24.10.5**, three
> patches behind.

Planning notes for the move to 25.12.x:

* The device is still built by 25.12 (`…25.12.x-lantiq-xrx200-arcadyan_vgv7510kw22-nor-squashfs-sysupgrade.bin`).
* Rebuild the custom `dsl-vrx200-vectoring-fw` package against the 25.12 tree.
* Re-check `wpad-basic-mbedtls` (SAE) is present — **the lifeline depends on it**.
* Keep the image slim (§6.2) and re-verify the `chan_sip` availability, since it is
  deprecated upstream and may eventually be dropped.
* Take a fresh text config backup first (§9).

---

## 11. Corrections — what the old docs got wrong

Found by the 2026-08-05 audit; all upheld on Opus re-verification.

| # | Old claim | Correct |
|---|---|---|
| 1 | `0xF60000` = 15,728,640 B (~15 MiB) | **16,121,856 B** (15,744 KiB, 15.375 MiB). 15,728,640 is `0xF00000` |
| 2 | NOR "15232 KiB usable" partition | Partition is **15,744 KiB**; **15232k** is the *image* cap (`IMAGE_SIZE` in `vr9.mk`). README's flash-layout table also failed to sum to 16 MiB |
| 3 | CPU "dual core" | **Single core** + MIPS MT ASE (2 VPEs); VPE1 reserved for the VMMC voice firmware |
| 4 | "62 MB-RAM box" / "64 MiB" used interchangeably | 64 MiB installed / 62 MiB kernel ceiling / **50.6 MiB `MemTotal`** / ~3.2 MiB available |
| 5 | "3× FXS ports" | **2 FXS channels max, 1 usable line**; the 9 `/dev/vmmc*` nodes are a driver constant, not port count. The OpenWrt wiki is wrong too |
| 6 | "Latest stable v24.10.5; latest dev v25.12.0-rc5" | **25.12.5** is latest stable; 24.10 is oldstable (**24.10.8**), **EOL ~2026-09-05**; there is no newer RC |
| 7 | Full image fails "→ OOM/watchdog reset" (stated as fact) | **Unconfirmed memory pressure.** sysupgrade doesn't duplicate the image; the watchdog log line is a latched bit, not per-boot evidence |
| 8 | "Windows PATH contains a relative fragment" | The imported PATH is all-absolute; **OpenWrt's own PATH sanitization splits on spaces** and manufactures the relative entries |
| 9 | DSL fw = 908,888 B / SHA1 `ab8aeaf0…` | Shipped file is **908,916 B / SHA1 `44bea591…`** — same firmware *version* (`5.9.1.4.0.7-5.9.0.D.0.2` per `strings`), different container |
| 10 | DECT table: 7430 "5 GHz ❌ (n only)", 7530 DSL "finicky", 7520 supported | 7430 has **no 5 GHz radio at all**; 7530 DSL **works since 24.10**; **7520 "Typ B" is Realtek and unsupported**; **7530 AX** is a different, unsupported device |
| 11 | N510: "your handsets pair (Gigaset natively, FRITZ!Fon GAP)" | Handset support is **per model, not per brand**; this household's "Gigaset" handsets were never actually identified |
| 12 | `DSL_FIRMWARE.md` internal contradiction | Speedport `5.6.8.6.1.7-5.6.7.A.1.2` **does** have vectoring (the `.7` flag, per the doc's own rule) — the "at a glance" table's ❌ is wrong |

**Confirmed accurate** (no change needed): device identity/version, SoC + DSL chipset,
"supported since 18.06.0", the WiFi-STA lifeline description, the wpad-SAE requirement, the
relayd `NO_DEVICE` explanation, the embedded-firmware claim, `ltq-vdsl-vr9-vectoring-fw-installer`
still existing in 24.10.5, the asterisk-in-overlay architecture, the working SIP/T.38 state,
the slim-image size/hash, the 7 MiB BRN limit, and "no OpenWrt router runs its DECT base".

---

## 12. Verification record

**Method.** 25 discrete factual claims were extracted from the docs and each assigned to
its own **Sonnet** agent (10 in parallel per wave), verifying against: a full live-device
dump taken in one SSH session, the OpenWrt 24.10.5 source tree in WSL, the repo's own
artifacts, and upstream web sources. Every claim not returning `CONFIRMED` was escalated to
an independent **Opus** adjudicator (max 2 in parallel) that re-derived the answer from
scratch. **36 agents, 0 errors, ~2.4 M tokens, 665 tool calls.**

| ID | Subject | Verdict |
|---|---|---|
| F01 | Device identity / version / kernel | ✅ CONFIRMED |
| F02 | `0xF60000` partition arithmetic | ❌ corrected |
| F03 | "15232 KiB usable" flash layout | ❌ corrected |
| F04 | CPU "dual core" | ❌ corrected |
| F05 | RAM 64 / 62 / 50.6 MiB | ❌ corrected |
| F06 | SoC VRX288 + DSL VRX208 | ✅ CONFIRMED |
| F07 | "3× FXS ports" | ❌ corrected |
| F08 | Latest stable / dev release | ❌ corrected |
| F09 | WiFi-STA lifeline | ✅ CONFIRMED |
| F10 | wpad-basic-mbedtls has SAE | ✅ CONFIRMED |
| F11 | relayd, no `relay.sh`, `NO_DEVICE` cosmetic | ✅ CONFIRMED |
| F12 | vdsl.bin embedded, not overlay | ✅ CONFIRMED |
| F13 | DSL fw hash/size mismatch | ✅ CONFIRMED (mismatch is real; version is right) |
| F14 | `ltq-vdsl-vr9-vectoring-fw-installer` still in 24.10.5 | ✅ CONFIRMED |
| F15 | asterisk via opkg in overlay; chan_sip noload→load | ✅ CONFIRMED |
| F16 | SIP registered, peer OK, T.38 caps | ✅ CONFIRMED |
| F17 | Slim image size + sha256 + overlay | ✅ CONFIRMED |
| F18 | "won't sysupgrade → OOM/watchdog" | ❌ corrected (unconfirmed cause) |
| F19 | BRN 7 MiB = 7,340,032 limit | ✅ CONFIRMED |
| F20 | WSL PATH / `find -execdir` | ❌ corrected (mechanism) |
| F21 | No DECT base under OpenWrt | ✅ CONFIRMED |
| F22 | DECT hardware table claims | ❌ corrected |
| F23 | Gigaset N510 IP PRO specs / handsets | ❌ corrected (per-model nuance) |
| F24 | German used-market prices | ❌ corrected (refreshed, medians + n) |
| F25 | `DSL_FIRMWARE.md` vectoring contradiction | ✅ CONFIRMED (contradiction is real) |

**Caveats.** Prices (F24) are *asking* prices and drift within weeks. Release/EOL data
(F08, F10) was current on 2026-08-05 — re-check before acting. The sysupgrade failure cause
(F18) remains unproven; capturing it would need a serial console during the flash.

---

## 13. Document map

| File | Purpose |
|---|---|
| **`PROJECT_DOCUMENTATION.md`** | **this file** — verified, authoritative reference |
| `CLAUDE.md` | working guide for AI sessions (device access, build gotchas, flash steps) |
| `README.md` | overview, device table, build + flashing summary |
| `QUICKSTART.md` | copy/paste build |
| `FLASHING.md` | BRN (first install) and NOR (U-Boot/serial) flashing detail |
| `DSL_FIRMWARE.md` | DSL firmware versions, extraction, German Annex B config |
| `DECT_HARDWARE.md` | DECT-on-OpenWrt reality, hardware options, DE pricing |
| `config/asterisk/` | deployed telephony config + phone-LED service |
| `package/firmware/dsl-vrx200-vectoring-fw/` | custom package that bakes in the vectoring firmware |
| `diffconfig` | reproducible slim-image build config |
| `extract_dsl_fw.py` | extracts VRX200 DSL fw from a FRITZ!Box `.image` |
| `build.sh` | automated clone/configure/build wrapper |
| `backups/` | **git-ignored** — device config dumps (contain credentials) |
| `output/` | **git-ignored** — built images, `.ipk`s, raw firmware |
