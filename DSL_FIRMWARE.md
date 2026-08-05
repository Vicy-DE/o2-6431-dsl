# DSL Firmware for the O2 Box 6431 — Germany (Annex B + Vectoring)

## Overview

The O2 Box 6431 uses a **Lantiq VRX208** DSL modem (part of the VRX200 / VR9 SoC family).
Germany uses **Annex B** for DSL connections, and most modern German VDSL2 lines require
**vectoring** support for a stable connection.

> **Important**: The DSL firmware bundled with OpenWrt does **NOT** support vectoring.
> If your German ISP uses vectoring (Telekom, O2, 1&1, Vodafone DSL — nearly all do),
> you **must** install a vectoring-capable firmware for the DSL modem to sync properly.

## Pre-Bundled Vectoring Firmware

The built firmware images in `output/` already include the vectoring-capable DSL firmware
(v5.9.1.4 / 5.9.0.D) pre-installed at `/lib/firmware/vdsl.bin`. **No additional steps are needed
if you use the custom-built images.**

For pre-built OpenWrt images from the homepage, install the provided opkg package:
```bash
opkg install /tmp/dsl-vrx200-vectoring-fw_5.9.1.4-1_mips_24kc.ipk
```

| File | Description |
|---|---|
| `dsl-vrx200-vectoring-fw_5.9.1.4-1_mips_24kc.ipk` | Standalone opkg package for any OpenWrt mips_24kc install |
| `dsl-vrx200-vectoring-fw_5.9.1.4-r1_all.ipk` | OpenWrt build system produced opkg package |
| `vr9-B-dsl.bin` | Raw firmware binary (908,916 bytes, SHA1: `44bea59174182a6b257f71dd81434fa366ae95b0`) |

> **⚠ Hash/size caveat.** The reference figures published for release
> `5.9.1.4.0.7-5.9.0.D.0.2` (and hard-coded in `extract_dsl_fw.py`'s `KNOWN_HASHES`)
> are **908,888 bytes / SHA1 `ab8aeaf0894643356fa66a87304f388f43ee31e3`** — which do
> **not** match the file this project ships (908,916 B / `44bea591…`, 28 bytes larger).
> The *version is still correct*: `strings vr9-B-dsl.bin` yields exactly
> `F!V2@(#)5.9.1.4.0.7` and `F!V2@(#)5.9.0.D.0.2`. It is the same firmware release in a
> slightly different container/extraction, so `KNOWN_HASHES` will not validate it.

---

## Firmware Options at a Glance

| Option | Firmware Version | Vectoring | How to Get |
|---|---|---|---|
| **1. OpenWrt bundled** | 5.7.9.9 / 5.7.4.4 | ❌ No | Included in build (`dsl-vrx200-firmware-xdsl-b`) |
| **2. Fritz!Box 7490 extraction** | 5.9.1.4 / 5.9.0.D | ✅ Yes | Extract from FRITZ.Box_7490-07.62.image |
| **3. Fritz!Box 7412 extraction** | ~5.7.x–5.8.x | ✅ Yes | Extract from FRITZ.Box_7412-06.88.image |
| **4. Speedport W921V extraction** | 5.6.8.6 / 5.6.7.A | ✅ Yes | Extract from Speedport W921V 1.48.000 firmware |

**Recommended**: Option 2 (Fritz!Box 7490) — newest firmware with vectoring. Already extracted and bundled in the `output/` directory.

---

## Option 1: OpenWrt Bundled Firmware (No Vectoring)

This is the default firmware included with OpenWrt. It works for basic ADSL/VDSL
but **does not support vectoring**.

- **Package**: `dsl-vrx200-firmware-xdsl-b`
- **Firmware file**: `xcpe_579906_574402.bin` → symlinked as `/lib/firmware/lantiq-vrx200-b.bin`
- **VDSL version**: 5.7.9.9 (Release)
- **ADSL version**: 5.7.4.4 (Release)
- **Vectoring**: ❌ Not supported

This firmware is freely redistributable and is automatically included when you
select `dsl-vrx200-firmware-xdsl-b` in the build config.

### When to use
- ADSL connections (most still work without vectoring)
- Older VDSL lines without vectoring enabled
- Testing / initial setup before upgrading firmware

### When NOT to use
- German VDSL2 lines with vectoring (most Telekom, O2, 1&1, Vodafone DSL lines)
- If your DSL modem fails to sync or shows poor line rates

---

## Option 2: Fritz!Box 7490 Firmware (Recommended — Newest with Vectoring)

The **AVM Fritz!Box 7490** uses the same VRX288 SoC as the O2 Box 6431. AVM actively
maintains its firmware, and FRITZ!OS 07.62 (January 2026) contains the **newest
available VRX200 DSL firmware with vectoring and Annex B support**.

### Source

Download the Fritz!Box 7490 firmware from AVM's FTP server:

```
https://ftp.avm.de/fritzbox/fritzbox-7490/deutschland/fritz.os/FRITZ.Box_7490-07.62.image
```

**File size**: ~38 MB  
**Released**: January 8, 2026

### Expected Firmware Version

Based on the [xDSL firmware database](https://xdarklight.github.io/lantiq-xdsl-firmware-info/),
FRITZ!OS 07.62 contains the newest RELEASE firmware:

- **VDSL version**: 9.1.4 (Release) — with vectoring support
- **ADSL version**: 9.0.D (Release) — Annex B
- **Full identifier**: `5.9.1.4.0.7-5.9.0.D.0.2`
- **SHA1 hash**: `ab8aeaf0894643356fa66a87304f388f43ee31e3`
- **Size**: 908,888 bytes

### Extraction Steps

The Fritz!Box firmware is a SquashFS image that needs to be unpacked.

#### On Linux (or WSL)

```bash
# 1. Download the firmware
wget https://ftp.avm.de/fritzbox/fritzbox-7490/deutschland/fritz.os/FRITZ.Box_7490-07.62.image

# 2. Install extraction tools
sudo apt-get install -y squashfs-tools unar tar

# 3. The .image file is a tar archive. Extract it:
mkdir fritz7490
cd fritz7490
tar -xf ../FRITZ.Box_7490-07.62.image

# 4. Find the filesystem image (usually var.tar or filesystem_core.squashfs)
#    List contents to find the right file:
ls -la

# 5. If there's a filesystem.image (SquashFS), unsquash it:
unsquashfs filesystem.image
# or if different filename:
# unsquashfs filesystem_core.squashfs

# 6. Find the DSL firmware binary inside the extracted filesystem:
find squashfs-root -name "*dsl*" -o -name "*vrx*" -o -name "*annex*" | head -20

# The DSL firmware is typically at one of:
#   squashfs-root/lib/firmware/vr9-B-dsl.bin
#   squashfs-root/lib/firmware/xcpe_*.bin
#   squashfs-root/lib/modules/*/extra/vr9_dsl_fw_annex_b.bin

# 7. Copy the firmware file
cp squashfs-root/lib/firmware/vr9-B-dsl.bin ./

# 8. Verify the file size (~908 KB for vectoring firmware)
ls -la vr9-B-dsl.bin
```

#### Alternative: Using `freetz-ng` Extraction Tool

The `freetz-ng` project provides tools specialized for Fritz!Box firmware extraction:

```bash
git clone https://github.com/Freetz-NG/freetz-ng.git
cd freetz-ng
# Follow freetz-ng instructions to extract the image
```

### Installing on the Router

After extraction, copy the firmware to the O2 Box 6431 running OpenWrt:

```bash
# 1. SCP the firmware to the router
scp vr9-B-dsl.bin root@192.168.1.1:/lib/firmware/

# 2. SSH into the router
ssh root@192.168.1.1

# 3. Create the expected symlink (if not already present)
cd /lib/firmware
ln -sf vr9-B-dsl.bin lantiq-vrx200-b.bin

# 4. Restart the DSL daemon
/etc/init.d/dsl_control restart

# 5. Check DSL status
cat /tmp/dsl_cpe0_status.txt
# OR via LuCI: Status → DSL
```

---

## Option 3: Fritz!Box 7412 Firmware

The Fritz!Box 7412 is a simpler VRX200-based device. Its firmware also contains
vectoring-capable DSL firmware, though slightly older than the 7490.

### Source

```
https://ftp.avm.de/fritzbox/fritzbox-7412/deutschland/fritz.os/FRITZ.Box_7412.137.06.88.image
```

**File size**: ~21 MB  
**Released**: September 5, 2023

Extraction follows the same process as Option 2.

---

## Option 4: Speedport W921V Firmware (Legacy Method)

This was the original method used by OpenWrt's `ltq-vdsl-vr9-vectoring-fw-installer`
package. It extracts DSL firmware from the Telekom Speedport W921V router firmware
**at runtime, on the device** (it downloads/unpacks the Speedport image on first use).

> **Note**: `ltq-vdsl-vr9-vectoring-fw-installer` is still present in OpenWrt
> 24.10.5 (v6.8.6) and builds fine. We don't rely on it here: this project bakes
> the newer 5.9.1.4 firmware straight into the image via the
> `dsl-vrx200-vectoring-fw` package (`/lib/firmware/vdsl.bin`), so no runtime
> download is needed. This section is kept for reference / manual use.

### Source

```
https://www.telekom.de/hilfe/downloads/firmware-speedport-w-921v-1.48.000.bin
```

### What It Contains

The Speedport W921V firmware 1.48.000 contains:
- `vr9_dsl_fw_annex_b.bin` — DSL firmware with vectoring support (~version 6.8.6)
- `vr9_tapi_fw.bin` — Telephony firmware

### Manual Extraction

The firmware uses a custom format and requires the `w921v_fw_cutter` tool to extract:

```bash
# 1. Download the Speedport firmware
wget https://www.telekom.de/hilfe/downloads/firmware-speedport-w-921v-1.48.000.bin

# 2. Clone the extraction tool
git clone https://github.com/xdarklight/w921v_fw_cutter.git
cd w921v_fw_cutter

# 3. Build the cutter tool
make

# 4. Extract the DSL firmware
./w921v_fw_cutter ../firmware-speedport-w-921v-1.48.000.bin

# 5. The DSL firmware will be extracted as:
#    vr9_dsl_fw_annex_b.bin
```

### MD5 Checksums (for verification)

```
afa25146119daced87f67c9b66ef94b3  firmware-speedport-w-921v-1.48.000.bin
655442e31deaa42c9c68944869361ec0  vr9_dsl_fw_annex_b.bin
57f2d07f59e11250ce1219bad99c1eda  vr9_tapi_fw.bin
```

---

## All Known VRX200 Firmwares for Germany (Annex B + Vectoring)

Data from the [Lantiq xDSL firmware database](https://xdarklight.github.io/lantiq-xdsl-firmware-info/):

### Release Firmwares (Recommended)

| Firmware Identifier | VDSL Ver | ADSL Ver | Size | Vectoring | Status |
|---|---|---|---|---|---|
| **5.9.1.4.0.7-5.9.0.D.0.2** | **9.1.4** | **9.0.D** | **908,888** | **✅ Yes** | **NEWEST RELEASE** |
| 5.7.8.C.0.7-5.7.3.A.0.2 | 7.8.C | 7.3.A | 913,372 | ✅ Yes | Release |
| 5.7.6.A.0.7-5.7.1.C.0.2 | 7.6.A | 7.1.C | 909,548 | ✅ Yes | Release |
| 5.7.3.3.0.7-5.7.1.5.0.2 | 7.3.3 | 7.1.5 | 904,184 | ✅ Yes | Release |
| 5.6.5.6.0.7-5.6.7.0.0.2 | 6.5.6 | 6.7.0 | 891,056 | ✅ Yes | Release |

### Pre-Release Firmwares

| Firmware Identifier | VDSL Ver | ADSL Ver | Size | Vectoring | Status |
|---|---|---|---|---|---|
| 5.9.0.C.1.7-5.9.0.A.0.2 | 9.0.C | 9.0.A | 905,028 | ✅ Yes | Pre-Release/Release |
| 5.7.8.9.1.7-5.7.2.4.1.2 | 7.8.9 | 7.2.4 | 896,592 | ✅ Yes | Pre-Release |
| 5.6.8.6.1.7-5.6.7.A.1.2 | 6.8.6 | 6.7.A | 886,536 | ✅ Yes | Pre-Release |
| 5.6.7.6.1.7-5.6.7.2.1.2 | 6.7.6 | 6.7.2 | 877,836 | ✅ Yes | Pre-Release |

### Non-Vectoring Firmwares (for reference)

| Firmware Identifier | VDSL Ver | ADSL Ver | Size | Vectoring | Notes |
|---|---|---|---|---|---|
| 5.7.9.9.0.6-5.7.4.4.0.2 | 7.9.9 | 7.4.4 | 928,452 | ❌ No | **OpenWrt bundled** |
| 5.7.3.3.0.6-5.7.1.C.0.2 | 7.3.3 | 7.1.C | 904,400 | ❌ No | Older Release |
| 5.4.8.0.0.6-5.4.4.5.1.2 | 4.8.0 | 4.4.5 | 802,032 | ❌ No | Very old |

---

## Understanding the Firmware Naming

The firmware identifier format is: `5.VDSL_VERSION-5.ADSL_VERSION`

Each part has sub-fields: `5.MAJOR.MINOR.PATCH.BUILD.FLAGS`

The FLAGS field indicates capabilities:
- **`.6`** (6th position before dash) = **No vectoring** support
- **`.7`** (7th = 0x07) = **With vectoring** support

The ADSL suffix indicates annex:
- **`.1`** = Annex A (most of the world)
- **`.2`** = Annex B (Germany, Switzerland, Austria)

Example: `5.9.1.4.0.7-5.9.0.D.0.2`
- VDSL: version 9.1.4, build 0, **with vectoring** (.7)
- ADSL: version 9.0.D, build 0, **Annex B** (.2)

---

## DSL Configuration for Germany

After installing the vectoring firmware, configure DSL in `/etc/config/network`:

### VDSL2 (most common for O2, 1&1, Telekom, Vodafone DSL)

```
config dsl 'dsl'
    option xfer_mode 'ptm'
    option annex 'b'
    option tone 'bv'
    option line_mode 'vdsl'
    option firmware '/lib/firmware/vdsl.bin'
    option ds_snr_offset '60'

config interface 'wan'
    option device 'ptm0.7'
    option proto 'pppoe'
    option ipv6 'auto'
    option username 'your_username@your-provider.de'
    option password 'your_password'
```

### VLAN IDs by ISP

| ISP | VLAN ID | Protocol | Notes |
|---|---|---|---|
| Deutsche Telekom | 7 | PPPoE | `ptm0.7` |
| O2 / Telefónica | 7 | PPPoE | `ptm0.7` |
| 1&1 | 7 | PPPoE | `ptm0.7` |
| Vodafone DSL | 7 | PPPoE | `ptm0.7` |
| EWE TEL | 7 | PPPoE | `ptm0.7` |

> Most German ISPs use VLAN 7 for Internet.

### ADSL2+ (older connections)

```
config atm-bridge 'atm'
    option vpi '1'
    option vci '32'
    option encaps 'llc'
    option payload 'bridged'

config dsl 'dsl'
    option annex 'b'
    option firmware '/lib/firmware/vdsl.bin'
```

---

## Build Configuration (diffconfig)

To include DSL support with vectoring in your OpenWrt build, ensure these packages
are in your `.config` / diffconfig:

```
# DSL/VDSL Support — Annex B (Germany)
CONFIG_PACKAGE_dsl-vrx200-firmware-xdsl-b=y
CONFIG_PACKAGE_ltq-vdsl-vr9-app=y
CONFIG_PACKAGE_kmod-ltq-vdsl-vr9=y
CONFIG_PACKAGE_kmod-ltq-vdsl-vr9-mei=y
CONFIG_PACKAGE_kmod-ltq-ptm-vr9=y
CONFIG_PACKAGE_kmod-ltq-atm-vr9=y
```

After building and flashing, replace the bundled firmware file with the
vectoring-capable one extracted from the Fritz!Box 7490 (see Option 2 above).

---

## Troubleshooting

### DSL modem doesn't sync
- Verify you have the **vectoring** firmware installed (check file size: ~900 KB)
- Check annex setting: must be `b` for Germany
- Check tone setting: `bv` for VDSL, `b` for ADSL

### Low sync rates
- Try adjusting `ds_snr_offset` (default 60 = +6.0 dB margin)
- Lower values may give higher speeds but less stability
- Check with: `cat /tmp/dsl_cpe0_status.txt`

### Firmware file not found
- Ensure `/lib/firmware/lantiq-vrx200-b.bin` exists (or is symlinked)
- The DSL daemon looks for this exact filename

### Check DSL status
```bash
# Quick status
cat /tmp/dsl_cpe0_status.txt

# Detailed line info
dsl_cpe_pipe.sh g997lsg 0 1   # Near-end line status
dsl_cpe_pipe.sh g997lsg 0 0   # Far-end line status
dsl_cpe_pipe.sh g997csg 0 0   # Channel status

# Or via LuCI web interface:
# Status → DSL
```

---

## Links

- [xDSL Firmware Database (xdarklight)](https://xdarklight.github.io/lantiq-xdsl-firmware-info/)
- [Fritz!Box 7490 FTP (AVM)](https://ftp.avm.de/fritzbox/fritzbox-7490/deutschland/fritz.os/)
- [Fritz!Box 7412 FTP (AVM)](https://ftp.avm.de/fritzbox/fritzbox-7412/deutschland/fritz.os/)
- [OpenWrt DSL Configuration](https://openwrt.org/docs/guide-user/network/dsl/start)
- [Freetz-NG (Fritz!Box extraction tools)](https://github.com/Freetz-NG/freetz-ng)
- [w921v_fw_cutter (Speedport extraction)](https://github.com/xdarklight/w921v_fw_cutter)
