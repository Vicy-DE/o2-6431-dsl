# Place the proprietary firmware here

This package installs `vdsl.bin` to `/lib/firmware/vdsl.bin` in the image.

The binary itself is **not** committed (proprietary AVM/Lantiq firmware,
redistribution not permitted). Before building, drop it in here:

```bash
cp ../../../../output/vr9-B-dsl.bin ./vdsl.bin
```

`output/vr9-B-dsl.bin` is the v5.9.1.4 / 5.9.0.D Annex-B vectoring firmware
extracted from the Fritz!Box 7490 (FRITZ!OS 07.62),
SHA1 `44bea59174182a6b257f71dd81434fa366ae95b0`, 908,916 bytes.
See `DSL_FIRMWARE.md` for extraction details.
