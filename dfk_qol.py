#!/usr/bin/env python3
"""DoDonPachi Resurrection QoL Patch: the fixes and options of the Complete Edition without Smartphone mode (Xbox 360, Japanese and PAL/NTSC versions).

  Drop the game folder on the program, or:  python dfk_qol.py <game folder>

Works like dfk_complete.py, with its own patch data. The iPhone version is not needed.
"""
import multiprocessing
import sys

import dfk_complete

if __name__ == "__main__":
    multiprocessing.freeze_support()
    dfk_complete.DATA_NAME = "dfk_qol_data.bin"
    sys.exit(dfk_complete.main(sys.argv))
