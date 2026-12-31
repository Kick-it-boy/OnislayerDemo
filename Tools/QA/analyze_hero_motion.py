"""Summarize hero movement telemetry captured with -DojoTelemetry."""
import re
import sys
from pathlib import Path

log_path = Path(sys.argv[1])
text = log_path.read_text(encoding="utf-8", errors="replace")

config = re.search(r"HERO_MOVEMENT_CONFIG ([^\r\n]+)", text)
if config:
    print("CONFIG", config.group(1))

time_pattern = r"\[\d{4}\.\d{2}\.\d{2}-(\d{2})\.(\d{2})\.(\d{2}):(\d{3})\]"
pos_pattern = re.compile(time_pattern + r".*TEL HERO_POS X=([-+\d.]+) Y=([-+\d.]+) Z=([-+\d.]+)")
anim_pattern = re.compile(time_pattern + r".*TEL HERO_ANIM State=(\w+) Speed=([-+\d.]+) VZ=([-+\d.]+) Falling=(\d)")
ik_pattern = re.compile(r"TEL HERO_IK Pelvis=([-+\d.]+) LEffector=([-+\d.]+) REffector=([-+\d.]+).*LAlpha=([-+\d.]+) RAlpha=([-+\d.]+)")

position = None
position_time = None
falling = False
last_grounded_z = None
jump = None
jump_index = 0
run_speeds = []
pelvis_values = []
grounded_effectors = []

for line in text.splitlines():
    pos_match = pos_pattern.search(line)
    if pos_match:
        h, m, s, ms = map(int, pos_match.group(1, 2, 3, 4))
        position_time = h * 3600 + m * 60 + s + ms / 1000
        position = tuple(map(float, pos_match.group(5, 6, 7)))
        continue

    anim_match = anim_pattern.search(line)
    if anim_match and position is not None:
        h, m, s, ms = map(int, anim_match.group(1, 2, 3, 4))
        now = h * 3600 + m * 60 + s + ms / 1000
        state = anim_match.group(5)
        speed, vz = map(float, anim_match.group(6, 7))
        is_falling = anim_match.group(8) == "1"
        if state == "Run":
            run_speeds.append(speed)
        if is_falling and not falling:
            jump = {"start": now, "start_z": last_grounded_z if last_grounded_z is not None else position[2], "apex": position[2], "min_vz": vz}
        if is_falling and jump is not None:
            jump["apex"] = max(jump["apex"], position[2])
            jump["min_vz"] = min(jump["min_vz"], vz)
        if not is_falling and falling and jump is not None:
            jump_index += 1
            print(
                f"JUMP {jump_index}: duration={now - jump['start']:.3f}s "
                f"height={jump['apex'] - jump['start_z']:.2f}cm "
                f"min_sampled_vz={jump['min_vz']:.2f}cm/s "
                f"start_z={jump['start_z']:.2f} apex_z={jump['apex']:.2f} "
                f"start_time={jump['start']:.3f} landing_time={now:.3f} landing_z={position[2]:.2f}"
            )
            jump = None
        if not is_falling:
            last_grounded_z = position[2]
        falling = is_falling
        continue

    ik_match = ik_pattern.search(line)
    if ik_match:
        pelvis, left, right, left_alpha, right_alpha = map(float, ik_match.groups())
        pelvis_values.append(pelvis)
        if not falling:
            grounded_effectors.extend((left, right))

if run_speeds:
    print(f"RUN speed_max={max(run_speeds):.2f}cm/s")
if pelvis_values:
    print(f"PELVIS range={min(pelvis_values):.2f}..{max(pelvis_values):.2f}cm")
if grounded_effectors:
    print(f"GROUNDED_EFFECTOR range={min(grounded_effectors):.2f}..{max(grounded_effectors):.2f}cm")
