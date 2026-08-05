#
# dsl-vr9-bundle — one-shot DSL capability for a STOCK OpenWrt image
#
# The official OpenWrt images for lantiq/xrx200 ship NO DSL support at all
# (verified against 24.10.5 config.buildinfo / profiles.json: the device
# packages are only kmod-rt2800-pci, wpad-basic-mbedtls, kmod-usb-dwc2,
# kmod-ltq-tapi, kmod-ltq-vmmc, iwinfo).
#
# Installing this meta-package pulls the complete VR9 xDSL stack from the
# official feed and installs the vectoring-capable firmware, turning a stock
# image into a working German Annex-B VDSL2 modem+router.
#
#   opkg install ./dsl-vr9-bundle_1.0-r1_all.ipk
#
# NOTE: it deliberately does NOT pull dsl-vrx200-firmware-xdsl-a/-b-patch
# (~1.15 MB of non-vectoring firmware) — dsl-vrx200-vectoring-fw already
# provides /lib/firmware/vdsl.bin, which is what we point the DSL daemon at.
#
include $(TOPDIR)/rules.mk

PKG_NAME:=dsl-vr9-bundle
PKG_VERSION:=1.0
PKG_RELEASE:=1

PKG_FLAGS:=nonshared
PKG_MAINTAINER:=o2-6431-dsl project

include $(INCLUDE_DIR)/package.mk

define Package/dsl-vr9-bundle
  TITLE:=Complete VR9 VDSL2 (Annex B + vectoring) stack for stock OpenWrt
  SECTION:=firmware
  CATEGORY:=Firmware
  DEPENDS:=@(TARGET_lantiq_xrx200||TARGET_lantiq_xrx200_legacy) \
	+kmod-ltq-vdsl-vr9 \
	+kmod-ltq-vdsl-vr9-mei \
	+kmod-ltq-ptm-vr9 \
	+kmod-ltq-atm-vr9 \
	+kmod-ltq-vectoring \
	+ltq-vdsl-vr9-app \
	+ltq-dsl-base \
	+dsl-vrx200-vectoring-fw \
	+ppp-mod-pppoe
  PKGARCH:=all
endef

define Package/dsl-vr9-bundle/description
  Meta-package that turns a stock OpenWrt lantiq/xrx200 image into a
  vectoring-capable German Annex-B VDSL2 router.

  Pulls the VR9 xDSL kernel modules, the dsl_cpe_control daemon and the
  pre-extracted vectoring firmware (5.9.1.4 / 5.9.0.D) which installs to
  /lib/firmware/vdsl.bin, plus PPPoE.

  After installing, point the DSL config at the firmware:
    uci set network.dsl.annex='b'
    uci set network.dsl.firmware='/lib/firmware/vdsl.bin'
    uci set network.dsl.tone='av'
    uci commit network
    /etc/init.d/dsl_control restart
endef

define Build/Compile
endef

# Ship a ready-made uci-defaults snippet so a fresh install is one step.
define Package/dsl-vr9-bundle/install
	$(INSTALL_DIR) $(1)/etc/uci-defaults
	$(INSTALL_DATA) ./files/99-dsl-vr9-bundle $(1)/etc/uci-defaults/99-dsl-vr9-bundle
endef

$(eval $(call BuildPackage,dsl-vr9-bundle))
