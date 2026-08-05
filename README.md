# Building OpenWrt for the O2 Box 6431 (Arcadyan VGV7510KW22)

## Device Information

| Property | Value |
|---|---|
| **Device Name** | O2 Box 6431 |
| **Internal Model** | Arcadyan VGV7510KW22 |
| **Architecture** | MIPS (big-endian) |
| **SoC** | Lantiq XWAY VRX288 (xRX200) v1.1 / v1.2 |
| **CPU** | MIPS 34Kc @ 500 MHz — **one core** (MIPS MT ASE, 2 VPEs; boots `nosmp maxvpes=1`, Linux sees 1 CPU). VPE1 + 2 MB RAM are reserved for the VMMC voice firmware that drives the FXS port. Device DBs listing "2 × 500 MHz" are counting VPEs, not cores. |
| **Flash** | 16 MiB NOR (MXIC MX29GL128EL) |
| **RAM** | 64 MiB DDR2 installed · kernel ceiling `mem=62M` · `MemTotal` ≈ 50.6 MiB · no swap |
| **WiFi** | Ralink/MediaTek RT3062F (802.11b/g/n 2T2R 300 Mbps) |
| **DSL** | Lantiq VRX208 (VDSL2/ADSL2+) |
| **Ethernet** | 4x LAN (Fast Ethernet via SoC), 1x WAN (via IC+ IP101A) |
| **USB** | 1x USB 2.0 |
| **Phone** | **2x FXS channels max, 1 usable line** — one Lantiq XWAY SLIC120 (PEF 42068), a *dual-channel* SLIC, on TAE sockets. o2's manual: "1 analoge Nebenstelle", second socket "Leitung 2: ohne Funktion". (The OpenWrt wiki's "3x FXS" is wrong.) |
| **OpenWrt Target** | `lantiq` |
| **OpenWrt Subtarget** | `xrx200` |
| **OpenWrt Profile (BRN)** | `arcadyan_vgv7510kw22-brn` |
| **OpenWrt Profile (NOR)** | `arcadyan_vgv7510kw22-nor` |
| **Supported since** | OpenWrt 18.06.0 |
| **Latest stable release** (checked 2026-08-05) | **v25.12.5** (25.12 became stable 2026-03-05) |
| **Old-stable branch** | **v24.10.8** — security fixes only, **EOL ~2026-09-05**. This repo and the live box are pinned to **24.10.5**; plan the move to 25.12.x. |
| **Development builds** | master SNAPSHOT only (25.12.0-rc5 is obsolete — that series went stable) |

## Two Image Types

This device has **two flash variants** in OpenWrt:

- **BRN image** (`arcadyan_vgv7510kw22-brn`): Used for the _initial flash_ from the stock firmware via the brnboot recovery web interface. Limited to 7 MiB image size (uses only part of the 16 MiB flash).
- **NOR image** (`arcadyan_vgv7510kw22-nor`): Used once U-Boot is installed. It occupies the `firmware` mtd partition spanning `0x080000`–`0xFE0000` of the 16 MiB flash — `0xF60000` = **15744 KiB = 16,121,856 B**. OpenWrt caps the *image* 512 KiB below that (`IMAGE_SIZE := 15232k` = 15,597,568 B in `target/linux/lantiq/image/vr9.mk`); `check-size` deletes anything larger. Supports `sysupgrade`.

**For a first-time installation, build the BRN image.** Once you have U-Boot + OpenWrt running, you can upgrade to the NOR image (or build the NOR image for sysupgrade use).

---

## Prerequisites

### Operating System

OpenWrt can **only be built on Linux**. On Windows, use one of:
- **WSL2** (Windows Subsystem for Linux) — recommended
- A Linux virtual machine (Ubuntu, Debian, etc.)
- A native Linux installation

### Required Packages (Debian/Ubuntu)

```bash
sudo apt-get update
sudo apt-get install -y \
  build-essential clang flex bison g++ gawk \
  gcc-multilib g++-multilib gettext git libncurses-dev \
  libssl-dev python3-setuptools rsync swig unzip \
  zlib1g-dev file wget xsltproc
```

### Required Packages (Fedora)

```bash
sudo dnf install -y \
  @c-development @development-tools @development-libs \
  ncurses-devel zlib-devel openssl-devel gawk git gettext \
  unzip python3-setuptools rsync swig file wget xsltproc \
  flex bison perl-FindBin perl-File-Copy perl-File-Compare \
  perl-Thread-Queue
```

### Required Packages (Arch Linux)

```bash
sudo pacman -S --needed base-devel autoconf automake bash \
  bc binutils bzip2 fakeroot file findutils flex gawk gcc \
  gettext git grep groff gzip libelf libtool libxslt make \
  ncurses openssl patch pkgconf python rsync sed swig \
  texinfo time unzip util-linux wget which zlib
```

### Disk Space & Time

- **Disk space**: At least **15 GB** free (downloads + build)
- **Build time**: 1–3 hours depending on CPU speed (first build downloads all toolchains)
- **CPU**: Multi-core recommended; the build system supports parallel compilation

> **Important**: Do NOT run any build commands as `root`. OpenWrt's build system refuses to run as root.

---

## Quick Build (Automated)

An automated build script is provided:

```bash
# Make the script executable
chmod +x build.sh

# Build using latest stable release (v24.10.5)
./build.sh

# Or build using a specific version
./build.sh v23.05.6

# Or build from main (development) branch
./build.sh main
```

The script will:
1. Clone the OpenWrt repository
2. Update package feeds
3. Configure for the O2 Box 6431 (both BRN and NOR images)
4. Build the firmware
5. Copy output images to `./output/`

---

## Manual Build (Step by Step)

### 1. Clone the OpenWrt Source

```bash
# Clone the latest stable release
git clone -b v24.10.5 https://github.com/openwrt/openwrt.git
cd openwrt
```

Or for development builds:
```bash
git clone https://github.com/openwrt/openwrt.git
cd openwrt
# Optionally checkout a specific tag
# git checkout v24.10.5
```

### 2. Update and Install Feeds

Feeds provide additional packages (LuCI web interface, etc.):

```bash
./scripts/feeds update -a
./scripts/feeds install -a
```

### 3. Configure the Build

#### Option A: Use the provided diffconfig (recommended)

```bash
# Copy the provided config
cp /path/to/diffconfig .config

# Expand it to a full config
make defconfig
```

#### Option B: Interactive Configuration

```bash
make menuconfig
```

In the menuconfig interface, set:

1. **Target System** → `Lantiq`
2. **Subtarget** → `xRX200`
3. **Target Profile** → `Arcadyan VGV7510KW22 (NOR)` or `Arcadyan VGV7510KW22 (BRN)`

The device-specific packages are auto-selected:
- `kmod-rt2800-pci` — WiFi driver
- `wpad-basic-mbedtls` — WPA supplicant/hostapd
- `kmod-usb-dwc2` — USB support
- `kmod-ltq-tapi` — Telephony API
- `kmod-ltq-vmmc` — Voice codec
- `xrx200-rev1.1-phy22f-firmware` — GPHY firmware v1.1
- `xrx200-rev1.2-phy22f-firmware` — GPHY firmware v1.2

**Recommended additional packages** (select in menuconfig under LuCI):
- `luci` — Web interface
- `luci-ssl` — HTTPS for LuCI (optional, uses more flash space)

**For DSL/VDSL support** (select under Firmware):
- `dsl-vrx200-firmware-xdsl-b` — xDSL firmware for Annex B (Germany/Europe)
  or
- `dsl-vrx200-firmware-xdsl-a` — xDSL firmware for Annex A
- `ltq-vdsl-vr9-app` — VDSL application
- `kmod-ltq-vdsl-vr9` — VDSL kernel module
- `kmod-ltq-vdsl-vr9-mei` — MEI driver for VDSL
- `kmod-ltq-ptm-vr9` — PTM driver (for VDSL)
- `kmod-ltq-atm-vr9` — ATM driver (for ADSL)

> **Note**: Flash space is limited (16 MiB). Be selective with packages.

> **⚠ Germany / Vectoring**: The stock `dsl-vrx200-firmware-xdsl-b` (v5.7.9.9) does
> **NOT** support vectoring, which most German VDSL2 lines require. This project ships
> the `dsl-vrx200-vectoring-fw` package (v5.9.1.4) which bakes a vectoring-capable
> firmware into the image at `/lib/firmware/vdsl.bin` — keep that package selected (it
> is in `diffconfig`) and point the DSL config at that path. See
> **[DSL_FIRMWARE.md](DSL_FIRMWARE.md)** for firmware sources and extraction.

### 4. Download Sources

Pre-download all sources before building (allows you to verify downloads):

```bash
make download -j$(nproc)
```

### 5. Build the Firmware

```bash
# Build using all available CPU cores
make -j$(nproc)
```

If the build fails, run with verbose output to diagnose:
```bash
make -j1 V=s
```

### 6. Locate the Output Images

After a successful build, firmware images are in:

```
bin/targets/lantiq/xrx200/
```

Key files:
| File | Purpose |
|---|---|
| `openwrt-lantiq-xrx200-arcadyan_vgv7510kw22-brn-squashfs-factory.bin` | For initial flash via brnboot recovery |
| `openwrt-lantiq-xrx200-arcadyan_vgv7510kw22-nor-squashfs-sysupgrade.bin` | For sysupgrade (after U-Boot is installed) |
| `openwrt-lantiq-xrx200-arcadyan_vgv7510kw22-brn-initramfs-kernel.bin` | RAM-only image for testing (no flash write) |
| `u-boot-vgv7510kw22_brn/u-boot.bin` | U-Boot for BRN flash method |
| `u-boot-vgv7510kw22_nor/u-boot.bin` | U-Boot for NOR flash method |

---

## Flashing the Firmware

### Method 1: Via brnboot Recovery Web Interface (No Serial Required)

This is the easiest method and does not require opening the device.

1. **Download** the `*-brn-squashfs-factory.bin` image
2. **Connect** your PC to one of the LAN ports with an Ethernet cable
3. **Set** your PC's IP address to `10.10.10.2` (subnet: `255.255.255.0`)
4. **Power off** the router
5. **Hold** the reset button while powering on
6. The router enters recovery mode — a web interface appears at `http://10.10.10.1`
7. **Upload** the BRN factory image through the web interface
8. Wait for the flash to complete and the router to reboot
9. OpenWrt will be available at `http://192.168.1.1`

> **Limitations**: The BRN image only uses ~7 MiB of the 16 MiB flash. To use the full flash, you need to install U-Boot and flash the NOR image.

### Method 2: Full Flash (Serial + TFTP) — Recommended for Full Flash Usage

This method requires a USB-to-serial adapter (3.3V) and gives you access to the full 16 MiB flash.

1. **Backup** the original firmware first!
2. **Connect** serial console (3.3V, 115200 baud, accessible through ventilation slots)
3. **Boot** into brnboot and upload U-Boot to memory
4. **Flash** U-Boot permanently to NOR flash
5. **Flash** the NOR sysupgrade image via TFTP

**Detailed serial/TFTP instructions**: See the [OpenWrt wiki page](https://openwrt.org/toh/arcadyan/vgv7510kw22).

### After Flashing

1. Connect to `http://192.168.1.1` via browser
2. Set a root password
3. Configure WiFi, DSL, and network settings

---

## DSL Configuration

> **✓ Vectoring**: The images built by this project **bundle** a vectoring-capable
> DSL firmware (v5.9.1.4 / 5.9.0.D, Annex B) at `/lib/firmware/vdsl.bin` via the
> `dsl-vrx200-vectoring-fw` package — no post-flash firmware swap needed. Just point
> the DSL config at it (`option firmware '/lib/firmware/vdsl.bin'`).
> See **[DSL_FIRMWARE.md](DSL_FIRMWARE.md)** for firmware versions and extraction.

### VDSL (e.g., O2/1&1 Germany)

Edit `/etc/config/network` on the device:

```
config dsl 'dsl'
    option xfer_mode 'ptm'
    option annex 'b'
    option tone 'bv'
    option line_mode 'vdsl'
    option firmware '/lib/firmware/vdsl.bin'
    option ds_snr_offset '60'

config interface 'wan'
    option ifname 'ptm0.7'
    option proto 'pppoe'
    option ipv6 'auto'
    option username 'your_username@your-provider.de'
    option password 'your_password'
```

### ADSL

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

## Flash Layout (with U-Boot)

| Offset | Size | Description |
|---|---|---|
| `0x000000` | 384 KiB | U-Boot |
| `0x060000` | 128 KiB | U-Boot environment |
| `0x080000` | 15744 KiB | Firmware (kernel + rootfs) — sysupgrade images capped at 15232 KiB by `IMAGE_SIZE` |
| `0xFE0000` | 128 KiB | Board config (MAC, WiFi calibration) |

---

## Vectoring DSL Firmware

The built images now include a **vectoring-capable DSL firmware** (v5.9.1.4 / 5.9.0.D, Annex B) extracted from the Fritz!Box 7490 (FRITZ!OS 07.62). This firmware is pre-installed at `/lib/firmware/vdsl.bin` and supports VDSL2 vectoring, which is essential for modern German VDSL2 lines.

### Standalone opkg Package

If you are using a **pre-built OpenWrt image** from the [OpenWrt download page](https://downloads.openwrt.org/releases/24.10.5/targets/lantiq/xrx200/), you can install the vectoring firmware separately:

```bash
# Copy the .ipk to the router (e.g. via scp)
scp dsl-vrx200-vectoring-fw_5.9.1.4-1_mips_24kc.ipk root@192.168.1.1:/tmp/

# On the router:
opkg install /tmp/dsl-vrx200-vectoring-fw_5.9.1.4-1_mips_24kc.ipk
/etc/init.d/dsl_control restart
```

Two `.ipk` packages are provided in the `output/` directory:
- `dsl-vrx200-vectoring-fw_5.9.1.4-1_mips_24kc.ipk` — standalone package (hand-built, works on any mips_24kc OpenWrt)
- `dsl-vrx200-vectoring-fw_5.9.1.4-r1_all.ipk` — OpenWrt build system package (built with the firmware images)

The raw firmware binary `vr9-B-dsl.bin` is also provided for manual installation.

> **Note**: This firmware is proprietary (Lantiq/Intel/MaxLinear). Do not redistribute it.

For more details on DSL firmware versions, see [DSL_FIRMWARE.md](DSL_FIRMWARE.md).

---

## Troubleshooting

- **Build fails with permission error**: Make sure you're NOT running as root
- **Build fails with missing dependency**: Install all prerequisite packages listed above
- **Out of disk space**: Need at least 15 GB free
- **Slow build**: Use `make -j$(nproc)` to parallelize; first build is always slowest
- **Kernel panic after flash**: Try the initramfs image first to test without flashing
- **WiFi not working**: Ensure `kmod-rt2800-pci` and `wpad-basic-mbedtls` are included
- **DSL not connecting**: Verify correct annex (B for Germany), firmware file, and credentials
- **No vectoring**: Ensure `/lib/firmware/vdsl.bin` contains the 5.9.x firmware (check with `strings /lib/firmware/vdsl.bin | grep 5.9`)

## Useful Links

- [OpenWrt Wiki — VGV7510KW22](https://openwrt.org/toh/arcadyan/vgv7510kw22)
- [OpenWrt Downloads — lantiq/xrx200](https://downloads.openwrt.org/releases/24.10.5/targets/lantiq/xrx200/)
- [OpenWrt Forum](https://forum.openwrt.org/)
- [Installing via brnboot web interface](https://forum.lede-project.org/t/installing-lede-u-boot-via-brnboot-web-interface-without-rs232/9857/6)
- [VDSL Firmware Info](https://xdarklight.github.io/lantiq-xdsl-firmware-info/)
- [DSL Firmware Guide for Germany](DSL_FIRMWARE.md)
