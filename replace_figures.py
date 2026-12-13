#!/usr/bin/env python3
"""
Replace the three figures in the Word version of the paper with the PNGs
produced by ups_analysis.py.

The .docx stores its pictures as word/media/figure1.png ... figure3.png.
This script copies the document and swaps those three files; text, captions,
layout and picture frame sizes are left unchanged.

Usage:
  python replace_figures.py paper/UPS_paper_INFOTEH2027.docx \
      --results results --out paper/UPS_paper_INFOTEH2027.docx
"""
import argparse
import shutil
import struct
import tempfile
import zipfile
from pathlib import Path

MAPPING = {  # picture inside the .docx -> file written by ups_analysis.py
    "word/media/figure1.png": "fig1_efficiency_boxplot.png",
    "word/media/figure2.png": "fig2_annual_loss.png",
    "word/media/figure3.png": "fig3_regional_co2e_col.png",
}


def png_size(data):
    """Width and height in pixels from a PNG header."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG file")
    return struct.unpack(">II", data[16:24])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docx", help="Word file to update")
    ap.add_argument("--results", default="results", help="folder with the new PNGs")
    ap.add_argument("--out", help="output .docx (default: overwrite the input)")
    a = ap.parse_args()

    src = Path(a.docx)
    out = Path(a.out) if a.out else src
    new = {}
    for inner, fname in MAPPING.items():
        path = Path(a.results) / fname
        if not path.exists():
            raise SystemExit(f"Missing {path}; run ups_analysis.py first.")
        new[inner] = path.read_bytes()

    with zipfile.ZipFile(src) as zin:
        names = zin.namelist()
        for inner in MAPPING:
            if inner not in names:
                raise SystemExit(f"{inner} not found in {src}; is this the right document?")
        tmp = Path(tempfile.mkstemp(suffix=".docx")[1])
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.filename.endswith("/"):
                    continue  # skip folder entries
                data = new.get(item.filename, zin.read(item.filename))
                if item.filename in new:
                    old_w, old_h = png_size(zin.read(item.filename))
                    w, h = png_size(data)
                    note = "" if abs(old_w / old_h - w / h) < 0.01 else "  WARNING: aspect ratio changed"
                    print(f"{item.filename}: {old_w}x{old_h} -> {w}x{h} px{note}")
                zout.writestr(item, data)

    shutil.move(tmp, out)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
