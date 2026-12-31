#!/usr/bin/env python3
"""stall_points.py - where do the player and the AI get stuck, and do the characters animate? Reads game telemetry in
one or more logs.

  python -I stall_points.py <game.log | playtest dir> [more ...] [--tag "TEL "] [--vmin 3] [--min-sec 2] [--radius 800]
  (python = Python 3; python3 on macOS)

Telemetry the game prints (log only, every ~0.25-0.5 s, one line per moving actor), any order of key=value pairs:
  TEL who=Player x=1234 y=-567 z=89 v=42 in=1 pose=23.5
x/y/z = world position in cm, v = speed in the game's own unit, in = 1 while the actor is trying to move (throttle /
move input / AI wants to go; omit it and every slow sample counts). A stall is v < --vmin for at least --min-sec while in=1.
Stalls from all actors and all logs are clustered by position (--radius cm); clusters are listed by total stalled time.
A place where several runs or several actors stall is a level or AI problem until shown otherwise: run
space_check.py near <the printed centres> to see what solid objects are there, and look at a frame from that spot,
before tuning speeds or adding automatic resets. Timestamps come from the Unreal log prefix [YYYY.MM.DD-HH.MM.SS:mmm].

pose = for characters, how far the skeletal mesh's bones are from its reference pose (mean cm over the bones, -1 while
the mesh is off screen; the C++ is in unreal-game-from-scratch/references/build-methods.md 9). Checked on the samples
where the character moves (v >= --vmin, in=1, on screen):
  POSE-REF     every sample under 1 cm: the mesh shows its reference pose (T / A pose) - nothing animates it
  POSE-FROZEN  the value hardly changes while it moves: one pose held, the clips do not advance
Both are faults of the anim setup (no Animation Blueprint, a clip on the wrong skeleton, a montage with no slot to play
in), not of the clips themselves - unreal-content-sourcing 3.
"""
import argparse
import datetime
import math
import os
import re
import sys

TS = re.compile(r"\[(\d{4})\.(\d\d)\.(\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\]")
KV = re.compile(r"(\w+)=(-?[\d.]+|[^\s,;]+)")


def files(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(".log"):
                        yield os.path.join(root, n)
        else:
            yield p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--tag", default="TEL ")
    ap.add_argument("--vmin", type=float, default=3.0)
    ap.add_argument("--min-sec", type=float, default=2.0)
    ap.add_argument("--radius", type=float, default=800.0)
    a = ap.parse_args()
    series, nlines, poses, pose_seen = {}, 0, {}, [False]
    for f in files(a.paths):
        for line in open(f, encoding="utf-8", errors="replace"):
            if a.tag not in line:
                continue
            m = TS.search(line)
            if not m:
                continue
            t = datetime.datetime(*map(int, m.groups()[:6])).timestamp() + int(m.group(7)) / 1000.0
            kv = dict(KV.findall(line.split(a.tag, 1)[1]))
            try:
                x, y, z = float(kv["x"]), float(kv["y"]), float(kv["z"])
                v = float(kv.get("v", kv.get("speed")))
            except (KeyError, TypeError, ValueError):
                continue
            nlines += 1
            moving = kv.get("in", "1") not in ("0", "false")
            series.setdefault((f, kv.get("who", "?")), []).append((t, x, y, z, v, moving))
            try:
                p = float(kv["pose"])
            except (KeyError, ValueError):
                continue
            if p >= 0 and v >= a.vmin and moving:
                poses.setdefault((f, kv.get("who", "?")), []).append(p)
                pose_seen[0] = True
            elif "pose" in kv:
                pose_seen[0] = True
    print("TELEMETRY: %d samples, %d actor tracks" % (nlines, len(series)))
    if not nlines:
        print("No telemetry found. Print log-only lines like 'TEL who=Player x=.. y=.. z=.. v=.. in=1' (see the docstring).")
        print("RESULT: failed (no telemetry)")
        return
    if not pose_seen[0]:
        print("POSE: no pose= values - characters print it (unreal-game-from-scratch/references/build-methods.md 9)")
    else:
        bad = 0
        for (f, who), ps in sorted(poses.items(), key=lambda kv: kv[0][1]):
            if len(ps) < 3:
                continue
            run = os.path.basename(os.path.dirname(f)) or f
            if max(ps) < 1.0:
                bad += 1
                print("POSE-REF %s (%s): %d moving samples, pose never above %.1f cm - the reference (T / A) pose, nothing "
                      "animates this mesh" % (who, run, len(ps), max(ps)))
            elif max(ps) - min(ps) < 0.5:
                bad += 1
                print("POSE-FROZEN %s (%s): %d moving samples, pose stays %.1f-%.1f cm - one pose held while it moves" % (
                    who, run, len(ps), min(ps), max(ps)))
        checked = sum(1 for ps in poses.values() if len(ps) >= 3)
        print("POSE: %d character track(s) checked while moving on screen, %d in the reference or a frozen pose" % (checked, bad))
    stalls = []
    for (f, who), s in series.items():
        s.sort()
        run = []
        for smp in s + [(None,) * 6]:
            slow = smp[0] is not None and smp[4] < a.vmin and smp[5]
            if slow:
                run.append(smp)
                continue
            if run and run[-1][0] - run[0][0] >= a.min_sec:
                n = len(run)
                stalls.append((sum(r[1] for r in run) / n, sum(r[2] for r in run) / n, sum(r[3] for r in run) / n,
                               run[-1][0] - run[0][0], who, os.path.basename(os.path.dirname(f)) or f))
            run = []
    clusters = []
    for st in sorted(stalls, key=lambda s: -s[3]):
        for c in clusters:
            if math.hypot(st[0] - c["x"], st[1] - c["y"]) <= a.radius and abs(st[2] - c["z"]) <= a.radius:
                c["items"].append(st)
                break
        else:
            clusters.append({"x": st[0], "y": st[1], "z": st[2], "items": [st]})
    for c in clusters:
        c["sec"] = sum(i[3] for i in c["items"])
    clusters.sort(key=lambda c: -c["sec"])
    print("STALLS: %d stalls (>= %.1f s below v=%g while trying to move) in %d place(s)" % (len(stalls), a.min_sec, a.vmin, len(clusters)))
    for k, c in enumerate(clusters[:12]):
        whos = sorted(set(i[4] for i in c["items"]))
        runs = sorted(set(i[5] for i in c["items"]))
        print("STALL #%d at %.0f,%.0f,%.0f: %d stall(s), %.0f s, actors %s, runs %d" % (
            k, c["x"], c["y"], c["z"], len(c["items"]), c["sec"], ",".join(whos)[:80], len(runs)))
    if clusters:
        print("NEXT: space_check.py near " + " ".join("%.0f,%.0f,%.0f" % (c["x"], c["y"], c["z"]) for c in clusters[:6]))
    print("RESULT: ok")


if __name__ == "__main__":
    main()
