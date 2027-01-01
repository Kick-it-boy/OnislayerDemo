"""retarget_anims.py - give a humanoid character the engine's animations: IK Rigs for the source and the target mesh,
an IK Retargeter, then a batch retarget of clips, blend spaces, montages and Animation Blueprints (an Animation
Blueprint is duplicated for the target skeleton and plays the retargeted clips). What the editor's "Retarget
Animations" window does, as a stage that runs again.

  ue-run-python.ps1 -Project X.uproject -Script retarget_anims.py -ScriptArgs "<target mesh> <dest folder> [<asset> ...] [source=<mesh>] [chains=<file.json>] [prefix=<text>]"
  On macOS / Linux run it as a commandlet: -run=pythonscript -script="<this file> <args>"
  (unreal-game-from-scratch/references/engine-commands.md, "Python stages"). Arguments must not contain spaces.

  <target mesh>  /Game/... skeletal mesh of the character (import its FBX with import_assets.py ... skeletal)
  <dest folder>  where the IK Rigs, the retargeter and the new animation assets go, e.g. /Game/Characters/Hero/Anims
  <asset>        clips, blend spaces, montages, Animation Blueprints or folders of them on the SOURCE skeleton.
                 Default: the template mannequin's ABP_Unarmed - an idle / walk / run / jump state machine whose blend
                 space and clips come along. The character uses it as: skeletal mesh <target mesh>, anim class
                 <dest folder>/ABP_Unarmed (printed at the end).
  source=<mesh>  the mesh the assets play on. Default /Game/Characters/Mannequins/Meshes/SKM_Manny_Simple: the
                 template character pack. A project made from TP_ThirdPersonBP has it; otherwise add it with
                 `ue-new-project.ps1 -ProjectDir <project> -AddPacks Characters` (unreal-game-from-scratch), or copy the
                 contents of <Engine>/Templates/TemplateResources/High/Characters/Content into <Project>/Content/Characters.
                 The pack's assets reference each other at /Game/Characters/...: copied anywhere else they load without a
                 skeleton and the Animation Blueprint loses its nodes.
  chains=<file.json>  the target's chains by hand, when neither the engine's skeleton templates nor the name rules find
                 them, with the chain names the source rig prints in its RIG lines:
                 {"pelvis": "hips", "Spine": ["spine1", "chest"], "Neck": ["neck", "neck"], "Head": ["head", "head"],
                  "LeftArm": ["upperarm_l", "hand_l"], "LeftLeg": ["thigh_l", "foot_l"], ...} (Right* the same way;
                 LeftClavicle / LeftFoot ... are optional)
  prefix=<text>  name prefix of the new animation assets (default: none, the names stay the same in <dest folder>)

Target chains come from the engine's skeleton templates (UE4/UE5 mannequin, MetaHuman, Mixamo, CC4, Daz, Rigify metarig
and others); when none matches (e.g. Blender rigs with DEF- bones), from bone names and the hierarchy (thigh/upleg,
calf/shin/leg, upper_arm, forearm, hand, spine, neck, head; left/right as l/L/Left before or after the name).
Root motion goes to the skeleton's top bone, which the engine locks and extracts it from. A target whose reference
pose carries a scale (an FBX armature exported at x100) gets that scale written back into every retargeted clip: the
retargeter writes scale 1, which shrinks such a character to a point.
Prints RIG lines (the bones of every chain on both skeletons - a leg chain that ends in a toe or a twist bone is a
wrong guess: pass chains=), MAP and RETARGET lines, and a CHECK line per clip: how far legs and arms turn, how far the
poses get from the reference pose, and the body's size against it. "moves" is the expected verdict; STILL / REFPOSE
= the limbs do not move; SHRUNK / STRETCHED = the body lost its size. Then look at it: asset_lineup.py ...
anim=<clip> (unreal-visual-qa) shows the character at several moments of a clip side by side, then play the game.
Running it again reconfigures the same rigs and retargeter and overwrites the clips in <dest folder>; a blend space or
Animation Blueprint made by an earlier run is kept (a character using it keeps working) and plays the new clips. Do
not run it while a game or editor has these assets loaded.
"""
import json
import math
import re
import sys

import unreal

argv = sys.argv[1:]
pos = [a for a in argv if "=" not in a]
opt = dict(a.split("=", 1) for a in argv if "=" in a)
if len(pos) < 2:
    raise SystemExit("usage: retarget_anims.py <target mesh> <dest folder> [<asset> ...] [source=<mesh>] [chains=<json>] [prefix=<text>]")
TARGET, DEST = pos[0], pos[1].rstrip("/")
SOURCE = opt.get("source", "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")
ASSETS = pos[2:] or ["/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"]
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
REG = unreal.AssetRegistryHelpers.get_asset_registry()
SRC, TGT = unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET
LOCAL, WORLD = unreal.AnimPoseSpaces.LOCAL, unreal.AnimPoseSpaces.WORLD
ANIM_CLASSES = ("AnimSequence", "BlendSpace", "BlendSpace1D", "AimOffsetBlendSpace", "AimOffsetBlendSpace1D", "AnimMontage", "AnimBlueprint")


BROKEN = ("Usual cause: a template pack copied to the wrong folder - its assets reference each other at /Game/<Pack>/..., so "
          "the pack belongs in Content/<Pack> (ue-new-project.ps1 -ProjectDir <project> -AddPacks <Pack>; Characters for the "
          "mannequins). An imported character: import its FBX again as a skeletal mesh with its skeleton.")


def load(path, cls):
    obj = unreal.load_asset(path)
    if not isinstance(obj, cls):
        hint = ""
        if path == SOURCE:
            hint = " (the template character pack is missing - see the header, or pass source=<mesh>)"
        raise SystemExit("RETARGET: FAIL %s is not a %s%s" % (path, cls.__name__, hint))
    if cls is unreal.SkeletalMesh and obj.get_editor_property("skeleton") is None:
        raise SystemExit("RETARGET: FAIL %s has no skeleton (its references are broken). %s" % (path, BROKEN))
    return obj


def skeleton_ok(d):
    """False when an animation asset has lost its skeleton (broken references: nothing can be retargeted from it)"""
    obj = d.get_asset()
    prop = "target_skeleton" if kind(d) == "AnimBlueprint" else "skeleton"
    try:
        return obj is not None and obj.get_editor_property(prop) is not None
    except Exception:
        return True


def skeleton_of(mesh, clip=None):
    """bone names in hierarchy order, the parent of each, the reference pose. Parents come from a clip of this skeleton
    when there is one; otherwise from the reference pose (child = local * parent; where several bones sit on top of
    each other, the nearest one above in the hierarchy order)."""
    pose = mesh.get_editor_property("skeleton").get_reference_pose()
    names = [str(n) for n in pose.get_bone_names()]
    parent = {names[0]: None}
    if clip is not None:
        for b in names[1:]:
            path = [str(n) for n in unreal.AnimationLibrary.find_bone_path_to_root(clip, b)]   # bone, parent, ..., root
            parent[b] = path[1] if len(path) > 1 else None
        return names, parent, pose

    def plain(t):
        v, q = t.translation, t.rotation
        return (v.x, v.y, v.z), (q.x, q.y, q.z, q.w)
    world = [plain(pose.get_ref_bone_pose(n, WORLD)) for n in names]
    for i in range(1, len(names)):
        (ex, ey, ez), eq = plain(pose.get_ref_bone_pose(names[i], LOCAL).inverse() * pose.get_ref_bone_pose(names[i], WORLD))
        errs = [math.sqrt((x - ex) ** 2 + (y - ey) ** 2 + (z - ez) ** 2) + 100.0 * (1.0 - abs(sum(a * b for a, b in zip(q, eq))))
                for (x, y, z), q in world[:i]]
        least = min(errs)
        parent[names[i]] = names[max(j for j in range(i) if errs[j] <= least + 1e-3)]
    return names, parent, pose


def ancestors(bone, parent):
    out = []
    while parent.get(bone):
        bone = parent[bone]
        out.append(bone)
    return out


# --- name rules for skeletons the engine's templates do not know ------------------------------------------------------
SKIP = {"def", "mixamorig", "bip", "bip01", "bip001", "cc", "base", "jnt", "j", "b", "bn", "org", "deform", "sk", "char", "rig"}
NOT_A_BONE_OF_THE_CHAIN = ("twist", "roll", "ik", "pole", "target", "ctrl", "control", "helper", "corrective", "end", "nub",
                           "tip", "socket", "weapon", "prop", "attach")
PARTS = [  # (part, needs a side, the name without side, prefixes and digits)
    ("pelvis", False, r"pelvis|hips?"), ("spine", False, r"spine|chest|torso|abdomen|upperchest"),
    ("neck", False, r"neck"), ("head", False, r"head"),
    ("clavicle", True, r"clavicle|shoulder|collar|collarbone"), ("upperarm", True, r"upperarm|uparm|arm|humerus"),
    ("forearm", True, r"forearm|lowerarm|elbow"), ("hand", True, r"hand|wrist"),
    ("thigh", True, r"thigh|upleg|upperleg|femur|hip"), ("calf", True, r"calf|shin|leg|lowerleg|knee"),
    ("foot", True, r"foot|ankle"), ("toe", True, r"toes?|toebase|ball"),
]


def parse(name):
    """side (l / r / None) and the rest of the name: "mixamorig:LeftUpLeg" -> l, upleg; "DEF-upper_arm.L" -> l, upperarm"""
    words = re.split(r"[^A-Za-z0-9]+|(?<=[a-z])(?=[A-Z])|(?<=[A-Za-z])(?=[0-9])", name.split(":")[-1])
    words = [w.lower() for w in words if w]
    side = None
    for w in words:
        if w in ("l", "left"):
            side = "l"
        elif w in ("r", "right"):
            side = "r"
    rest = [w for w in words if w not in ("l", "left", "r", "right") and w not in SKIP]
    if any(w.startswith(NOT_A_BONE_OF_THE_CHAIN) for w in rest):
        return None, None
    return side, "".join(w for w in rest if not w.isdigit())


def guess_chains(names, parent):
    found = {}
    for n in names:                                         # hierarchy order: the first match is the highest bone
        side, core = parse(n)
        if core is None:
            continue
        for part, sided, rx in PARTS:
            if sided != (side is not None) or not re.fullmatch(rx, core):
                continue
            key = part + ("_" + side if side else "")
            found.setdefault(key, n)
            break
    chains, why = {}, []
    for s, S in (("l", "Left"), ("r", "Right")):
        for chain, a, b in (("Arm", "upperarm", "hand"), ("Leg", "thigh", "foot")):
            top, end = found.get(a + "_" + s), found.get(b + "_" + s)
            if top and end and top in ancestors(end, parent):
                chains[S + chain] = (top, end)
            else:
                why.append("%s%s: %s .. %s" % (S, chain, top, end))
        for chain, part in (("Clavicle", "clavicle"), ("Foot", "toe")):
            if found.get(part + "_" + s):
                chains[S + chain] = (found[part + "_" + s],) * 2
    head = found.get("head")
    up = list(reversed(ancestors(head, parent))) + [head] if head else []
    pelvis = found.get("pelvis")
    if not pelvis and "LeftLeg" in chains and "RightLeg" in chains:     # the lowest bone above both thighs
        both = [b for b in ancestors(chains["LeftLeg"][0], parent) if b in ancestors(chains["RightLeg"][0], parent)]
        pelvis = both[0] if both else None
    if head and pelvis in up:
        body = up[up.index(pelvis) + 1:-1]                    # pelvis .. head, both excluded
        neck = [b for b in body if parse(b)[1] and parse(b)[1].startswith("neck")]
        spine = body[:body.index(neck[0])] if neck else body
        if spine:
            chains["Spine"] = (spine[0], spine[-1])
        if neck:
            chains["Neck"] = (neck[0], body[-1])
        chains["Head"] = (head, head)
    else:
        why.append("pelvis %s / head %s" % (pelvis, head))
    return pelvis, chains, why


def clear_chains(c):
    for ch in list(c.get_retarget_chains()):
        c.remove_retarget_chain(ch.get_editor_property("chain_name"))


def make_rig(mesh, name, chains_file=None):
    path = DEST + "/" + name
    rig = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset(name, DEST, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    c.set_skeletal_mesh(mesh)
    clear_chains(c)
    how = "engine skeleton template"
    if chains_file is not None or not c.apply_auto_generated_retarget_definition() or len(c.get_retarget_chains()) < 5:
        names, parent, _ = skeleton_of(mesh)
        if chains_file is not None:
            spec = json.loads(open(chains_file, encoding="utf-8").read())
            pelvis = spec.pop("pelvis", None)
            chains, why, how = {k: tuple(v) for k, v in spec.items()}, [], "chains file " + chains_file
        else:
            pelvis, chains, why = guess_chains(names, parent)
            how = "bone names - no engine skeleton template matched"
        clear_chains(c)
        if pelvis:
            c.set_retarget_root(pelvis)
        for chain, (a, b) in chains.items():
            c.add_retarget_chain(chain, a, b, "")
        for w in why:
            print("RIG %s not found: %s" % (name, w))
        if not pelvis or not {"LeftLeg", "RightLeg", "LeftArm", "RightArm"} <= set(chains):
            print("RIG %s bones: %s" % (name, " ".join(names)))
            raise SystemExit("RETARGET: FAIL no humanoid chains on %s - pass chains=<file.json> (see the header)" % mesh.get_path_name())
    top = str(mesh.get_editor_property("skeleton").get_reference_pose().get_bone_names()[0])
    c.set_root_motion_bone(top)        # the bone the engine locks and extracts root motion from
    print("RIG %s (%s) pelvis %s, root motion on %s" % (name, how, c.get_retarget_root(), top))
    for ch in c.get_retarget_chains():
        print("RIG %s %-14s %s .. %s" % (name, ch.get_editor_property("chain_name"), ch.get_editor_property("start_bone").get_editor_property("bone_name"), ch.get_editor_property("end_bone").get_editor_property("bone_name")))
    EAL.save_loaded_asset(rig)
    return rig, c


def kind(d):
    return str(d.asset_class_path.asset_name)


def clips_of(package, out, seen):
    """the clips a blend space, montage or Animation Blueprint plays, through nested blend spaces"""
    for dep in REG.get_dependencies(package, unreal.AssetRegistryDependencyOptions()) or []:
        if str(dep) in seen:
            continue
        seen.add(str(dep))
        for d in REG.get_assets_by_package_name(dep):
            if kind(d) == "AnimSequence":
                out.append(d)
            elif kind(d) in ANIM_CLASSES:
                clips_of(str(dep), out, seen)


def asset_data(paths):
    """The assets to retarget. On a re-run, a blend space, montage or Animation Blueprint already made in <dest folder> is
    kept as it is (whatever uses it keeps working) and only its clips are retargeted again: it plays them by path."""
    out = []
    for p in paths:
        items = EAL.list_assets(p, recursive=True, include_folder=False) if EAL.does_directory_exist(p) else [p]
        for item in items:
            d = EAL.find_asset_data(item)
            if not (d.is_valid() and kind(d) in ANIM_CLASSES):
                if not EAL.does_directory_exist(p):
                    raise SystemExit("RETARGET: FAIL %s is not an animation asset" % p)
                continue
            if not skeleton_ok(d):
                raise SystemExit("RETARGET: FAIL %s has no skeleton (its references are broken). %s" % (d.package_name, BROKEN))
            made = DEST + "/" + opt.get("prefix", "") + str(d.asset_name)
            if kind(d) != "AnimSequence" and EAL.does_asset_exist(made):
                print("RETARGET: %s is there from an earlier run - kept, its clips are retargeted again" % made)
                clips_of(str(d.package_name), out, set())
            else:
                out.append(d)
    unique = {}
    for d in out:
        unique.setdefault(str(d.package_name), d)
    return list(unique.values())


def angle(q1, q2):
    return math.degrees(q1.angular_distance(q2))


def size(pose, names, ref_pose=False):
    """diagonal of the box around all bones, in centimetres (lying down keeps it; shrinking to a point does not)"""
    get = pose.get_ref_bone_pose if ref_pose else pose.get_bone_pose
    p = [get(b, WORLD).translation for b in names]
    return math.sqrt(sum((max(getattr(v, a) for v in p) - min(getattr(v, a) for v in p)) ** 2 for a in "xyz"))


def restore_scale(seq, names, parent, ref, placed):
    """The retargeter writes the root and the pelvis with scale 1. A target whose reference pose carries a scale (an
    armature exported at x100, common for FBX from Blender) then shrinks to a point. Rebuild every frame the way the
    retargeter means it: each bone's rotation from the clip, its offset and scale from the reference pose, and the
    bones the retargeter places in centimetres (`placed`: root motion, pelvis) where the clip puts them."""
    rest = {b: ref.get_ref_bone_pose(b, LOCAL) for b in names}
    if all(max(abs(t.scale3d.x - 1.0), abs(t.scale3d.y - 1.0), abs(t.scale3d.z - 1.0)) < 1e-3 for t in rest.values()):
        return False
    opts = unreal.AnimPoseEvaluationOptions()
    keys = {b: ([], [], []) for b in names}
    for k in range(unreal.AnimationLibrary.get_num_keys(seq)):
        pose = unreal.AnimPoseExtensions.get_anim_pose_at_frame(seq, k, opts)
        world = {}
        for b in names:
            if parent[b] is None:
                w = pose.get_bone_pose(b, WORLD)
                local = unreal.Transform(w.translation, w.rotation.rotator(), rest[b].scale3d)
            else:
                at = rest[b].translation
                if b in placed:
                    at = world[parent[b]].inverse_transform_location(pose.get_bone_pose(b, WORLD).translation)
                local = unreal.Transform(at, pose.get_bone_pose(b, LOCAL).rotation.rotator(), rest[b].scale3d)
            world[b] = local if parent[b] is None else local * world[parent[b]]
            keys[b][0].append(local.translation)
            keys[b][1].append(local.rotation)
            keys[b][2].append(local.scale3d)
    ctrl = seq.get_editor_property("controller")
    ctrl.open_bracket("Restore reference scale", False)
    for b in names:
        if not ctrl.set_bone_track_keys(b, keys[b][0], keys[b][1], keys[b][2], False):
            ctrl.add_bone_curve(b, False)
            ctrl.set_bone_track_keys(b, keys[b][0], keys[b][1], keys[b][2], False)
    ctrl.close_bracket(False)
    return True


def check(seq, bones, ref, names):
    """how far each limb bone turns over the clip, how far the clip's poses get from the reference pose, and whether
    the body keeps its size"""
    n = 9
    length = seq.get_play_length()
    opts = unreal.AnimPoseEvaluationOptions()
    poses = [unreal.AnimPoseExtensions.get_anim_pose_at_time(seq, length * k / (n - 1), opts) for k in range(n)]
    moves, off = [], 0.0
    for b in bones:
        rots = [p.get_bone_pose(b, LOCAL).rotation for p in poses]
        moves.append((max(angle(r1, r2) for r1 in rots for r2 in rots), b))
        off = max(off, max(angle(r, ref.get_ref_bone_pose(b, LOCAL).rotation) for r in rots))
    top, bone = max(moves)
    ratio = max(size(p, names) for p in poses) / max(1.0, size(ref, names, True))
    verdict = ("SHRUNK" if ratio < 0.4 else "STRETCHED" if ratio > 1.6 else "REFPOSE" if off < 2.0
               else "STILL" if top < 3.0 else "moves")
    print("CHECK %-40s %s - limbs turn up to %.0f deg (%s), poses up to %.0f deg from the reference pose, height %.0f%% of it"
          % (seq.get_name(), verdict, top, bone, off, 100.0 * ratio))


source_mesh, target_mesh = load(SOURCE, unreal.SkeletalMesh), load(TARGET, unreal.SkeletalMesh)
src_rig, _ = make_rig(source_mesh, "IK_" + source_mesh.get_name())
tgt_rig, tgt_c = make_rig(target_mesh, "IK_" + target_mesh.get_name(), opt.get("chains"))

name = "RTG_%s_to_%s" % (source_mesh.get_name(), target_mesh.get_name())
path = DEST + "/" + name
rtg = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset(name, DEST, unreal.IKRetargeter, unreal.IKRetargetFactory())
rc = unreal.IKRetargeterController.get_controller(rtg)
rc.set_ik_rig(SRC, src_rig)
rc.set_ik_rig(TGT, tgt_rig)
rc.remove_all_ops()
rc.add_default_ops()          # pelvis motion, FK chains, IK, root motion, curves - before the retarget pose is generated
rc.assign_ik_rig_to_all_ops(SRC, src_rig)
rc.assign_ik_rig_to_all_ops(TGT, tgt_rig)
rc.auto_map_chains(unreal.AutoMapChainType.EXACT, True)   # same chain names on both rigs; fuzzy maps toes to fingers
pose_name = rc.get_current_retarget_pose_name(TGT)
rc.reset_retarget_pose(pose_name, [], TGT)
rc.auto_align_all_bones(TGT, unreal.RetargetAutoAlignMethod.CHAIN_TO_CHAIN)   # T-pose vs A-pose: aligned per chain
feet = [ch.get_editor_property("end_bone").get_editor_property("bone_name") for ch in tgt_c.get_retarget_chains()
        if str(ch.get_editor_property("chain_name")) in ("LeftLeg", "RightLeg")]
if feet:
    rc.reset_retarget_pose(pose_name, feet, TGT)            # feet stay flat, as the editor's auto retarget does
for i in range(rc.get_num_retarget_ops()):
    op = str(rc.get_op_name(i))
    if "ik" in op.lower().split():                            # the IK pass needs hand-tuned goals: off, as in the editor
        rc.set_retarget_op_enabled(i, False)
    print("RETARGET op %d %s %s" % (i, op, "on" if rc.get_retarget_op_enabled(i) else "off"))
for ch in tgt_c.get_retarget_chains():
    t = ch.get_editor_property("chain_name")
    print("MAP %-14s <- %s" % (t, rc.get_source_chain(t)))
EAL.save_loaded_asset(rtg)

inputs = unreal.IKRetargetBatchOperationInputs()
inputs.set_editor_property("assets_to_retarget", asset_data(ASSETS))
inputs.set_editor_property("source_mesh", source_mesh)
inputs.set_editor_property("target_mesh", target_mesh)
inputs.set_editor_property("ik_retarget_asset", rtg)
inputs.set_editor_property("target_path", DEST)
inputs.set_editor_property("prefix", opt.get("prefix", ""))
inputs.set_editor_property("include_referenced_assets", True)
inputs.set_editor_property("overwrite_existing_files", True)
new = unreal.IKRetargetBatchOperation.run_batch_retarget(inputs)
EAL.save_directory(DEST, only_if_is_dirty=True, recursive=True)    # duplicated Animation Blueprints are not in the returned list
clips = [d.get_asset() for d in new if str(d.asset_class_path.asset_name) == "AnimSequence"]
names, parent, ref = skeleton_of(target_mesh, clips[0] if clips else None)
pelvis = str(tgt_c.get_retarget_root())
motion_bone = str(tgt_c.get_root_motion_bone())
placed = {pelvis, motion_bone if motion_bone in names else names[0]}   # the bones the retargeter places in centimetres
body = [b for b in names if b == pelvis or pelvis in ancestors(b, parent)]  # without root motion
limbs = []
for ch in tgt_c.get_retarget_chains():
    if str(ch.get_editor_property("chain_name")) in ("LeftLeg", "RightLeg", "LeftArm", "RightArm"):
        top = str(ch.get_editor_property("start_bone").get_editor_property("bone_name"))
        end = str(ch.get_editor_property("end_bone").get_editor_property("bone_name"))
        down = list(reversed(ancestors(end, parent))) + [end]
        limbs += down[down.index(top):down.index(top) + 2] if top in down else [top]   # upper and lower bone of the limb
scaled = 0
for d in new:
    obj = d.get_asset()
    print("RETARGET: ok %-20s %s" % (kind(d), d.package_name))
    if isinstance(obj, unreal.AnimSequence):
        if restore_scale(obj, names, parent, ref, placed):
            scaled += 1
            EAL.save_loaded_asset(obj, False)
        check(obj, limbs, ref, body)
if scaled:
    print("SCALE: the target's reference pose is scaled (%s x%.4g): wrote that scale back into %d clips. Exporting the "
          "FBX with the armature's scale applied avoids it." % (names[0], ref.get_ref_bone_pose(names[0], LOCAL).scale3d.x, scaled))
n_clips = sum(kind(d) == "AnimSequence" for d in new)
if not n_clips:
    raise SystemExit("RETARGET: FAIL nothing was retargeted from %s: an Animation Blueprint or blend space whose clips or nodes "
                     "cannot be resolved brings no clips along. %s" % (" ".join(ASSETS), BROKEN))
for d in (EAL.find_asset_data(p) for p in EAL.list_assets(DEST, recursive=True, include_folder=False)):
    if kind(d) == "AnimBlueprint":
        print("RETARGET use: skeletal mesh %s, anim class %s.%s_C" % (TARGET, d.package_name, d.asset_name))
        print("RETARGET note: the character plays it as its Animation Blueprint class (SetAnimInstanceClass, or the Anim "
              "Class of its mesh). A C++ AnimInstance without an Animation Blueprint has no anim graph: the mesh shows its "
              "reference pose and montages have no slot to play in")
print("RETARGET: done - %d clips retargeted into %s" % (n_clips, DEST))
