#!/usr/bin/env python3
"""Numeric sanity check + contact sheet for a folder of game screenshots.

usage: python -I shot-stats.py <dir_or_files...> [--sheet out.png] [--cols 3] [--width 480]

Needs Pillow and numpy (`python -m pip install --user pillow numpy`; python3 on macOS).
Prints one line per image and flags problems that a quick glance often misses:

  BLANK      almost no variation (single flat colour / failed render / sky only)
  DARK       mean luma < 28 or > 55 % near-black pixels (unlit scene, black screen, missing lights)
  BLOWN      mean luma > 190 or > 30 % near-white pixels (auto-exposure / over-bright sun / white fog)
  CLIPPED    both > 8 % near-black AND > 8 % near-white in the same frame (exposure fighting itself)
  DEFAULTGRID  large share of 2-tone checker pattern typical of WorldGridMaterial (material never assigned)
  SAME-AS-PREV  frame is almost identical to the previous one (camera/game did not move: orbit or input hook not working)

The flags are a first filter, not a verdict: always LOOK at the images (and the sheet) afterwards.
"""
import sys
import glob
import os

try:
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit('needs pillow + numpy:  "%s" -m pip install --user pillow numpy' % sys.executable)


def collect(args):
    files = []
    for a in args:
        if os.path.isdir(a):
            files += sorted(glob.glob(os.path.join(a, "*.png")) + glob.glob(os.path.join(a, "*.jpg")))
        else:
            files += sorted(glob.glob(a))
    return files


def checker_share(gray):
    """Share of 16x16 blocks that look like a 2-tone high-contrast checker (cheap WorldGridMaterial detector)."""
    h, w = gray.shape
    bh, bw = h // 16, w // 16
    if bh < 4 or bw < 4:
        return 0.0
    g = gray[: bh * 16, : bw * 16].reshape(bh, 16, bw, 16).mean(axis=(1, 3))
    # neighbouring blocks alternate between two levels with strong contrast
    d = np.abs(np.diff(g, axis=1))
    alt = (d > 18).astype(np.float32)
    # a checker flips on every step; a natural edge does not
    flips = alt[:, 1:] * alt[:, :-1]
    return float(flips.mean())


def main():
    argv = sys.argv[1:]
    sheet = None
    cols = 3
    width = 480
    paths = []
    i = 0
    while i < len(argv):
        if argv[i] == "--sheet":
            sheet = argv[i + 1]; i += 2
        elif argv[i] == "--cols":
            cols = int(argv[i + 1]); i += 2
        elif argv[i] == "--width":
            width = int(argv[i + 1]); i += 2
        else:
            paths.append(argv[i]); i += 1
    files = collect(paths)
    if not files:
        sys.exit("no png/jpg files found")

    rows = []
    prev_small = None
    thumbs = []
    for f in files:
        im = Image.open(f).convert("RGB")
        a = np.asarray(im, dtype=np.float32)
        luma = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
        mean = float(luma.mean())
        std = float(luma.std())
        dark = float((luma < 12).mean())
        white = float((luma > 245).mean())
        small = np.asarray(im.resize((64, 36)), dtype=np.float32)
        diff = None if prev_small is None else float(np.abs(small - prev_small).mean())
        prev_small = small
        flags = []
        if std < 6:
            flags.append("BLANK")
        if mean < 28 or dark > 0.55:
            flags.append("DARK")
        if mean > 190 or white > 0.30:
            flags.append("BLOWN")
        if dark > 0.08 and white > 0.08:
            flags.append("CLIPPED")
        if checker_share(luma) > 0.12:
            flags.append("DEFAULTGRID?")
        if diff is not None and diff < 1.5:
            flags.append("SAME-AS-PREV")
        rows.append((os.path.basename(f), im.size, mean, std, dark, white, diff, flags))
        t = im.copy()
        t.thumbnail((width, int(width * 0.75)))
        thumbs.append((os.path.basename(f), t, flags))

    print("%-24s %-10s %6s %6s %6s %6s %6s  %s" % ("file", "size", "mean", "std", "black", "white", "dprev", "flags"))
    bad = 0
    for name, size, mean, std, dark, white, diff, flags in rows:
        print("%-24s %-10s %6.1f %6.1f %5.0f%% %5.0f%% %6s  %s" % (
            name[:24], "%dx%d" % size, mean, std, dark * 100, white * 100, "-" if diff is None else "%.1f" % diff, " ".join(flags) or "ok"))
        bad += 1 if flags else 0
    print("SUMMARY: %d images, %d flagged" % (len(rows), bad))

    if sheet:
        cw = max(t.size[0] for _, t, _ in thumbs)
        ch = max(t.size[1] for _, t, _ in thumbs)
        n = len(thumbs)
        r = (n + cols - 1) // cols
        label_h = 18
        out = Image.new("RGB", (cols * cw, r * (ch + label_h)), (24, 24, 24))
        d = ImageDraw.Draw(out)
        for k, (name, t, flags) in enumerate(thumbs):
            x = (k % cols) * cw
            y = (k // cols) * (ch + label_h)
            out.paste(t, (x, y + label_h))
            d.text((x + 4, y + 3), "%s %s" % (name, " ".join(flags)), fill=(255, 200, 80) if flags else (180, 255, 180))
        out.save(sheet)
        print("SHEET:", os.path.abspath(sheet))


if __name__ == "__main__":
    main()
