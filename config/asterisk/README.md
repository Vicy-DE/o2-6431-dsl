# Faxinator: analog fax port on the OpenWrt box (O2 Box 6431) — as deployed

Goal: plug a physical **fax machine** into an FXS (TAE) port on the 6431 so it works
as the "Faxinator" (#3100374), with the FRITZ!Box 7490 (192.168.178.1) as the phone
gateway over the WiFi-relay link.

## Why this is split: firmwares embedded, asterisk via opkg
The full image with asterisk baked in is **14.4 MB** and would **not sysupgrade** on
this **62 MB-RAM** box (sysupgrade needs the image in RAM during the pivot → it
failed/watchdog-reset every time). So instead:

1. **Slim image (8.45 MB)** flashed via sysupgrade — small enough for the RAM. It
   embeds only the **firmwares + kernel modules** (matched to the kernel):
   wifi (rt2800 + fw + wpad-SAE), DSL kmods + `vdsl.bin` vectoring fw, the FXS voice
   stack (`kmod-ltq-tapi`, `kmod-ltq-vmmc` → `voice_ar9_firmware.bin`, `vr9_bbd_fxs.bin`),
   relayd, pppoe. **No LuCI, no asterisk** → leaves a ~7 MB overlay.
2. **asterisk installed via opkg** into that overlay (official 24.10.5 feeds):
   ```
   opkg update
   opkg install asterisk-chan-lantiq asterisk-res-fax-spandsp asterisk-codec-alaw asterisk-chan-sip
   ```
   We use **chan_sip**, NOT pjsip: pjsip + pjproject libs (~3 MB) overflowed the
   overlay; chan_sip is light and still does SIP + T.38. The asterisk *kernel*
   dependency (`kmod-ltq-vmmc`) is already embedded, so no vermagic problems.

## One-time fix needed after installing chan_sip
`/etc/asterisk/modules.conf` ships `noload = chan_sip.so` → change to
`load = chan_sip.so` (so it auto-loads; there is no pjsip to conflict with):
```
sed -i 's/^noload = chan_sip.so/load = chan_sip.so/' /etc/asterisk/modules.conf
```

## Config (these three files → /etc/asterisk/)
`lantiq.conf` (FXS), `sip.conf` (chan_sip trunk to the 7490, T.38), `extensions.conf`
(dialplan). Then:
```
uci set asterisk.general.enabled='1'; uci commit asterisk
/etc/init.d/asterisk enable && /etc/init.d/asterisk restart
```
Plug the fax into **FON1** (`LANTIQ/1`).

## One-time step on the FRITZ!Box 7490 (you do this — the SIP password isn't readable out)
1. http://fritz.box → *Telefonie → Telefoniegeräte → Neues Gerät einrichten*.
2. **Telefon** → connection **LAN/WLAN (IP-Telefon)**, name e.g. `faxinator`.
3. Set **Anmeldedaten**: a username + password → put these into `sip.conf` as
   `FB_USER` / `FB_PASS` (3 places), then `asterisk -rx "sip reload"`.
4. Assign **incoming + outgoing** number = 3100374 (Faxinator).
5. Verify: `asterisk -rx "sip show registry"` → must show **Registered**.

## Verify / status
```
asterisk -rx "module show like chan_lantiq"   # Running
asterisk -rx "module show like chan_sip"       # Running
asterisk -rx "sip show registry"               # Registered (after step above)
asterisk -rx "fax show capabilities"           # SEND RECEIVE T.38 G.711 GATEWAY
```

## Phone LED on active call (`green:telefon`)

`telled-monitor` + `telled.init` light the front **telefon** LED whenever asterisk
has an active channel (phone/fax ringing or connected), off otherwise. asterisk
runs non-root so it can't write `/sys/class/leds`; this runs as a root procd
service instead, polling `core show channels` every 2 s (self-correcting). Install:
```
cp telled-monitor /usr/bin/telled-monitor && chmod +x /usr/bin/telled-monitor
cp telled.init /etc/init.d/telled && chmod +x /etc/init.d/telled
/etc/init.d/telled enable && /etc/init.d/telled start
```

## Reality check (fax over VoIP)
Confirmed working on-box: asterisk runs (~26 MB RAM free), FXS + SIP + T.38 gateway
all loaded. End-to-end fax (analog → T.38 → SIP → WiFi-relay → 7490 → DSL) still
depends on the far side; if flaky, set the fax to 9600 baud + ECM off, keep
`echocancel = off`. Robust fallback remains the 7490's own FON port.
