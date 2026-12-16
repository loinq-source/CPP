"""Helpers that build one realistic human with MPFB (MakeHuman plugin for Blender) inside Blender's Python. Run by build_avatars.py through
`Blender --background --python`. Needs the MPFB extension and the CC0 MakeHuman asset packs (see tools/avatars/README.md)."""
import os
import bpy
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.locationservice import LocationService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from bl_ext.user_default.mpfb.services.objectservice import ObjectService
from bl_ext.user_default.mpfb.services.faceservice import FaceService
from bl_ext.user_default.mpfb.services.exportservice import ExportService


def data(*p):
    return os.path.join(LocationService.get_user_data(), *p)


def asset(kind, name):
    """path of <kind>/<name>/<name>.mhclo (or .mhmat for skins)"""
    ext = "mhmat" if kind == "skins" else "mhclo"
    return data(kind, name, f"{name}.{ext}")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_human(spec):
    """spec: dict(gender 0..1, age 0..1, muscle, weight, height, proportions, cupsize, race{}, skin, eyes, eyebrows, eyelashes, hair, clothes[list], rig)"""
    macro = TargetService.get_default_macro_info_dict()
    for k in ("gender", "age", "muscle", "weight", "proportions", "height", "cupsize", "firmness"):
        if k in spec:
            macro[k] = float(spec[k])
    if "race" in spec:
        macro["race"] = {**macro["race"], **spec["race"]}
    base = HumanService.create_human(mask_helpers=False, detailed_helpers=True, extra_vertex_groups=True, feet_on_ground=True, scale=0.1, macro_detail_dict=macro)
    if spec.get("skin"):
        HumanService.set_character_skin(asset("skins", spec["skin"]), base, skin_type="GAMEENGINE", material_instances=False)
    parts = []
    if spec.get("rig"):
        HumanService.add_builtin_rig(base, spec["rig"], import_weights=True)
    for kind, name, atype in (("eyes", spec.get("eyes", "high-poly"), "Eyes"), ("eyebrows", spec.get("eyebrows"), "Eyebrows"), ("eyelashes", spec.get("eyelashes"), "Eyelashes"),
                              ("teeth", spec.get("teeth", "teeth_base"), "Teeth"), ("tongue", spec.get("tongue", "tongue01"), "Tongue"), ("hair", spec.get("hair"), "Hair")):
        if not name:
            continue
        f = asset(kind, name)
        if os.path.isfile(f):
            parts.append(HumanService.add_mhclo_asset(f, base, asset_type=atype, subdiv_levels=0, material_type="GAMEENGINE" if atype != "Eyes" else "MAKESKIN"))
    # ARKit face units (blink, jaw open, smile...) and visemes as shape keys on the face, copied to the lashes, brows and teeth
    FaceService.load_targets(base, load_microsoft_visemes=False, load_meta_visemes=True, load_arkit_faceunits=True)
    FaceService.interpolate_targets(base)
    for c in spec.get("clothes", []):
        f = asset("clothes", c)
        if os.path.isfile(f):
            parts.append(HumanService.add_mhclo_asset(f, base, asset_type="Clothes", subdiv_levels=0, material_type="GAMEENGINE"))
        else:
            print("MISSING clothes", c)
    return base, parts


# ---- preparing a character for the web --------------------------------------------------------------------------------------------------
import bmesh
from bl_ext.user_default.mpfb.services.faceservice import ARKIT_FACEUNITS

FACE_KEYS = set(str(k) for k in ARKIT_FACEUNITS)
# the face morph targets the page uses (blink, mouth, brows): keeping only these makes the files about a third smaller
KEEP_KEYS = {"eyeBlinkLeft", "eyeBlinkRight", "jawOpen", "mouthClose", "mouthFunnel", "mouthPucker", "mouthSmileLeft", "mouthSmileRight", "mouthFrownLeft", "mouthFrownRight",
             "browInnerUp", "browDownLeft", "browDownRight", "browOuterUpLeft", "browOuterUpRight", "eyeWideLeft", "eyeWideRight", "eyeSquintLeft", "eyeSquintRight",
             "mouthLowerDownLeft", "mouthLowerDownRight", "mouthUpperUpLeft", "mouthUpperUpRight", "cheekPuff", "jawLeft", "jawRight"}


def _co(keyblock):
    import numpy as np
    n = len(keyblock.data)
    a = np.empty(n * 3, dtype=np.float32)
    keyblock.data.foreach_get("co", a)
    return a


def _set_co(keyblock, a):
    keyblock.data.foreach_set("co", a)


def strip_helpers(base):
    """delete the helper geometry (joint cubes, tongue/teeth helpers...) that MakeHuman keeps in the basemesh: everything outside the body vertex group"""
    bpy.context.view_layer.objects.active = base
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(base.data)
    gi = base.vertex_groups["body"].index
    dl = base.data.layers.deform if hasattr(base.data, "layers") else None
    deform = bm.verts.layers.deform.verify()
    kill = [v for v in bm.verts if not (gi in v[deform] and v[deform][gi] > .5)]
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bmesh.update_edit_mesh(base.data)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake_shape_keys(base):
    """the body shape (macro targets) goes into the Basis; the ARKit face units stay as morph targets relative to it"""
    import numpy as np
    sk = base.data.shape_keys
    if not sk:
        return
    blocks = sk.key_blocks
    basis = blocks[0]
    old = _co(basis)
    mix = base.shape_key_add(name="__mix", from_mix=True)
    mixco = _co(mix)
    keep = []
    for kb in blocks:
        if kb.name in KEEP_KEYS:
            keep.append((kb.name, _co(kb) - old))
    for name, delta in keep:
        _set_co(blocks[name], mixco + delta)
    _set_co(basis, mixco)
    for kb in list(blocks):
        if kb.name != basis.name and kb.name not in KEEP_KEYS:
            base.shape_key_remove(kb)
    base.data.vertices.foreach_set("co", mixco)
    base.data.update()


def trim_part_keys(obj):
    sk = obj.data.shape_keys
    if not sk:
        return
    for kb in list(sk.key_blocks)[1:]:
        if kb.name not in KEEP_KEYS:
            obj.shape_key_remove(kb)


def shrink_images(skin_px=1024, other_px=512):
    for im in bpy.data.images:
        if im.size[0] == 0 or im.type == "RENDER_RESULT":
            continue
        lim = skin_px if "diffuse" in im.name.lower() and im.size[0] >= 2048 else other_px
        if "skin" in im.name.lower() or "young" in im.name.lower() or "old" in im.name.lower() or "middleage" in im.name.lower():
            lim = skin_px
        w, h = im.size
        if max(w, h) > lim:
            k = lim / max(w, h)
            im.scale(max(1, int(w * k)), max(1, int(h * k)))


ALPHA_WORDS = ("hair", "bob", "short", "long0", "ponytail", "afro", "braid", "eyebrow", "eyelash", "teeth", "tongue")


def jpeg_opaque_images(tmpdir):
    """photographic textures (skin, cloth, eyes) are written as JPEG files and reloaded, so the GLB embeds JPEG; textures with transparency stay PNG"""
    import os
    scn = bpy.context.scene
    scn.render.image_settings.file_format = "JPEG"
    scn.render.image_settings.quality = 82
    scn.render.image_settings.color_mode = "RGB"
    for im in bpy.data.images:
        if im.size[0] == 0 or im.type == "RENDER_RESULT":
            continue
        if any(k in im.name.lower() for k in ALPHA_WORDS):
            continue
        path = os.path.join(tmpdir, im.name.replace("/", "_").replace(" ", "_") + ".jpg")
        try:
            im.save_render(path, scene=scn)
            im.filepath = path
            im.source = "FILE"
            im.reload()
        except RuntimeError as e:
            print("jpeg skipped", im.name, e)


def apply_masks(base):
    """clothes hide the skin under them with MASK modifiers on the basemesh; apply them (keeping the face morph targets) so the skin cannot show through thin cloth in the GLB"""
    names = [m.name for m in base.modifiers if m.type == "MASK"]
    if names:
        ExportService._apply_modifiers_keep_shapekeys(base, names)
