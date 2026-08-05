# DECT + DSL hardware for an OpenWrt phone setup (DE market)

> Goal: keep DSL + analog/VoIP phones + DECT cordless **with OpenWrt**.
> "5G" below = **5 GHz WiFi band** (these are DSL routers, none have 5G *cellular*).
>
> **Price caveat — read before quoting any number below.** These are *asking* prices
> spot-checked on **2026-08-05** on kleinanzeigen.de/eBay.de (private sellers, defective
> units and bundles excluded), **not sold prices**, and they drift by tens of percent
> within weeks. Treat them as rough bands; for realised prices use the eBay
> **"verkauft/sold"** links below. Hardware/OpenWrt-support columns re-verified
> 2026-08-05 against the OpenWrt 24.10.5 tree, ToH and forum.

## The hard truth about DECT on OpenWrt

**No OpenWrt-supported router can run its DECT base under OpenWrt.** The DECT radio
chips (in FRITZ!Box, Speedport, etc.) are proprietary with closed firmware and have
**no OpenWrt/Linux driver**. Confirmed by OpenWrt/IP-Phone-Forum threads: people who
want DECT either keep a FRITZ!Box on **stock** firmware behind OpenWrt, or add a
**standalone IP-DECT base** that speaks SIP to a PBX (asterisk) on the OpenWrt box.

So in any "DECT router" you buy, **DECT is the one feature that will NOT work on
OpenWrt** — only its DSL/WiFi will. Plan DECT as a separate SIP-DECT appliance.

## Table 1 — DECT-capable DSL routers, and what actually works on OpenWrt

| Router | DSL on OpenWrt | WiFi on OpenWrt | 5 GHz | DECT on OpenWrt | Used price (DE, ~now) | OpenWrt status |
|---|---|---|---|---|---|---|
| **FRITZ!Box 7490** | ✅ VDSL2 vectoring (rock solid — VR9/VRX288) | ✅ 802.11ac | ✅ | ❌ HW present, no driver | **€20–50** (median €30, n=25) | **Fully supported** (lantiq/xrx200) |
| FRITZ!Box 7530 | ✅ VDSL2 35b (VRX518) — **works since 24.10**; broken on 22.03 and earlier | ✅ 802.11ac (ath10k) | ✅ | ❌ | €45–65 (median €50, n=21) | Supported (ipq40xx). **7530 AX is a different Broadcom device and is NOT supported** |
| FRITZ!Box 7430 | ✅ VDSL2 vectoring (VR9) | ✅ 802.11n (ath9k) | ❌ **no 5 GHz radio in the hardware** | ❌ | €15–30 (median €20, n=23) | Supported (lantiq/xrx200) |
| FRITZ!Box 7520 | ⚠️ ✅ on the normal 7520 · ❌ on the **"Typ B"** variant (Realtek RTL8275 — OpenWrt has no Realtek xDSL support at all) | ✅ 802.11ac | ✅ | ❌ HW present (DECT base + 1 FON), no driver | €25–55 (median €40, n=25) | Supported (ipq40xx) — same HW as 7530. **Check for "Typ B" before buying** |
| FRITZ!Box 7590 | ❌ **DSL broken on OpenWrt** (VRX518 needs an AVM PCIe driver hack) | ✅ 802.11ac | ✅ | ❌ | €50–100 | DSL unusable — avoid for DSL |

Legend: ✅ works · ⚠️ works with caveats · ❌ not usable on OpenWrt.

### Links (durable searches — specific auctions expire)
- 7490: [eBay Sofortkauf](https://www.ebay.de/sch/i.html?_nkw=fritzbox+7490&LH_BIN=1) · [eBay Auktion](https://www.ebay.de/sch/i.html?_nkw=fritzbox+7490&LH_Auction=1) · [eBay verkauft (Preis-Referenz)](https://www.ebay.de/sch/i.html?_nkw=fritzbox+7490&LH_Sold=1&LH_Complete=1) · [Kleinanzeigen](https://www.kleinanzeigen.de/s-fritzbox-7490/k0)
- 7530: [eBay Sofortkauf](https://www.ebay.de/sch/i.html?_nkw=fritzbox+7530&LH_BIN=1) · [eBay verkauft](https://www.ebay.de/sch/i.html?_nkw=fritzbox+7530&LH_Sold=1&LH_Complete=1) · [Kleinanzeigen](https://www.kleinanzeigen.de/s-fritzbox-7530/k0)
- 7430: [eBay Sofortkauf](https://www.ebay.de/sch/i.html?_nkw=fritzbox+7430&LH_BIN=1) · [Kleinanzeigen](https://www.kleinanzeigen.de/s-fritzbox-7430/k0)

## Table 2 — IP-DECT bases (the *actual* OpenWrt-compatible DECT solution)

These connect by Ethernet and register to asterisk as SIP extensions; DECT handsets
pair to them. Fully compatible with an OpenWrt PBX.

| Device | Handsets | Works with OpenWrt (SIP) | Price (DE) | Notes |
|---|---|---|---|---|
| **Gigaset N510 IP PRO** | 6 | ✅ asterisk/SIP | used **€30–50**, new ~€100–130 | Classic; your Gigaset handsets pair natively, FRITZ!Fon via GAP |
| Gigaset N670 IP PRO | 20 | ✅ | €120–200 | Bigger/newer |
| Snom M300 (+M25/M65 HS) | 8 | ✅ | used €30–60 | Good value |
| Grandstream DP752 (+DP730) | up to 10 HS | ✅ | €60–90 | Long range |

### Links
- Gigaset N510 IP PRO: [eBay Sofortkauf](https://www.ebay.de/sch/i.html?_nkw=gigaset+n510+ip+pro&LH_BIN=1) · [eBay Auktion](https://www.ebay.de/sch/i.html?_nkw=gigaset+n510+ip+pro&LH_Auction=1) · [Kleinanzeigen](https://www.kleinanzeigen.de/s-n510-ip-pro/k0)

## Recommendation

You **already own the best OpenWrt DSL router there is** — the **FRITZ!Box 7490**
(fully supported VR9; this repo already builds its vectoring firmware). So don't buy
a router for DSL.

1. **Best (mostly-OpenWrt):** OpenWrt box does DSL + routing + **asterisk** PBX
   (your O2 6431 already has DSL+vectoring+FXS, or flash the 7490 to OpenWrt), and
   add a **Gigaset N510 IP PRO (~€30–50 used)** as the DECT base → registers to
   asterisk as an ordinary SIP endpoint (Gigaset lists Asterisk as a supported PBX;
   up to 6 handsets, 6 SIP accounts, 4 parallel external calls).
   *Added cost ≈ €30–50; DSL + WiFi + DECT all usable.*
   > **Handset support is per MODEL, not per brand.** Some Gigaset handsets pair
   > natively with full features, others are rated only "GAP"/"Basic" on this very
   > base — and the two "Gigaset" handsets on your 7490 have **never actually been
   > identified** (the 7490 reports no vendor/model for them, which only says they are
   > non-AVM handsets speaking GAP). Check each handset's exact model against Gigaset's
   > compatibility list before assuming it will keep full functionality; AVM FRITZ!Fon
   > handsets will register in **GAP** mode (basic calling; AVM-specific extras are lost).
2. **Zero-cost:** keep the **7490 on stock firmware** purely as DECT base + ATA
   behind the OpenWrt router. Full FRITZ!Fon DECT features; no purchase; two boxes.
3. **Avoid:** buying a **7590** for an OpenWrt DSL build (DSL doesn't work), and
   expecting **any** router to do DECT under OpenWrt.

> Price caveat: figures are from current listings; for an exact "last-14-days"
> number click the **eBay "verkauft/sold"** links above (live median).
