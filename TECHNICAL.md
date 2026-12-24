# Technical notes

For players, everything you need is in the [README](README.md).

## What is patched

| | Japanese (`435A07DC`) | PAL/NTSC (`545A07D2`) |
|---|---|---|
| Title update | built in (`TU_11LK1US...G3`) | none needed |
| `default.xex` | menus, mode list, training pages, replay list, options, sound settings | same |
| `dat170.bin` | new module: Smartphone mode, made from `dat12.bin` (Ver 1.5) | same |
| `dat12.bin`, `dat163.bin` | Auto Bomb choice in Ver 1.5 and Novice, Restart music fix | same |
| `dat112.bin` | Arrange A: crash fix, Boss2 training start, Restart music fix | same |
| `dat222.bin` | Arrange B: title update only | not changed, not written |
| `dat15.bin` (Black Label DLC) | Last Boss training row | same |
| `dat111.bin` (Ver 1.51 DLC) | Auto Bomb choice, 14-digit score, results screen fix | Auto Bomb choice, 14-digit score |
| `res/DISKDATA/*` | edited sprite sheets in eight archives | same |
| sound pack (new) | the iPhone soundtrack as a content package | same |

The two DLC modules are written into the game folder and loaded from there. The DLC packages themselves aren't changed and have to stay installed.

The PAL/NTSC modules were built later than the Japanese title update from the same source, so every hook was moved to its new address and checked again.

## How the files are built

`dfk_data.bin` is a zip with, for each version, a list of changes (`jp.json`, `pal.json`) and the new data (`jp.new`, `pal.new`).

- **Program files:** the source is unpacked (and title-updated, for the Japanese version), the changed bytes are written, and the XEX is packed again without compression or encryption, with a new hash chain.
- **`res` archives:** pictures are LZSS streams (flag bits and a payload, 2 KB window). Changed pictures aren't compressed again. The patch keeps the game's own stream and replaces only the tokens whose output differs, so it is small and takes no time to apply.
- **iPhone graphics:** `ios_art.py` makes Hibachi's sprites, the portrait, the icon and the title label from two pages in the player's `.ipa` (`data0047` and `data0304`) and places them on the sheets. The patch data stores changed bytes only as the difference (XOR) from that result, so none of the iPhone pictures are in the download, and the finished files are always the same.
- **iPhone soundtrack:** `soundtrack.py` joins the intro and loop of each tune (22.05 kHz WAV), brings them to 44.1 kHz with loop points on multiples of 128 samples, and puts the encoded files into a content package. `xma.py` is a small XMA2 encoder written for this patcher: 4 x 128 samples a frame, mid/side for all bands, one set of scale factors a frame, about 140 kbit/s. The console's decoder turns scale factors below 0 into loud noise, while FFmpeg plays them normally, so the encoder keeps them between 2 and 32.
- The `.ipa` data files are XORed with a four-byte key. The program inside the `.ipa` isn't needed.
- Every source file and every result is checked by SHA-1. If a check fails, nothing is left in the output folder. The soundtrack is the only part without a fixed checksum.

## The Restart music fix

When a stage is restarted, the original code picks the music before it sets the new route. The three route reads in the restart code now return the route that is about to be set. This applies to `dat12.bin`, `dat112.bin`, `dat163.bin` and `dat170.bin`. Black Label sets the route first, and Ver 1.51 and Arrange B have a fixed route there, so they don't need it.

## The QoL Patch

`dfk_qol.py` runs the same patcher with `dfk_qol_data.bin`. All the `dat` modules it writes come out the same as in the Complete Edition. `dat170.bin`, the sound pack and the boot intro are left out. `default.xex` has only the hooks for the Auto Bomb choice, the 14-digit score in Ver 1.51 (always on, there is no SCORE CAP option), the last boss settings, the title voice and loading the two DLC modules. Two `res` archives change, for the Auto Bomb plates.

## Running from source

`pip install -r requirements.txt`, then `python dfk_complete.py "path\to\game folder" "path\to\iphone.ipa"` (the `.ipa` can also be in the game folder). The releases are built with NumPy 2.5.4 and Pillow 13.0.0. If a file fails its check, try these versions. The game folder is only read; the result goes into `COPY TO XBOX` next to the script.

The `.exe` is made with PyInstaller:

`pyinstaller --onefile --console --name "DoDonPachi Resurrection Patcher" --add-data "dfk_data.bin;." dfk_complete.py`

`pyinstaller --onefile --console --name "DoDonPachi Resurrection QoL Patcher" --add-data "dfk_qol_data.bin;." dfk_qol.py`

## Files

| File | Purpose |
|---|---|
| `dfk_complete.py` | the patcher |
| `dfk_data.bin` | patch data for both versions |
| `dfk_qol.py`, `dfk_qol_data.bin` | the QoL Patch and its data |
| `respatch.py` | puts the files together |
| `iphone.py`, `ios_art.py` | read the `.ipa`, make the sprites |
| `soundtrack.py`, `xma.py`, `xma_tables.py` | make the sound pack, XMA2 encoder and its tables |
| `stfs.py`, `lzx.py`, `xexcommon.py`, `xexpatch.py`, `xexbuild.py`, `xexverify.py` | STFS, LZX and XEX2 format support |

## Credits

XEX2, STFS and LZX format details from the [xenia](https://github.com/xenia-project/xenia) project (ported, not run). The rebuilt `.xex` layout follows xsdk's `elf2xex`.

The XMA2 stream format was worked out from [FFmpeg](https://ffmpeg.org)'s WMA Pro / XMA decoder. The code tables in `xma_tables.py` come from its `wmaprodata.h` (copyright the FFmpeg developers) and stay under the GNU LGPL 2.1 or later: https://www.gnu.org/licenses/old-licenses/lgpl-2.1.html
