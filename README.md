<p align="center"><img src="screens/cover_jp.jpg" width="260" alt="Japanese version cover"> &nbsp; <img src="screens/cover_pal.jpg" width="260" alt="PAL version cover"></p>

# DoDonPachi Resurrection Complete Edition (Xbox 360)

A fan patch that adds the **Smartphone mode** of the iPhone version to **DoDonPachi Resurrection** (Dai-Fukkatsu) on Xbox 360, together with new training options and fixes for the other modes.

It works with the **Japanese** version and the **PAL/NTSC** version.

[How to install](#how-to-install) · [What's new in detail](#whats-new-in-detail) · [Something went wrong?](#if-something-goes-wrong)

- **Smartphone mode**, with its own scoring system, the Hyper Cannon and **Hibachi as a playable ship**.
- **Two sets of rules**: the original iPhone rules, or the new 2.0 rules, where the multiplier goes up to 99,999.
- **The iPhone soundtrack**, made from your own copy of the iPhone version.
- **Training, replays and rankings** for Smartphone mode.
- **Auto Bomb on or off** in Ver 1.5, Ver 1.51 and Novice, chosen on the style select screen.
- **Zatsuza and Hibachi practice**: go straight to the last boss in Black Label and Arrange A training.
- **Scores with 14 digits** in Ver 1.51.
- **Fixes** for a crash in Arrange A and for the results screen in Ver 1.51.

## See it in action

| | |
|---|---|
| **Smartphone mode**<br><img src="screens/smartphone.gif" width="280"><br>Graze bullets to push the gauge to M and watch the multiplier climb. | **Hyper Cannon**<br><img src="screens/hyper.gif" width="280"><br>Spin the ship during a hyper to charge it up. |
| **Play as Hibachi**<br><img src="screens/ship_select.gif" width="280"><br>The final boss joins the three regular ships. | **Zatsuza practice**<br><img src="screens/zatsuza.gif" width="280"><br>Pick your last boss in Black Label training. |

<p align="center"><b>Smartphone training</b><br><img src="screens/training.gif" width="480"><br>Set up the exact situation you want to practise, with 2.0 or iOS rules.</p>

<p align="center"><b>2.0 or iOS rules</b><br><img src="screens/rules_switch.gif" width="280"><br>Press BACK on the Smartphone title screen to switch.</p>

<p align="center"><b>A new card on the mode select screen</b><br><img src="screens/mode_select.gif" width="480"></p>

Recorded on a real Xbox 360.

## What you need

- An **RGH/JTAG** Xbox 360.
- **Your own copy of the game**, extracted to a folder with `default.xex`, `dat12.bin` and `res` in it. If yours is a Games on Demand package, extract it first.
- **Your own copy of the iPhone version**: the `.ipa` file of **DoDonPachi Resurrection HD** (1.0.0 or 1.0.1.3). Hibachi's graphics and the Smartphone soundtrack are made from it, so they aren't in the download. The older version that isn't HD doesn't work.
- **Japanese version only:** the game's **title update**, a file called `TU_11LK1US_000000C000000.00000000000G3`. It's on your console in `Content\0000000000000000\435A07DC\000B0000\`.
- **If you have the DLC** (Black Label or Ver 1.51): the DLC files too, so the patcher can update them. They're on your console in `Content\0000000000000000\435A07DC\00000002\` (Japanese) or `Content\0000000000000000\545A07D2\00000002\` (PAL/NTSC). Without the DLC, everything else still works.
- A Windows PC with about 2 GB of free memory. You don't need to install anything on it.

## How to install

1. **Download** the zip from the [Releases](../../releases/latest) page and unzip it.
2. **Copy the game folder** from your console to your PC. Put the iPhone `.ipa` file, the title update (Japanese version) and your DLC files inside it.
3. **Drag the game folder onto `DoDonPachi Resurrection Patcher.exe`** and wait for "Done!". It takes a few minutes, because the soundtrack has to be converted. The patcher finds out by itself which version you have.
4. Open the new `COPY TO XBOX` folder. **Copy everything inside `1 - Game folder`** over the game on your console, replacing the old files.
5. **Copy the `Content` folder inside `2 - Hard drive`** to the hard drive of your console (Hdd1), where there already is a `Content` folder. This adds the iPhone soundtrack.
6. In Aurora or FSD, **turn off the title update** for the game. The patched Japanese version already includes it.

Leave your DLC installed on the console. The patcher never changes the game folder on your PC, so keep it as your backup.

## If something goes wrong

- **Windows says it protected your PC.** That happens with small programs that aren't signed. Click **More info**, then **Run anyway**. You can also run the patcher from its source code, see [TECHNICAL.md](TECHNICAL.md).
- **"... is not the original file"**: the patcher needs untouched files from the game disc. Make a fresh copy of the game and try again.
- **"Your copy of the iPhone version is missing"** or **"This iPhone copy can't be used"**: put the `.ipa` file of the HD version into the game folder, next to `default.xex`.
- **"The title update file is missing"**: put the `TU_11LK1US...` file into the game folder, next to `default.xex`.
- **"Not patched, because the DLC was not in the game folder"**: that's fine if you don't have the DLC. If you do, copy its files into the game folder and run the patcher again.
- **The game doesn't start, or nothing has changed:** check that the title update is turned off, and that you copied the `res` folder as well.
- **Smartphone mode plays the Ver 1.5 music:** the soundtrack file isn't on the console yet. See step 5 above.
- **To undo the patch:** copy your original game folder back to the console and turn the title update on again. You can delete the soundtrack in `Content\0000000000000000\435A07DC\00000002\` (Japanese) or `...\545A07D2\00000002\` (PAL/NTSC).

## What's new in detail

### Smartphone mode

Choose the **Smartphone** card on the mode select screen. The stages and enemies are the ones from the Xbox 360 game, but you score as in the iPhone version:

- **The S/M gauge** at the top of the screen shows where you stand. Destroying enemies moves it towards **S**, and grazing bullets moves it towards **M**.
- **On M**, every bullet you graze raises the multiplier.
- **On S**, enemies drop star items that are worth more the higher your multiplier is, but the multiplier slowly counts down.
- **Hypers** protect you while your ship spins, and no laser can hurt you until the hyper is over. Turn the stick to spin it. The more you spin, the stronger the **Hyper Cannon** that follows.
- **Four ships**: Type A, B and C, and **Hibachi**.
- **Auto Bomb** can be switched on or off on the ship select screen with left and right.

### 2.0 rules and iOS rules

Press **BACK** on the Smartphone title screen to switch. The badge under the logo shows which rules are on, and so do rankings and replays.

| | 2.0 | iOS |
|---|---|---|
| Multiplier limit | x99,999 | x1,000 |
| Grazing several bullets at once | Counts more | Counts as one |
| Grazing with the gauge all the way on M | Counts double | No bonus |
| Flashing white bee | +1000 | +150 |
| Spins for the Hyper Cannon (small, medium, full) | 2, 4, 6 | 3, 5, 8 |
| Hyper Cannon damage | Always the same | More spins, more damage |
| Bullets hit by the Hyper Cannon | Always become stars | Become stars, except when the gauge is on M |
| Multiplier countdown on S | Slower | Twice as fast |
| Most bombs you can carry | One more after each lost ship | 3 |
| Enemy bullets | As on Xbox 360 | About half as many, and a little slower |
| Extra ships at | 1 and 3 billion points | 100 and 500 million points |

### Smartphone training

Practise any stage with your choice of ship (Hibachi included), rules (2.0 or iOS), hyper charge, S/M gauge position, multiplier and Auto Bomb setting.

### Replays and rankings

Smartphone runs can be saved and watched like those of any other mode. They have their own label in the replay list and in the rankings.

### Auto Bomb (Ver 1.5, Ver 1.51 and Novice)

Black Label lets you choose whether a bomb goes off by itself when you're hit. Now you can do the same in these three modes: press left or right on the style select screen. The training menus have the choice too, and replays show which one was used.

### Last boss practice

- **Black Label training** (DLC): the new **Last Boss** setting can be Off, Hibachi or Zatsuza. Zatsuza only appears with Strong style.
- **Arrange A training**: **Boss2** at the end of Stage 5 now takes you to Hibachi.

### Ver 1.51 (DLC)

- The score no longer stops at 9,999,999,999,999. It can have 14 digits, in the game, in the rankings and in replays. If you prefer the original limit, turn on **SCORE CAP** in the options.
- Japanese version: parts of the stage results screen could be missing. That's fixed. The PAL/NTSC version never had this problem.

### Other changes

- The announcer now says the game's name on the main title screen. The recording was already in the game files, but never used.

- **Arrange A** could crash if you switched between normal and boosted shots and used a hyper at the same moment, with auto-fire held down. It no longer does.
- **Ver 1.5, Novice, Arrange A and Smartphone mode**: Restart plays the right music when you change route between stages. The original game plays the wrong track.

## Good to know

- **You can change the music.** Smartphone mode plays the iPhone soundtrack, and the sound options let you pick another one.
- **Second loop in Smartphone mode:** collect 45 bees for the Ura loop, or 35 for the Omote loop. With iOS rules, using no more than 2 bombs also gets you the Omote loop. I haven't been able to test these conditions in a full run yet, so if you get there, please open an issue and tell me what happened.
- The new menu texts are in Japanese in the Japanese version and in English in the PAL/NTSC version.

## Credits

- DoDonPachi Resurrection, its artwork and its music © CAVE. This is an unofficial fan patch, not affiliated with CAVE or Microsoft.
- Thanks to the [Xenia](https://github.com/xenia-project/xenia) and [FFmpeg](https://ffmpeg.org) projects, whose work on Xbox 360 file and sound formats made the patcher possible.

How the patch works, for developers: see [TECHNICAL.md](TECHNICAL.md).

## License

The patcher's code is free to use and share under the MIT license (see `LICENSE`), except for one file with FFmpeg's tables (see `TECHNICAL.md`). The artwork belongs to CAVE. You need your own copies of the game and of the iPhone version: the patcher builds the new files from yours, and the download only adds what is new or edited.
