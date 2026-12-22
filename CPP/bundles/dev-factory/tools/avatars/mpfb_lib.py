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
import sys as _s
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


from wardrobe import KEYS as _WK
KEEP_KEYS |= set(_WK)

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


# ---- the wardrobe: morph keys on the body and on every piece, textures ready to be tinted, one GLB per piece -----------------------------------
import re
import numpy as np
from bl_ext.user_default.mpfb.entities.clothes.mhclo import Mhclo
from bl_ext.user_default.mpfb.services.clothesservice import ClothesService


def co_of(keyblock_or_mesh, n=None):
    """vertex coordinates (N, 3) of a shape key block"""
    n = len(keyblock_or_mesh.data)
    a = np.empty(n * 3, dtype=np.float32)
    keyblock_or_mesh.data.foreach_get("co", a)
    return a.reshape(-1, 3)


def mix_coords(obj):
    """the current (macro-targets mixed) shape of an object, all vertices"""
    k = obj.shape_key_add(name="__tmpmix", from_mix=True)
    c = co_of(k)
    obj.shape_key_remove(k)
    return c


def target_delta(base, targets):
    """sum of weight * (MakeHuman target) as a (N, 3) offset on the basemesh, without leaving shape keys behind"""
    basis = co_of(base.data.shape_keys.key_blocks[0])
    total = np.zeros_like(basis)
    for name, w in targets:
        path = TargetService.target_full_path(name)
        if not path:
            raise RuntimeError("target not found: " + name)
        kb = TargetService.load_target(base, path, weight=0.0, name="__t")
        total += w * (co_of(kb) - basis)
        base.shape_key_remove(kb)
    return total


class Binding:
    """How a MakeHuman asset (clothes, hair, eyes...) hangs on the basemesh (.mhclo): three base vertices with weights plus an offset per asset vertex."""

    def __init__(self, mhclo_path):
        m = Mhclo()
        m.load(mhclo_path)
        n = max(m.verts) + 1
        self.idx = np.zeros((n, 3), dtype=np.int64)
        self.w = np.zeros((n, 3), dtype=np.float64)
        self.off = np.zeros((n, 3), dtype=np.float64)
        for i, v in m.verts.items():
            self.idx[i] = v["verts"]
            self.w[i] = v["weights"]
            self.off[i] = v["offsets"]
        self.sc = (m.x_scale, m.y_scale, m.z_scale)
        self.delete = parse_delete_verts(mhclo_path)

    def fit(self, co):
        """asset vertex positions for the basemesh coordinates `co` (same formula as MPFB's fit_clothes_to_human)"""
        xs = ys = zs = 1.0
        if self.sc[0]:
            (a, b, d), (c, e, f), (g, h, i) = self.sc
            xs = abs(co[a, 0] - co[b, 0]) / d
            ys = abs(co[c, 2] - co[e, 2]) / f
            zs = abs(co[g, 1] - co[h, 1]) / i
        off = self.off * np.array([xs, zs, ys])
        return (co[self.idx] * self.w[:, :, None]).sum(axis=1) + off


def parse_delete_verts(path):
    """the base-mesh vertices a garment hides (the `delete_verts` block of a .mhclo: numbers and `a - b` ranges)"""
    out, on = [], False
    for line in open(path, encoding="utf8", errors="ignore"):
        s = line.strip()
        if s.startswith("delete_verts"):
            on = True
            continue
        if not on or not s or s.startswith("#"):
            continue
        if re.match(r"^[a-z_]+\b", s) and not re.match(r"^\d", s):
            break
        w = s.replace("-", " - ").split()
        i = 0
        while i < len(w):
            if i + 2 < len(w) and w[i + 1] == "-":
                out.extend(range(int(w[i]), int(w[i + 2]) + 1))
                i += 3
            else:
                out.append(int(w[i]))
                i += 1
    return out


def add_key(obj, name, delta):
    """a morph target `name` on `obj` that adds `delta` (N, 3) to its current vertices (creates the Basis when the object has no keys yet)"""
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)
    basis = co_of(obj.data.shape_keys.key_blocks[0])
    kb = obj.shape_key_add(name=name, from_mix=False)
    kb.data.foreach_set("co", (basis + delta).astype(np.float32).ravel())
    kb.value = 0.0


def luminance_textures(obj, floor=.34):
    """make the colour textures of `obj` tintable: grey (keeps folds, weave and seams), scaled so a light fabric reaches 1.0. The page multiplies them by the colour
    the user picks. Returns True when a texture has real transparency (lace, hair cards)."""
    alpha = False
    seen = set()
    for ms in obj.material_slots:
        mt = ms.material
        if not mt or not mt.use_nodes:
            continue
        for nd in mt.node_tree.nodes:
            if nd.type != "TEX_IMAGE" or not nd.image or nd.image.name in seen:
                continue
            im = nd.image
            if im.colorspace_settings.name != "sRGB" or im.size[0] == 0:
                continue
            seen.add(im.name)
            if max(im.size) > 512:
                k = 512 / max(im.size)
                im.scale(max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k)))
            a = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
            im.pixels.foreach_get(a)
            a = a.reshape(-1, 4)
            if (a[:, 3] < .98).mean() > .01:
                alpha = True
            lum = a[:, 0] * .2126 + a[:, 1] * .7152 + a[:, 2] * .0722
            vis = a[:, 3] > .5
            ref = np.percentile(lum[vis], 92) if vis.any() else 1.0
            t = np.clip(lum / max(ref, 1e-3), 0, 1)
            g = floor + (1 - floor) * t
            a[:, 0] = a[:, 1] = a[:, 2] = g
            im.pixels.foreach_set(a.ravel())
            im.pack()
    for ms in obj.material_slots:
        mt = ms.material
        if mt and mt.use_nodes:
            for nd in mt.node_tree.nodes:
                if nd.type == "BSDF_PRINCIPLED":
                    if not nd.inputs["Base Color"].is_linked:
                        nd.inputs["Base Color"].default_value = (.75, .75, .75, 1)
                    nd.inputs["Roughness"].default_value = .85
    return alpha


def export_glb(path, objs, morph=True, animations=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_image_format="WEBP", export_apply=False, export_animations=animations,
                              export_morph=morph, export_morph_normal=False, export_morph_tangent=False, export_try_sparse_sk=True, export_skins=True, export_all_influences=False,
                              export_yup=True, export_cameras=False, export_lights=False)
