#!/bin/bash
#
# build.sh — Automated OpenWrt build script for the O2 Box 6431 (Arcadyan VGV7510KW22)
#
# Usage:
#   ./build.sh              # Build latest stable (v24.10.5)
#   ./build.sh v23.05.6     # Build a specific release
#   ./build.sh main         # Build from development branch
#
# Requirements:
#   - Linux or WSL (Windows Subsystem for Linux)
#   - Build dependencies installed (see README.md)
#   - At least 15 GB free disk space
#   - Do NOT run as root
#

set -euo pipefail

# ============================================================================
# Configuration
# ============================================================================

OPENWRT_VERSION="${1:-v24.10.5}"
OPENWRT_REPO="https://github.com/openwrt/openwrt.git"
BUILD_DIR="$(pwd)/openwrt"
OUTPUT_DIR="$(pwd)/output"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JOBS="$(nproc)"
TARGET="lantiq"
SUBTARGET="xrx200"
DEVICE_BRN="arcadyan_vgv7510kw22-brn"
DEVICE_NOR="arcadyan_vgv7510kw22-nor"

# ============================================================================
# Helper Functions
# ============================================================================

log() {
    echo ""
    echo "============================================================"
    echo "  $1"
    echo "============================================================"
    echo ""
}

error() {
    echo "ERROR: $1" >&2
    exit 1
}

check_not_root() {
    if [ "$(id -u)" -eq 0 ]; then
        error "Do NOT run this script as root. OpenWrt build system refuses to run as root."
    fi
}

check_dependencies() {
    log "Checking build dependencies..."

    local missing=()
    local cmds=(gcc g++ make git python3 gawk wget unzip file)

    for cmd in "${cmds[@]}"; do
        if ! command -v "$cmd" &>/dev/null; then
            missing+=("$cmd")
        fi
    done

    # Check for development headers
    if ! dpkg -l libncurses-dev &>/dev/null 2>&1 && \
       ! dpkg -l libncurses5-dev &>/dev/null 2>&1 && \
       ! rpm -q ncurses-devel &>/dev/null 2>&1; then
        echo "WARNING: libncurses-dev may not be installed"
    fi

    if [ ${#missing[@]} -gt 0 ]; then
        echo ""
        echo "Missing required tools: ${missing[*]}"
        echo ""
        echo "On Debian/Ubuntu, install with:"
        echo "  sudo apt-get install -y build-essential clang flex bison g++ gawk \\"
        echo "    gcc-multilib g++-multilib gettext git libncurses-dev libssl-dev \\"
        echo "    python3-setuptools rsync swig unzip zlib1g-dev file wget xsltproc"
        echo ""
        error "Please install missing dependencies and try again."
    fi

    echo "All basic dependencies found."
}

check_disk_space() {
    local free_kb
    free_kb=$(df --output=avail "$(pwd)" | tail -1)
    local free_gb=$((free_kb / 1024 / 1024))

    if [ "$free_gb" -lt 10 ]; then
        error "Insufficient disk space. Need at least 15 GB free, have ${free_gb} GB."
    fi
    echo "Disk space OK: ${free_gb} GB free"
}

# ============================================================================
# Main Build Steps
# ============================================================================

clone_openwrt() {
    log "Step 1/6: Cloning OpenWrt (${OPENWRT_VERSION})..."

    if [ -d "$BUILD_DIR" ]; then
        echo "OpenWrt directory already exists at $BUILD_DIR"
        echo "Updating existing checkout..."
        cd "$BUILD_DIR"
        git fetch --tags
        git checkout "$OPENWRT_VERSION" || git checkout "origin/$OPENWRT_VERSION"
        cd ..
    else
        if [ "$OPENWRT_VERSION" = "main" ]; then
            git clone "$OPENWRT_REPO" "$BUILD_DIR"
        else
            git clone -b "$OPENWRT_VERSION" --depth 1 "$OPENWRT_REPO" "$BUILD_DIR"
        fi
    fi
}

update_feeds() {
    log "Step 2/6: Updating and installing feeds..."
    cd "$BUILD_DIR"
    ./scripts/feeds update -a
    ./scripts/feeds install -a
}

configure_build() {
    log "Step 3/6: Configuring build for O2 Box 6431..."
    cd "$BUILD_DIR"

    # Check if user provided a diffconfig
    if [ -f "$SCRIPT_DIR/diffconfig" ]; then
        echo "Using provided diffconfig..."
        cp "$SCRIPT_DIR/diffconfig" .config
        make defconfig
    else
        echo "Generating config for O2 Box 6431 (NOR variant - full flash)..."

        # Create minimal config targeting the O2 Box 6431
        cat > .config << 'EOF'
# Target
CONFIG_TARGET_lantiq=y
CONFIG_TARGET_lantiq_xrx200=y
CONFIG_TARGET_MULTI_PROFILE=y
CONFIG_TARGET_DEVICE_lantiq_xrx200_DEVICE_arcadyan_vgv7510kw22-nor=y
CONFIG_TARGET_DEVICE_PACKAGES_lantiq_xrx200_DEVICE_arcadyan_vgv7510kw22-nor=""
CONFIG_TARGET_DEVICE_lantiq_xrx200_DEVICE_arcadyan_vgv7510kw22-brn=y
CONFIG_TARGET_DEVICE_PACKAGES_lantiq_xrx200_DEVICE_arcadyan_vgv7510kw22-brn=""

# LuCI web interface
CONFIG_PACKAGE_luci=y
CONFIG_PACKAGE_luci-base=y
CONFIG_PACKAGE_luci-mod-admin-full=y
CONFIG_PACKAGE_luci-theme-bootstrap=y

# DSL support (Annex B for Germany/Europe)
# NOTE: Bundled firmware lacks vectoring. See DSL_FIRMWARE.md for upgrade instructions.
CONFIG_PACKAGE_dsl-vrx200-firmware-xdsl-b=y
CONFIG_PACKAGE_ltq-vdsl-vr9-app=y
CONFIG_PACKAGE_kmod-ltq-vdsl-vr9=y
CONFIG_PACKAGE_kmod-ltq-vdsl-vr9-mei=y
CONFIG_PACKAGE_kmod-ltq-ptm-vr9=y
CONFIG_PACKAGE_kmod-ltq-atm-vr9=y
EOF

        make defconfig
    fi

    echo ""
    echo "Build configuration complete."
    echo "Target:    $TARGET / $SUBTARGET"
    echo "Devices:   $DEVICE_BRN, $DEVICE_NOR"
    echo ""
}

download_sources() {
    log "Step 4/6: Downloading source packages..."
    cd "$BUILD_DIR"
    make download -j"$JOBS"
}

build_firmware() {
    log "Step 5/6: Building firmware (this will take a while)..."
    echo "Using $JOBS parallel jobs"
    echo "Start time: $(date)"
    echo ""
    cd "$BUILD_DIR"

    if ! make -j"$JOBS"; then
        echo ""
        echo "Build failed with parallel compilation. Retrying with single job..."
        echo "This will show detailed error output."
        echo ""
        make -j1 V=s
    fi

    echo ""
    echo "Build completed at: $(date)"
}

collect_output() {
    log "Step 6/6: Collecting firmware images..."

    mkdir -p "$OUTPUT_DIR"

    local image_dir="$BUILD_DIR/bin/targets/$TARGET/$SUBTARGET"

    if [ ! -d "$image_dir" ]; then
        error "Build output directory not found: $image_dir"
    fi

    # Copy firmware images
    echo "Copying firmware images to $OUTPUT_DIR..."
    echo ""

    local count=0
    for f in "$image_dir"/*vgv7510kw22*; do
        if [ -f "$f" ]; then
            cp -v "$f" "$OUTPUT_DIR/"
            count=$((count + 1))
        fi
    done

    # Also copy sha256sums if available
    if [ -f "$image_dir/sha256sums" ]; then
        grep "vgv7510kw22" "$image_dir/sha256sums" > "$OUTPUT_DIR/sha256sums" 2>/dev/null || true
    fi

    # Copy u-boot images if available
    for uboot_dir in "$image_dir"/u-boot-vgv7510kw22*; do
        if [ -d "$uboot_dir" ]; then
            cp -rv "$uboot_dir" "$OUTPUT_DIR/"
            count=$((count + 1))
        fi
    done

    echo ""
    echo "============================================================"
    echo "  BUILD COMPLETE!"
    echo "============================================================"
    echo ""
    echo "Firmware images are in: $OUTPUT_DIR"
    echo ""
    echo "Files:"
    ls -lh "$OUTPUT_DIR/" 2>/dev/null || true
    echo ""
    echo "Key files:"
    echo "  - *-brn-squashfs-factory.bin    → Initial flash via brnboot recovery"
    echo "  - *-nor-squashfs-sysupgrade.bin → Sysupgrade (after U-Boot installed)"
    echo "  - *-brn-initramfs-kernel.bin    → Test from RAM (no flash write)"
    echo ""
    echo "See README.md for flashing instructions."
}

# ============================================================================
# Entry Point
# ============================================================================

main() {
    log "OpenWrt Build for O2 Box 6431 (VGV7510KW22)"

    echo "Version:    ${OPENWRT_VERSION}"
    echo "Build dir:  ${BUILD_DIR}"
    echo "Output dir: ${OUTPUT_DIR}"
    echo "CPU cores:  ${JOBS}"
    echo ""

    check_not_root
    check_dependencies
    check_disk_space

    clone_openwrt
    update_feeds
    configure_build
    download_sources
    build_firmware
    collect_output
}

main "$@"
