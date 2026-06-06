include $(TOPDIR)/rules.mk

PKG_NAME:=dsl-vrx200-vectoring-fw
PKG_VERSION:=5.9.1.4
PKG_RELEASE:=1

PKG_FLAGS:=nonshared

include $(INCLUDE_DIR)/package.mk

define Package/dsl-vrx200-vectoring-fw
  TITLE:=VRX200 VDSL2 Vectoring Firmware (Annex B)
  SECTION:=firmware
  CATEGORY:=Firmware
  DEPENDS:=@(TARGET_lantiq_xrx200||TARGET_lantiq_xrx200_legacy) +kmod-ltq-vdsl-vr9
  PKGARCH:=all
endef

define Package/dsl-vrx200-vectoring-fw/description
  Pre-extracted vectoring-capable DSL firmware (v5.9.1.4/5.9.0.D)
  for Lantiq VRX200 based devices (e.g. O2 Box 6431).
  Extracted from Fritz!Box 7490 (FRITZ!OS 07.62).
  Supports VDSL2 Annex B with Vectoring.
  This firmware is proprietary and may not be redistributed.
endef

define Build/Compile
endef

define Package/dsl-vrx200-vectoring-fw/install
	$(INSTALL_DIR) $(1)/lib/firmware
	$(INSTALL_DATA) ./files/vdsl.bin $(1)/lib/firmware/vdsl.bin
endef

$(eval $(call BuildPackage,dsl-vrx200-vectoring-fw))
