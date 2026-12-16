"""Build the realistic characters of the team and export them as GLB (skeleton, skin weights, face morph targets and the animation clips).

  Blender --background --python tools/avatars/build_avatars.py -- [--out DIR] [id ...]

Needs Blender 4.2+ with the MPFB extension and the CC0 MakeHuman asset packs installed (tools/avatars/README.md). No web access is used while building.
"""
import os, sys, json, bpy
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mpfb_lib as L
import clips
from anim_lib import Rigger
from cast import CAST
import glb_fix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out = os.path.normpath(os.path.join(HERE, "..", "..", "web", "static", "models"))
ids = []
i = 0
while i < len(argv):
    if argv[i] == "--out":
        out = argv[i + 1]; i += 2
    else:
        ids.append(argv[i]); i += 1
ids = ids or list(CAST)
os.makedirs(out, exist_ok=True)

for cid in ids:
    spec = dict(CAST[cid], rig="default")
    L.clear_scene()
    base, parts = L.make_human(spec)
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    L.strip_helpers(base)
    L.bake_shape_keys(base)
    L.apply_masks(base)
    for p in parts:
        L.trim_part_keys(p)
    L.shrink_images()
    top = max((o.matrix_world @ __import__("mathutils").Vector(c)).z for o in bpy.data.objects if o.type == "MESH" for c in o.bound_box)
    R = Rigger(arm, height=top)
    scn = bpy.context.scene
    scn.render.fps = clips.FPS
    scn.render.fps_base = 1.0
    scn.frame_start = 0
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in meshes:
        o.hide_viewport = True            # no skinning is evaluated while the poses are computed: much faster
    clips.build_actions(R)
    for o in meshes:
        o.hide_viewport = False
    bpy.ops.object.mode_set(mode="OBJECT")
    # one NLA track per clip: that is what the glTF exporter turns into one animation each
    ad = arm.animation_data
    for act in list(bpy.data.actions):
        tr = ad.nla_tracks.new()
        tr.name = act.name
        tr.strips.new(act.name, 0, act)
    # rename for the page
    arm.name = cid
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.data.objects:
        if o.type in ("MESH", "ARMATURE"):
            o.select_set(True)
    path = os.path.join(out, f"{cid}.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_image_format="WEBP", export_apply=False,
                              export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=True,
                              export_morph=True, export_morph_normal=False, export_morph_tangent=False, export_skins=True, export_all_influences=False,
                              export_yup=True, export_cameras=False, export_lights=False)
    glb_fix.fix(path)
    print("BUILT", cid, os.path.getsize(path))
