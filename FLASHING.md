# Flashing OpenWrt on the O2 Box 6431

## Before You Start

- **Back up** any important settings from the stock firmware
- **Note** your DSL credentials (PPPoE username/password)
- Have an Ethernet cable ready

---

## Method 1: BRN Recovery Web Interface (Easiest, No Serial Required)

This method works with the stock bootloader (brnboot) and doesn't require
opening the device or any special hardware.

### What You Need

- The `*-brn-squashfs-factory.bin` firmware image
- A PC with an Ethernet port
- An Ethernet cable

### Steps

1. **Set your PC's IP address** to a static IP:
   - IP: `10.10.10.2`
   - Subnet: `255.255.255.0`
   - Gateway: `10.10.10.1`

2. **Connect** your PC to **LAN port 1** on the O2 Box 6431 with an Ethernet cable

3. **Disconnect** the DSL cable from the router

4. **Power off** the router (unplug power)

5. **Enter recovery mode**:
   - Hold the **reset button** (small hole on the back)
   - While holding reset, **plug in the power**
   - Keep holding reset for about **10 seconds**
   - Release the reset button

6. **Open a browser** and go to: `http://10.10.10.1`
   - You should see the brnboot recovery page
   - If it doesn't load, wait a few seconds and retry
   - If it still doesn't work, try `http://192.168.1.1`

7. **Upload the firmware**:
   - Click "Browse" / "Datei auswählen"
   - Select the `*-brn-squashfs-factory.bin` file
   - Click "Upload" / "Hochladen"

8. **Wait** for the upload and flash to complete (2-5 minutes)
   - The router will reboot automatically
   - The power LED will change from red to green when ready

9. **Change your PC's IP** back to DHCP (automatic)

10. **Access OpenWrt** at `http://192.168.1.1`
    - Default: no password set
    - **Set a root password immediately!**

### Limitations of BRN Method

- Only uses ~7 MiB of the 16 MiB flash
- Less space for packages
- Cannot sysupgrade to NOR images directly

To use the full flash, proceed to Method 2.

---

## Method 2: Full NOR Flash via U-Boot (Serial Required)

This method gives you the full 16 MiB flash and proper sysupgrade support.
You need a 3.3V USB-to-serial adapter.

### What You Need

- A 3.3V USB-to-serial adapter (FTDI, CP2102, CH340, etc.)
- **WARNING**: Do NOT use a 5V adapter — it will damage the router!
- A TFTP server on your PC
- Serial terminal software (screen, minicom, PuTTY)
- The following files:
  - `u-boot-vgv7510kw22_brn/u-boot.bin` (or `u-boot-vgv7510kw22_nor/u-boot.bin`)
  - `*-nor-squashfs-sysupgrade.bin`
  - `*-brn-initramfs-kernel.bin` (optional, for testing)

### Serial Connection

The serial pins are accessible through the ventilation slots on top of the device.

- **Baud rate**: 115200
- **Data bits**: 8
- **Stop bits**: 1
- **Parity**: None
- **Flow control**: None
- **Voltage**: 3.3V

### Step 1: Back Up Original Firmware

**Critical**: Always back up before modifying the flash!

Using the initramfs image and TFTP:

```bash
# In U-Boot (after loading via brnboot):
tftpput 0xB0000000 0x1000000 o2box-fullbackup.bin
```

Or from a running OpenWrt initramfs:

```bash
dd if=/dev/mtd0 of=/tmp/Boot_Params.dump
dd if=/dev/mtd1 of=/tmp/Boot.dump
dd if=/dev/mtd2 of=/tmp/Configuration.dump
dd if=/dev/mtd3 of=/tmp/Certificate.dump
dd if=/dev/mtd4 of=/tmp/Special_Area.dump
dd if=/dev/mtd5 of=/tmp/Primary_Setting.dump
dd if=/dev/mtd6 of=/tmp/Code_Image_0.dump
dd if=/dev/mtd7 of=/tmp/Code_Image_1.dump
# Transfer via scp to your PC
```

### Step 2: Load U-Boot via brnboot

1. Connect serial adapter
2. Open terminal: `screen /dev/ttyUSB0 115200` (Linux) or use PuTTY (Windows)
3. Power on the device
4. Quickly press **Space bar 3 times** to enter brnboot menu
5. Press `!` (exclamation mark) for Administrator Menu
6. Press `m`, then Enter
7. In another terminal, send U-Boot via xmodem:
   ```bash
   sx u-boot-vgv7510kw22_brn/u-boot.bin < /dev/ttyUSB0 > /dev/ttyUSB0
   ```
8. Return to screen terminal, press Enter, then `y`, then Enter
9. U-Boot is now running from RAM

### Step 3: Flash U-Boot Permanently

Set up a TFTP server on your PC (IP: 192.168.1.2) and place the U-Boot NOR binary in the TFTP root.

```
# In U-Boot console:
setenv ipaddr 192.168.1.1
setenv serverip 192.168.1.2

# Download U-Boot NOR binary
tftpboot u-boot-vgv7510kw22_nor/u-boot.bin

# Write to flash
run write-uboot-nor
```

If `run write-uboot-nor` doesn't work, flash manually:

```
# Check filesize
printenv filesize

# Erase and write
erase 0xb0000000 +$filesize
cp.b $fileaddr 0xb0000000 $filesize
```

### Step 4: Flash OpenWrt (NOR Image)

```
# Download OpenWrt NOR image via TFTP
tftpboot openwrt-lantiq-xrx200-arcadyan_vgv7510kw22-nor-squashfs-sysupgrade.bin

# Erase flash area for firmware
erase 0xb0080000 +$filesize

# Write firmware to flash
cp.b $fileaddr 0xb0080000 $filesize

# Boot
boot
```

### Step 5: First Boot

After OpenWrt boots:
1. Connect via `http://192.168.1.1`
2. Set a root password
3. Configure your network/DSL

---

## Upgrading OpenWrt (Sysupgrade)

Once OpenWrt with U-Boot and NOR image is running, you can upgrade via the
web interface or command line:

### Via LuCI Web Interface

1. Go to `System` → `Backup / Flash Firmware`
2. Upload the new `*-nor-squashfs-sysupgrade.bin`
3. Optionally keep settings

### Via Command Line (SSH)

```bash
# Transfer the image to the router
scp openwrt-*-nor-squashfs-sysupgrade.bin root@192.168.1.1:/tmp/

# SSH into the router
ssh root@192.168.1.1

# Flash
sysupgrade /tmp/openwrt-*-nor-squashfs-sysupgrade.bin
```

---

## Restoring Stock Firmware

If you have a backup (from Step 1 of Method 2):

```
# In U-Boot:
setenv ipaddr 192.168.1.1
setenv serverip 192.168.1.2
tftpboot o2box-fullbackup.bin
erase 0xb0000000 +0x1000000
cp.b $fileaddr 0xb0000000 0x1000000
reset
```

---

## Troubleshooting

| Problem | Solution |
|---|---|
| Recovery web UI doesn't appear | Try different LAN ports; make sure DSL cable is disconnected; try IP 192.168.1.1 |
| Upload fails in recovery | Try a smaller browser; disable JavaScript; use Firefox |
| Router doesn't boot after flash | Enter U-Boot (hold button during boot), reflash via TFTP |
| WiFi not working | Install `kmod-rt2800-pci` and `wpad-basic-mbedtls` packages |
| DSL not connecting | Check annex setting (Annex B for Germany), verify credentials |
| No LuCI web interface | Install `luci` via `opkg install luci` (need internet first) |
| "Image too large" error | Use NOR image only after installing U-Boot; BRN is limited to 7 MiB |
