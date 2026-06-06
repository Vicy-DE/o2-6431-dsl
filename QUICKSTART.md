# Quick Start: Build OpenWrt for O2 Box 6431

## 5-Minute Setup (Copy & Paste)

Open a **Linux terminal** (or WSL on Windows) and run:

```bash
# 1. Install dependencies (Debian/Ubuntu)
sudo apt-get update
sudo apt-get install -y build-essential clang flex bison g++ gawk \
  gcc-multilib g++-multilib gettext git libncurses-dev libssl-dev \
  python3-setuptools rsync swig unzip zlib1g-dev file wget xsltproc

# 2. Clone OpenWrt (latest stable)
git clone -b v24.10.5 --depth 1 https://github.com/openwrt/openwrt.git
cd openwrt

# 3. Set up feeds
./scripts/feeds update -a
./scripts/feeds install -a

# 4. Create device config
cat > .config << 'EOF'
CONFIG_TARGET_lantiq=y
CONFIG_TARGET_lantiq_xrx200=y
CONFIG_TARGET_MULTI_PROFILE=y
CONFIG_TARGET_DEVICE_lantiq_xrx200_DEVICE_arcadyan_vgv7510kw22-nor=y
CONFIG_TARGET_DEVICE_PACKAGES_lantiq_xrx200_DEVICE_arcadyan_vgv7510kw22-nor=""
CONFIG_TARGET_DEVICE_lantiq_xrx200_DEVICE_arcadyan_vgv7510kw22-brn=y
CONFIG_TARGET_DEVICE_PACKAGES_lantiq_xrx200_DEVICE_arcadyan_vgv7510kw22-brn=""
CONFIG_PACKAGE_luci=y
CONFIG_PACKAGE_dsl-vrx200-firmware-xdsl-b=y
CONFIG_PACKAGE_ltq-vdsl-vr9-app=y
CONFIG_PACKAGE_kmod-ltq-vdsl-vr9=y
CONFIG_PACKAGE_kmod-ltq-vdsl-vr9-mei=y
CONFIG_PACKAGE_kmod-ltq-ptm-vr9=y
CONFIG_PACKAGE_kmod-ltq-atm-vr9=y
# Vectoring firmware, baked in at /lib/firmware/vdsl.bin (see note below):
CONFIG_PACKAGE_dsl-vrx200-vectoring-fw=y
EOF
make defconfig

# 5. Download sources
make download -j$(nproc)

# 6. Build (takes 1-3 hours on first run)
make -j$(nproc)

# 7. Find your firmware
ls -la bin/targets/lantiq/xrx200/*vgv7510kw22*
```

> **Note**: `dsl-vrx200-vectoring-fw` is a **custom package** (not in stock OpenWrt).
> Before `make defconfig`, add it to the tree:
> `cp -r /path/to/this/repo/package/firmware/dsl-vrx200-vectoring-fw package/firmware/`
> and drop the firmware in: `cp /path/to/this/repo/output/vr9-B-dsl.bin
> package/firmware/dsl-vrx200-vectoring-fw/files/vdsl.bin`. Or just use the provided
> `diffconfig` (`cp diffconfig .config && make defconfig`). See `CLAUDE.md`.

## Output Files

After the build completes, look in `bin/targets/lantiq/xrx200/` for:

| File | Use |
|---|---|
| `*-brn-squashfs-factory.bin` | First-time flash via recovery web UI |
| `*-nor-squashfs-sysupgrade.bin` | Upgrade via sysupgrade / LuCI |
| `*-brn-initramfs-kernel.bin` | Test from RAM without flashing |

## Next Steps

See [FLASHING.md](FLASHING.md) for how to install the firmware on your router.
