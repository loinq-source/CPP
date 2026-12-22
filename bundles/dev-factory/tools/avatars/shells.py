"""Pieces made from the body itself (so they have the body's skin weights and morph keys and follow every body change): underwear, vest, jacket, leggings, socks,
tights, scarf, tie, belt, buzz cut, stubble, beard, beanie, cap, glasses. Each piece is a copy of the faces of the (stripped, baked) base mesh that a rule selects, pushed
outward along the normals by a few millimetres. Run inside Blender by build_avatars.py (finish_base), after the helper geometry is gone."""
import os, math
import bpy, bmesh
import numpy as np
from mathutils import Vector

import mpfb_lib as L
import glb_fix

GROUPS = {
    "leg": ("upperleg", "lowerleg", "foot", "toe"),
    "arm": ("clavicle", "shoulder", "upperarm", "lowerarm", "wrist", "finger", "hand", "metacarpal"),
    "head": ("head", "jaw", "eye", "tongue", "neck03"),
}


class Ctx:
    def __init__(self, base, arm):
        self.base, self.arm = base, arm
        me = base.data
        n = len(me.vertices)
        self.co = L.co_of(me.shape_keys.key_blocks[0]) if me.shape_keys else np.array([v.co[:] for v in me.vertices], dtype=np.float32)
        names = {g.index: g.name for g in base.vertex_groups}
        self.w = {k: np.zeros(n, dtype=np.float32) for k in GROUPS}
        for v in me.vertices:
            for g in v.groups:
                nm = names.get(g.group, "").lower()
                for k, pre in GROUPS.items():
                    if nm.startswith(pre):
                        self.w[k][v.index] += g.weight
        B = arm.data.bones
        self.b = {n: B[n].head_local.copy() for n in B.keys()}
        self.x, self.y, self.z = self.co[:, 0], self.co[:, 1], self.co[:, 2]
        # landmarks (metres, Blender axes: z up, -y front)
        self.hip = self.b["upperleg01.L"].z
        self.knee = self.b["lowerleg01.L"].z
        self.ankle = self.b["foot.L"].z
        self.neck = self.b["neck01"].z
        self.shoulder = self.b["upperarm01.L"].z
        self.chest = self.b["spine02"].z if "spine02" in self.b else (self.hip + self.neck) / 2
        self.waist = self.hip + .13
        self.eye = self.b["eye.L"] if "eye.L" in self.b else Vector((.032, -.08, 1.6))
        self.ez = self.eye.z
        self.ey = self.eye.y


def mat(name, color=(.8, .8, .8), tex=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    pr = nt.nodes["Principled BSDF"]
    pr.inputs["Base Color"].default_value = (*color, 1)
    pr.inputs["Roughness"].default_value = .85
    if tex is not None:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = tex
        nt.links.new(t.outputs["Color"], pr.inputs["Base Color"])
        nt.links.new(t.outputs["Alpha"], pr.inputs["Alpha"])
    return m


def noise_texture(name, density, seed, size=1024, block=2):
    """grey grain with an alpha mask: the stubble, the beard and the buzz cut. The page tints it with the hair colour."""
    rng = np.random.RandomState(seed)
    g = rng.rand(size // block, size // block)
    a = (g < density).astype(np.float32)
    a = np.kron(a, np.ones((block, block), dtype=np.float32))
    shade = np.kron(.45 + .55 * rng.rand(size // block, size // block), np.ones((block, block)))
    px = np.zeros((size, size, 4), dtype=np.float32)
    px[..., 0] = px[..., 1] = px[..., 2] = shade
    px[..., 3] = a
    im = bpy.data.images.new(name, size, size, alpha=True)
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def region(ctx, name, vert_ok, offset, material, extra=None):
    """copy the faces whose three or four vertices pass `vert_ok` (a bool array) from the base mesh, offset along the normal, as a new object"""
    base = ctx.base
    obj = base.copy()
    obj.data = base.data.copy()
    obj.name = obj.data.name = name
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    drop = [f for f in bm.faces if not all(vert_ok[v.index] for v in f.verts)]
    bm.faces.ensure_lookup_table()
    dropped = {f.index for f in drop}
    obj["covers"] = sorted({v.index for f in bm.faces if f.index not in dropped for v in f.verts})      # the body vertices this copy lies on
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.normal_update()
    layers = list(bm.verts.layers.shape.values())
    # the chest of a shirt is smooth: smooth the bust (no nipples, no rib bumps) before the cloth is pushed off the skin
    band = [v for v in bm.verts if ctx.neck - .36 < v.co.z < ctx.neck - .045 and abs(v.co.x) < .17 and v.co.y < ctx.y.mean()]
    if band and bm.verts and name != "underwear":
        orig = {v.index: v.co.copy() for v in band}
        for _ in range(220):
            new = {}
            for v in band:
                nb = [e.other_vert(v).co for e in v.link_edges]
                if nb:
                    new[v.index] = v.co.lerp(sum(nb, Vector()) / len(nb), .5)
            for v in band:
                if v.index in new:
                    v.co = new[v.index]
        # then press the chest towards a straight line (height -> depth), strongest in the middle of the band: a clean shirt front without a bust dome
        zs = np.array([v.co.z for v in band]); ys = np.array([v.co.y for v in band])
        p1, p0 = np.polyfit(zs, ys, 1)
        lo, hi = ctx.neck - .36, ctx.neck - .045
        for v in band:
            w = max(0.0, min(1.0, (.17 - abs(v.co.x)) / .04, (v.co.z - lo) / .04, (hi - v.co.z) / .04)) * .85
            v.co.y = v.co.y + (p0 + p1 * v.co.z - v.co.y) * w
        for v in band:
            d = v.co - orig[v.index]
            for l in layers:
                v[l] += d
        bm.normal_update()
    for v in bm.verts:
        d = v.normal * (offset(v) if callable(offset) else offset)
        v.co += d
        for l in layers:
            v[l] += d
    if extra:
        extra(bm, layers)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return obj


def box_verts(bm, layers, dl, p0, p1, bone="head"):
    pass


def export(obj, arm, out, item_id, gender, state, alpha=False, slot=None):
    fn = f"w-{item_id}-{gender[0]}.glb"
    path = os.path.join(out, fn)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()     # the body's own normals (nipples, ribs) must not shade the cloth
    except RuntimeError:
        pass
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.hide_set(False); obj.hide_viewport = False; obj.hide_render = False
    L.export_glb(path, [obj, arm])
    glb_fix.fix(path, piece=dict(alpha=alpha))
    state["files"][item_id] = fn
    if slot in ("top", "outer", "bottom", "socks") and "covers" in obj.keys():
        state["hide"][item_id] = list(obj["covers"])
    print("SHELL", gender, item_id, os.path.getsize(path), len(obj.data.vertices))
    bpy.data.objects.remove(obj, do_unlink=True)


def make_base_shells(base, arm, gender, out, state, only, wanted):
    import wardrobe as W
    ctx = Ctx(base, arm)
    c = ctx
    arm_free = c.w["arm"] < .5
    leg_free = c.w["leg"] < .5
    torso = arm_free & leg_free & (c.w["head"] < .5)
    # ---- underwear: part of the base model (always worn)
    gray = mat("underwear", (.82, .84, .88))
    brief = region(c, "underwear", ((c.z > c.hip - .085) & (c.z < c.hip + .08) & arm_free) , .0035, gray)
    if gender == "female":      # the bra is its own part: it stays on under every top, the briefs only under nothing
        bra = region(c, "bra", (torso & (c.z > c.neck - .28) & (c.z < c.neck - .115)), .0035, gray)
        state["base_hide"] = list(bra["covers"])      # the skin under the bra is never drawn (no nipples can show through a thin top)
    # ---- the other pieces (exported one by one, not part of the base file)
    if only not in (None, "shells"):
        return
    SLOT_OF = {it["id"]: it["slot"] for it in W.ITEMS}
    todo = {it["id"]: it["src"][1] for it in W.ITEMS if isinstance(it["src"], tuple) and (not wanted or it["id"] in wanted)}
    G = dict(gender=gender)
    white = lambda n: mat(n, (.8, .8, .8))
    for iid, kind in todo.items():
        fn = SHELLS.get(kind)
        if not fn:
            print("NO SHELL", kind)
            continue
        o, alpha = fn(c, iid)
        if o is not None:
            export(o, arm, out, iid, gender, state, alpha, SLOT_OF.get(iid))


# ---- the rules ----------------------------------------------------------------------------------------------------------------------
def _vest(c, iid):
    return region(c, iid, c.w["leg"] < .5, 0, None) if False else (region(c, iid, (c.w["arm"] < .5) & (c.w["leg"] < .5) & (c.w["head"] < .5) & (c.z > c.hip - .02) & (c.z < c.neck - .01), .008, mat(iid)), False)


def _outervest(c, iid):      # a waistcoat: straight armholes, straight hem
    ok = (c.w["arm"] < .5) & (c.w["head"] < .5) & (c.z > c.hip - .03) & (c.z < c.neck - .025) & ((np.abs(c.x) < c.b["upperarm01.L"].x - .035) | (c.z < c.chest + .02))
    return region(c, iid, ok, .032, mat(iid)), False


def loose(c):
    """offset of a jacket or waistcoat: wide over the chest (a polo or a blouse has a bust under it), close elsewhere"""
    lo, hi, nk = c.neck - .36, c.neck - .045, c.neck
    return lambda v: .055 if (lo < v.co.z < hi and abs(v.co.x) < .17) else .032


def arm_t(c):
    """position of every vertex along the arm: (t_upper, t_lower), 0 at the start bone, 1 at the end bone; the arm is mirrored so one side's bones serve both"""
    u, l, w = c.b["upperarm01.L"], c.b["lowerarm01.L"], c.b["wrist.L"]
    P = np.stack([np.abs(c.x), c.y, c.z], axis=1)
    du = np.array((l - u)[:]); dl = np.array((w - l)[:])
    tu = (P - np.array(u[:])) @ du / (du @ du)
    tl = (P - np.array(l[:])) @ dl / (dl @ dl)
    return tu, tl


def _jacket(c, iid):
    torso = (c.w["arm"] < .5) & (c.w["head"] < .5) & (c.z > c.hip - .03) & (c.z < c.neck - .02)
    tu, tl = arm_t(c)
    sleeves = (c.w["arm"] >= .5) & ((tu <= 1) | (tl < .8))      # a cuff above the wrist, a clean ring, never over the hand
    return region(c, iid, torso | sleeves, loose(c), mat(iid)), False


def _leggings(c, iid):
    ok = ((c.w["leg"] >= .5) & (c.z > c.ankle + .02)) | ((c.w["arm"] < .5) & (c.w["head"] < .5) & (c.z > c.hip - .08) & (c.z < c.hip + .075) & (c.w["leg"] < .5)) | ((c.w["leg"] >= .5) & (c.z > c.ankle + .02))
    ok &= c.z > c.ankle + .02
    ok &= (c.z < c.hip + .075) & (c.w["arm"] < .5)
    return region(c, iid, ok, .005, mat(iid)), False


def _sock(top_fn):
    def f(c, iid):
        top = top_fn(c)
        ok = (c.w["leg"] >= .35) & (c.z < top) & (c.z > c.ankle + .03)
        return region(c, iid, ok, .009, mat(iid)), False
    return f


def _tights(c, iid):
    ok = (c.w["arm"] < .5) & (c.w["head"] < .5) & (c.z > c.ankle + .03) & (c.z < c.hip + .06) & ((c.w["leg"] >= .35) | (c.z > c.hip - .09))
    return region(c, iid, ok, .003, mat(iid)), False


def _scarf(c, iid):
    ok = (c.z > c.neck - .035) & (c.z < c.neck + .075) & (c.w["arm"] < .5) & (c.w["head"] < .6) & (np.abs(c.x) < .12)
    return region(c, iid, ok, .02, mat(iid)), False


def _tie(c, iid):
    ok = (np.abs(c.x) < .02 + .004 * (c.z - c.chest) / .1) & (c.z > c.chest - .14) & (c.z < c.neck - .005) & (c.y < c.b["spine03"].y - .02) & (c.w["arm"] < .5) & (c.w["head"] < .5)
    return region(c, iid, ok, .032, mat(iid)), False


def _belt(c, iid):
    ok = (c.z > c.waist - .02) & (c.z < c.waist + .02) & (c.w["arm"] < .5) & (c.w["leg"] < .5)
    return region(c, iid, ok, .026, mat(iid)), False


def _scalp(c, lo_front, lo_side):
    yrel = c.y - c.ey
    t = np.clip((yrel + .02) / .06, 0, 1)
    thr = c.ez + lo_front * (1 - t) + lo_side * t
    return (c.z > thr) & (c.w["head"] >= .3)


def _buzz(c, iid):
    ok = _scalp(c, .07, .0)
    return region(c, iid, ok, .003, mat(iid, tex=noise_texture(iid, .72, 3, block=1))), True


def _stub(c, iid, dens, off, seed):
    yrel = c.y - c.ey
    ok = (c.w["head"] >= .3) & (c.z < c.ez - .045) & (c.z > c.ez - .17) & (yrel < .075) & ~((c.z > c.ez - .1) & (c.z < c.ez - .078) & (np.abs(c.x) < .028) & (yrel < .0))
    return region(c, iid, ok, off, mat(iid, tex=noise_texture(iid, dens, seed))), True


def _beanie(c, iid):
    yrel = c.y - c.ey
    ok = (c.w["head"] >= .3) & ((c.z > c.ez + .032) | ((np.abs(c.x) > .062) & (c.z > c.ez - .035) & (yrel > -.01)))
    return region(c, iid, ok, .012, mat(iid)), False


def _cap(c, iid):
    ok = _scalp(c, .06, .035)

    def brim(bm, layers):
        dl = bm.verts.layers.deform.verify()
        gi = c.base.vertex_groups["head"].index
        z0 = c.ez + .055
        n = 14
        ring = []
        for k in range(n + 1):
            a = math.pi * k / n - math.pi / 2            # -90 .. 90 degrees, front
            for r, dz in ((.095, 0), (.185, -.012)):
                x = math.sin(a) * r * 1.0
                y = c.ey - math.cos(a) * r + .045
                ring.append((x, y, z0 + dz))
        vs = []
        for p in ring:
            v = bm.verts.new(p)
            for l in layers:
                v[l] = Vector(p)
            v[dl][gi] = 1.0
            vs.append(v)
        for k in range(n):
            a, b, cc, d = vs[2 * k], vs[2 * k + 1], vs[2 * k + 3], vs[2 * k + 2]
            bm.faces.new((a, b, cc, d))
    return region(c, iid, ok, .008, mat(iid), extra=brim), False


def _glasses(kind):
    def f(c, iid):
        me = bpy.data.meshes.new(iid)
        bm = bmesh.new()
        e = c.eye
        yf = e.y - .036
        r = {"round": .024, "square": .026, "shades": .028}[kind]
        for sd in (1, -1):
            cx = e.x * sd
            seg = 28 if kind == "round" else 4
            ring = []
            for k in range(seg):
                a = 2 * math.pi * k / seg + (math.pi / 4 if kind != "round" else 0)
                rr = r * (1.0 if kind == "round" else 1.3)
                ring.append((cx + math.cos(a) * rr * (1 if kind != "shades" else 1.15), yf, e.z + math.sin(a) * rr * (1 if kind != "square" else .8)))
            ins = [bm.verts.new(p) for p in ring]
            outs = [bm.verts.new((p[0] + (p[0] - cx) * .13, p[1], p[2] + (p[2] - e.z) * .13)) for p in ring]
            outb = [bm.verts.new((p[0] + (p[0] - cx) * .13, p[1] - .006, p[2] + (p[2] - e.z) * .13)) for p in ring]
            inb = [bm.verts.new((p[0], p[1] - .006, p[2])) for p in ring]
            for k in range(seg):
                k2 = (k + 1) % seg
                for quad in ((ins[k], ins[k2], outs[k2], outs[k]), (outs[k], outs[k2], outb[k2], outb[k]), (outb[k], outb[k2], inb[k2], inb[k]), (inb[k], inb[k2], ins[k2], ins[k])):
                    bm.faces.new(quad)
            if kind == "shades":
                lens = bm.verts.new((cx, yf - .003, e.z))
                for k in range(seg):
                    bm.faces.new((ins[k], ins[(k + 1) % seg], lens))
            # temple arm to the ear
            a0 = bm.verts.new((cx + sd * (r * 1.3 + .005), yf, e.z + .005)); a1 = bm.verts.new((cx + sd * (r * 1.3 + .005), yf - .006, e.z + .005))
            a2 = bm.verts.new((e.x * sd * 2.1, e.y + .1, e.z + .0)); a3 = bm.verts.new((e.x * sd * 2.1, e.y + .1, e.z - .006))
            a4 = bm.verts.new((cx + sd * (r * 1.3 + .005), yf, e.z - .002)); a5 = bm.verts.new((cx + sd * (r * 1.3 + .005), yf - .006, e.z - .002))
            bm.faces.new((a0, a1, a5, a4)); bm.faces.new((a0, a2, a3, a4)); bm.faces.new((a1, a5, a3, a2))
        # bridge
        b = [bm.verts.new(p) for p in ((e.x * .45, yf, e.z + .006), (-e.x * .45, yf, e.z + .006), (-e.x * .45, yf, e.z + .001), (e.x * .45, yf, e.z + .001))]
        bm.faces.new(b)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(iid, me)
        bpy.context.scene.collection.objects.link(ob)
        vg = ob.vertex_groups.new(name="head")
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        ob.parent = c.arm
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = c.arm
        me.materials.append(mat(iid, (.1, .1, .1)))
        return ob, False
    return f


def _slacks(c, iid):      # straight trousers cut from the legs: a little looser than leggings, down to the ankle
    ok = (c.w["leg"] >= .5) & (c.z > c.ankle + .02) | ((c.w["arm"] < .5) & (c.w["head"] < .5) & (c.z > c.hip - .08) & (c.z < c.hip + .075) & (c.w["leg"] < .5))
    ok &= (c.z < c.hip + .075) & (c.w["arm"] < .5) & (c.z > c.ankle + .02)
    return region(c, iid, ok, .032, mat(iid)), False


def _shirt(long_sleeve, three_q=False, polo=False):
    def f(c, iid):
        wr = c.b["wrist.L"]
        torso = (c.w["arm"] < .5) & (c.w["head"] < (.6)) & (c.z > c.hip - .01) & (c.z < c.neck + (.03))
        tu, tl = arm_t(c)
        if three_q:
            sl = (c.w["arm"] >= .5) & ((tu <= 1) | (tl < .45))
        elif long_sleeve:
            sl = (c.w["arm"] >= .5) & ((tu <= 1) | (tl < .9))
        else:
            sl = (c.w["arm"] >= .5) & (tu < .62)
        nk = c.neck
        ch = c.chest
        hp = c.hip
        def off(v):      # tucked in: close to the body at the hem so trousers and skirts lie outside it, a loose chest, a stiff collar
            z = v.co.z
            if z > nk - .005:
                return .024 if polo else .017
            base = .016 if (nk - .36 < z < nk - .045 and abs(v.co.x) < .17) else .009
            return min(base, .003 + max(0.0, z - (hp + .02)) * .09)      # a stiff collar band stands off the neck; the chest hangs loose
        return region(c, iid, torso | sl, off, mat(iid)), False
    return f


SHELLS = {
    "shirt-long": _shirt(True), "shirt-3q": _shirt(True, True), "slacks": _slacks, "shirt-short": _shirt(False), "polo": _shirt(False, polo=True),
    "vest": _vest, "outervest": _outervest, "jacket": _jacket, "leggings": _leggings,
    "sock-ankle": _sock(lambda c: c.ankle + .06), "sock-crew": _sock(lambda c: c.ankle + .2), "sock-knee": _sock(lambda c: c.knee + .02),
    "tights": _tights, "scarf": _scarf, "tie": _tie, "belt": _belt, "buzz": _buzz,
    "stubble": lambda c, i: _stub(c, i, .22, .0015, 5), "beard": lambda c, i: _stub(c, i, .62, .004, 6),
    "beanie": _beanie, "cap": _cap,
    "glasses-round": _glasses("round"), "glasses-square": _glasses("square"), "glasses-shades": _glasses("shades"),
}
