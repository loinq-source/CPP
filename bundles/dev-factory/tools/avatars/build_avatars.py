"""Build the two base people (Man, Woman) and the wardrobe as GLB files for the team page.

  Blender --background --python tools/avatars/build_avatars.py -- [--out DIR] [--only base|pieces] [--gender male|female] [--items id,id]

* base-<gender>.glb: the body, eyes, brows, lashes, teeth, tongue and underwear, the skeleton, the face morph targets, the body morph keys (one per Agent studio slider) and
  the animation clips.
* w-<id>-<m|f>.glb: one piece of the wardrobe fitted to that body, skinned to the same skeleton, with the same morph keys, so it follows every body change.
* tools/avatars/_build/<gender>.json: what was built (files, the base-mesh vertices each piece hides, the skin reference colour); `pack_manifest.py` merges both genders
  into web/static/models/wardrobe.json.
Needs Blender 4.2+ with the MPFB extension and the CC0 MakeHuman asset packs installed (tools/avatars/README.md). No web access is used while building.
"""
import os, sys, json, bpy
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mpfb_lib as L
import clips
from anim_lib import Rigger
import glb_fix
import wardrobe as W
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.clothesservice import ClothesService

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out = os.path.normpath(os.path.join(HERE, "..", "..", "web", "static", "models"))
only, genders, wanted = None, ["male", "female"], None
i = 0
while i < len(argv):
    if argv[i] == "--out":
        out = argv[i + 1]
    elif argv[i] == "--only":
        only = argv[i + 1]
    elif argv[i] == "--gender":
        genders = [argv[i + 1]]
    elif argv[i] == "--items":
        wanted = set(argv[i + 1].split(","))
    i += 2
os.makedirs(out, exist_ok=True)
STATE = os.path.join(HERE, "_build")
os.makedirs(STATE, exist_ok=True)

SPEC = {
    "male": dict(gender=1.0, age=.5, muscle=.5, weight=.5, height=.5, skin="young_caucasian_male", eyebrows="eyebrow001", eyelashes="eyelashes01", rig="default"),
    "female": dict(gender=0.0, age=.5, muscle=.5, weight=.5, height=.5, cupsize=.5, skin="young_caucasian_female", eyebrows="eyebrow004", eyelashes="eyelashes02", rig="default"),
}


def src_of(item, gender):
    s = item["src"]
    if isinstance(s, dict):
        return s[gender]
    return s


def scope_keys(scope):
    return [(k, d) for k, d in DELTAS.items() if W.KEYS[k][0] == scope]


def build(gender):
    global DELTAS
    L.clear_scene()
    base, parts = L.make_human(SPEC[gender])
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    state = {"files": {}, "hide": {}}
    # morph keys: the same names on the body, the head parts and every piece
    DELTAS = {k: L.target_delta(base, tg) for k, (scope, tg) in W.KEYS.items()}
    REST = L.mix_coords(base)
    # the vertices of the exported body (helpers stripped later): old index -> new index
    gi = base.vertex_groups["body"].index
    keep = np.array([any(g.group == gi and g.weight > .5 for g in v.groups) for v in base.data.vertices])
    remap = -np.ones(len(keep), dtype=np.int64)
    remap[keep] = np.arange(int(keep.sum()))
    for k, d in DELTAS.items():
        L.add_key(base, k, d)
    for p in parts:
        path = ClothesService.find_clothes_absolute_path(p)
        if not path:
            continue
        b = L.Binding(path)
        for k, d in scope_keys(W.H):
            L.add_key(p, k, b.fit(REST + d) - b.fit(REST))
    sref = skin_reference(base)
    state["skin_ref"] = sref

    # ---- the pieces fitted by MakeHuman (before the helper geometry is removed: the fit needs the whole base mesh)
    if only in (None, "pieces"):
        for item in W.ITEMS:
            s = item["src"]
            if isinstance(s, tuple) or (wanted and item["id"] not in wanted):
                continue
            name = src_of(item, gender)
            kind = "hair" if item["slot"] == "hair" else "clothes"
            f = L.asset(kind, name)
            if not os.path.isfile(f):
                print("MISSING", name)
                continue
            o = HumanService.add_mhclo_asset(f, base, asset_type="Hair" if kind == "hair" else "Clothes", subdiv_levels=0, material_type="GAMEENGINE")
            b = L.Binding(f)
            scope = item.get("keys", W.B)
            if item["slot"] == "top":      # tucked in: near the skin at the hem, so trousers and skirts lie outside it and nothing pokes through them
                import mathutils
                bt = mathutils.kdtree.KDTree(len(base.data.vertices))
                for i, vt in enumerate(base.data.vertices):
                    bt.insert(base.matrix_world @ vt.co, i)
                bt.balance()
                hz = arm.data.bones["upperleg01.L"].head_local.z
                inv = o.matrix_world.inverted()
                for vt in o.data.vertices:
                    wc = o.matrix_world @ vt.co
                    if wc.z < hz + .12:
                        near, _, dist = bt.find(wc)
                        goal = max(.003, .004 + max(0.0, wc.z - (hz + .02)) * .09)
                        if dist > goal:
                            vt.co = inv @ (near + (wc - near) * (goal / dist))
            for k, d in scope_keys(scope):
                L.add_key(o, k, b.fit(REST + d) - b.fit(REST))
            alpha = L.luminance_textures(o)
            if item["slot"] not in ("hair", "hat", "beard", "glasses"):
                alpha = False      # clothes are opaque (lace holes would show the shirt or the skin through a skirt)
            L.shrink_images()
            o.name = o.data.name = item["id"]
            for ms in o.material_slots:
                ms.material.name = item["id"]
            fn = f"w-{item['id']}-{gender[0]}.glb"
            L.export_glb(os.path.join(out, fn), [o, arm])
            glb_fix.fix(os.path.join(out, fn), piece=dict(alpha=alpha))
            state["files"][item["id"]] = fn
            # the skin a piece hides: its .mhclo delete list, but only where the cloth really is (a vest that lists the neck must not make a head float)
            import mathutils
            tree = mathutils.kdtree.KDTree(len(o.data.vertices))
            for i, vt in enumerate(o.data.vertices):
                tree.insert(o.matrix_world @ vt.co, i)
            tree.balance()
            near = lambda v: tree.find(base.matrix_world @ base.data.vertices[v].co)[2] < .03
            hide = sorted({int(remap[v]) for v in b.delete if v < len(remap) and remap[v] >= 0 and near(v)})
            if not hide and item["slot"] in ("top", "outer", "bottom", "dress", "socks", "shoe"):      # no list in the .mhclo: hide the skin the cloth lies on
                lim = .03 if item["slot"] in ("top", "outer", "dress", "shoe") else .012
                near2 = lambda v: tree.find(base.matrix_world @ base.data.vertices[v].co)[2] < lim
                hide = sorted({int(remap[v]) for v in range(len(remap)) if remap[v] >= 0 and near2(v)})
            if hide:
                state["hide"][item["id"]] = hide
            print("PIECE", gender, item["id"], os.path.getsize(os.path.join(out, fn)), len(o.data.vertices), "hide", len(hide))
            bpy.data.objects.remove(o, do_unlink=True)

    if only in (None, "base", "shells"):
        finish_base(gender, base, parts, arm, state)
    sf = os.path.join(STATE, f"{gender}{'' if only is None else '-' + only}.json")
    if wanted and os.path.isfile(sf):      # a partial run (--items) updates the pieces it built and keeps the rest
        old = json.load(open(sf))
        for k in ("files", "hide"):
            old[k].update(state[k])
            state[k] = old[k]
        for k, v in old.items():
            state.setdefault(k, v)
    json.dump(state, open(sf, "w"))


def skin_reference(base):
    """the mean colour of the skin texture (linear), so the page can tint it to any skin tone by a ratio"""
    for ms in base.material_slots:
        for nd in ms.material.node_tree.nodes:
            if nd.type == "TEX_IMAGE" and nd.image and nd.image.colorspace_settings.name == "sRGB" and "diffuse" in (nd.image.name + nd.name).lower():
                im = nd.image
                a = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
                im.pixels.foreach_get(a)
                a = a.reshape(-1, 4)
                a = a[a[:, 3] > .5][::7]
                return [round(float(x), 4) for x in a[:, :3].mean(axis=0)]
    return [.6, .4, .3]


def finish_base(gender, base, parts, arm, state):
    L.strip_helpers(base)
    L.bake_shape_keys(base)
    L.apply_masks(base)
    at = base.data.attributes.new("_vid", "FLOAT", "POINT")      # the glTF exporter reorders vertices: this keeps each body vertex's number so the page can hide what clothes cover
    at.data.foreach_set("value", np.arange(len(base.data.vertices), dtype=np.float32))
    for p in parts:
        L.trim_part_keys(p)
    L.shrink_images()
    try:
        import shells
        shells.make_base_shells(base, arm, gender, out, state, only, wanted)
    except ImportError:
        pass
    if only == "shells":
        return
    # names the page looks for
    base.name = base.data.name = "body"
    for p in parts:
        n = p.name.lower()
        for key, nm in (("eyebrow", "brows"), ("eyelash", "lashes"), ("high-poly", "eyes"), ("teeth", "teeth"), ("tongue", "tongue")):
            if key in n:
                p.name = p.data.name = nm
    for o in bpy.data.objects:
        if o.type == "MESH":
            for ms in o.material_slots:
                if ms.material:
                    ms.material.name = {"body": "skin"}.get(o.name, o.name)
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
    ad = arm.animation_data
    for act in list(bpy.data.actions):
        tr = ad.nla_tracks.new()
        tr.name = act.name
        tr.strips.new(act.name, 0, act)
    arm.name = "base-" + gender
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.data.objects:
        if o.type in ("MESH", "ARMATURE"):
            o.select_set(True)
    path = os.path.join(out, f"base-{gender}.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_image_format="WEBP", export_apply=False,
                              export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=True,
                              export_morph=True, export_morph_normal=False, export_morph_tangent=False, export_try_sparse_sk=True, export_skins=True, export_all_influences=False,
                              export_attributes=True, export_yup=True, export_cameras=False, export_lights=False)
    glb_fix.fix(path)
    state["base"] = f"base-{gender}.glb"
    state["height"] = round(top, 4)
    print("BASE", gender, os.path.getsize(path))


for g in genders:
    build(g)
