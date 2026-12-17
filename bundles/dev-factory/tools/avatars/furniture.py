"""Office furniture as real 3D models (GLB), authored here from primitives (no third-party assets, nothing to license).

    blender --background --python furniture.py -- --out web/static/models

Every piece is built in the frame of the person who uses it: the origin is on the floor under the pelvis of the person sitting there, +Z is the direction they face,
+Y is up, metres. The page puts a piece at the seat and turns it with the person's heading, so a desk, a chair and a person line up exactly.
Materials are named so the page can recolour them: "screen" (on / off), "fabric" (the tint of the chair), the others stay as built."""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "web", "static", "models")
if "--out" in sys.argv:
    OUT = sys.argv[sys.argv.index("--out") + 1]

COL = dict(wood=(.78, .60, .40), wood_dark=(.50, .37, .24), metal=(.62, .65, .70), dark=(.10, .11, .14), plastic=(.16, .18, .22), key=(.80, .82, .86), screen=(.06, .16, .15),
           fabric=(.23, .29, .40), white=(.93, .94, .96), leaf=(.25, .62, .38), leaf2=(.19, .52, .32), pot=(.72, .52, .38), soil=(.28, .20, .14), water=(.55, .78, .92),
           sofa=(.42, .50, .66), cushion=(.55, .65, .80), silver=(.80, .82, .86))
_mats = {}


def mat(name, rough=.7, metal=0.0, emit=None):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    if name == "screen":      # a (white) texture slot, so the exporter keeps the UVs: the page puts the picture of the monitor there
        img = bpy.data.images.new("screen", 4, 4)
        img.pixels = [1.0] * 64
        tex = m.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = img
        m.node_tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    if name != "screen":
        b.inputs["Base Color"].default_value = (*COL.get(name, (.5, .5, .5)), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = 1.0
    _mats[name] = m
    return m


ROUGH = dict(wood=.55, wood_dark=.6, metal=.35, dark=.5, plastic=.45, key=.5, screen=.25, fabric=.95, white=.5, leaf=.8, leaf2=.8, pot=.8, soil=1, water=.2, sofa=.95, cushion=.95, silver=.3)
METAL = dict(metal=.8, silver=.7)


def M(name):
    return mat(name, ROUGH.get(name, .7), METAL.get(name, 0.0))


class Piece:
    def __init__(self):
        self.objs = []

    def _fin(self, o, m, bevel, smooth=True):
        o.data.materials.append(M(m))
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        if bevel:
            md = o.modifiers.new("b", "BEVEL")
            md.width = bevel
            md.segments = 3
            md.limit_method = "ANGLE"
            bpy.ops.object.modifier_apply(modifier="b")
        if smooth:
            bpy.ops.object.shade_auto_smooth(angle=math.radians(40)) if hasattr(bpy.ops.object, "shade_auto_smooth") else bpy.ops.object.shade_smooth()
        o.select_set(False)
        self.objs.append(o)
        return o

    def box(self, size, loc, m, bevel=.006, rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
        o = bpy.context.active_object
        o.scale = size
        bpy.ops.object.transform_apply(scale=True)
        if m == "screen":      # the picture on the monitor: the whole texture on the face that looks at the sitter (seen from -Z, the sitter's right is -X)
            uv = o.data.uv_layers.active or o.data.uv_layers.new(name="UVMap")
            for poly in o.data.polygons:
                for li in poly.loop_indices:
                    c = o.data.vertices[o.data.loops[li].vertex_index].co
                    d = c - Vector(loc)      # the vertices are in world space already (transform_apply bakes location and rotation)
                    up = (math.cos(rot[0]), math.sin(rot[0]))
                    uv.data[li].uv = ((size[0] / 2 - d.x) / size[0], (d.y * up[0] + d.z * up[1]) / size[1] + .5)
        return self._fin(o, m, bevel)

    def cyl(self, r, h, loc, m, seg=24, bevel=0.0, rot=(0, 0, 0)):      # loc is the bottom centre
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=seg, location=(loc[0], loc[1] + h / 2, loc[2]), rotation=(math.pi / 2, 0, 0))
        o = bpy.context.active_object
        bpy.ops.object.transform_apply(rotation=True)
        return self._fin(o, m, bevel)

    def sphere(self, r, loc, m, scale=(1, 1, 1), seg=16):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=max(6, seg // 2))
        o = bpy.context.active_object
        o.scale = scale
        bpy.ops.object.transform_apply(scale=True)
        return self._fin(o, m, 0)

    def sector(self, r0, r1, a0, a1, y0, y1, m, n=16, bevel=.012):      # a ring sector solid around the origin (angles from +X towards +Z)
        bm = bmesh.new()
        P = lambda r, a, y: bm.verts.new((math.cos(a) * r, y, math.sin(a) * r))
        ring = []
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            ring.append((P(r0, a, y0), P(r1, a, y0), P(r1, a, y1), P(r0, a, y1)))
        for i in range(n):
            A, B = ring[i], ring[i + 1]
            for k in range(4):
                k2 = (k + 1) % 4
                bm.faces.new((A[k], A[k2], B[k2], B[k]))
        bm.faces.new(ring[0][::-1]); bm.faces.new(ring[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("sector"); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new("sector", me)
        bpy.context.collection.objects.link(o)
        return self._fin(o, m, bevel)

    def export(self, name):
        bpy.ops.object.select_all(action="DESELECT")
        for o in self.objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = self.objs[0]
        bpy.ops.object.join()
        o = bpy.context.active_object
        o.name = name
        bpy.context.scene.cursor.location = (0, 0, 0)
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
        o.rotation_euler = (math.pi / 2, 0, 0)      # everything above is modelled with Y up and Z forward: turn it into Blender's Z up so the glTF exporter hands over Y up
        bpy.ops.object.transform_apply(rotation=True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, f"f-{name}.glb"), export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_cameras=False, export_lights=False)
        print("FURNITURE", name, os.path.getsize(os.path.join(OUT, f"f-{name}.glb")))
        bpy.data.objects.remove(o, do_unlink=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()


# ---------------------------------------------------------------- desk, monitor, keyboard, mouse, mug
def desk():
    p = Piece()
    p.box((1.7, .05, .85), (0, .745, .95), "wood", .01)
    for sx in (-1, 1):
        p.box((.04, .72, .75), (sx * .80, .36, .95), "wood_dark", .004)
    p.box((1.56, .46, .03), (0, .47, 1.33), "wood_dark", .004)
    p.box((.4, .5, .7), (.52, .30, .98), "wood_dark", .006)                     # drawer unit under the right end
    for k in range(3):
        p.box((.34, .13, .02), (.52, .17 + k * .16, .625), "wood", .004)
        p.box((.1, .02, .02), (.52, .17 + k * .16, .61), "metal", .004)
    p.export("desk")


def monitor():
    p = Piece()
    z = 1.14
    p.cyl(.13, .014, (0, .77, z), "plastic", 32)
    p.box((.05, .2, .035), (0, .88, z + .015), "plastic", .005)
    p.box((.68, .41, .035), (0, 1.17, z), "dark", .008)
    p.box((.60, .33, .004), (0, 1.17, z - .0185), "screen", 0)
    # keyboard (a base and rows of keys), mouse and a mug
    kz = .66
    p.box((.44, .016, .15), (0, .778, kz), "plastic", .006)
    for r in range(4):
        for c in range(13):
            p.box((.027, .008, .026), (-.19 + c * .0315, .79, kz - .045 + r * .03), "key", 0)
    p.box((.18, .008, .022), (-.02, .79, kz + .055 - .0), "key", 0) if False else None
    p.box((.2, .008, .024), (0, .79, kz + .055), "key", 0)
    p.sphere(.04, (-.42, .785, .68), "white", (1, .45, 1.5), 16)               # the mouse, under the right hand
    p.cyl(.05, .1, (.62, .77, .86), "white", 20)                                # a mug
    p.export("monitor")


def laptop():
    p = Piece()
    p.box((.5, .018, .34), (0, .779, .90), "silver", .008)
    p.box((.4, .004, .2), (0, .79, .88), "dark", .002)
    t = math.radians(100)
    p.box((.5, .3, .014), (0, .78 + math.sin(t - math.pi / 2) * .15 + .02, 1.07 + .015), "silver", .006, rot=(math.radians(-10), 0, 0))
    p.box((.46, .26, .004), (0, .78 + math.sin(t - math.pi / 2) * .15 + .02, 1.07 - .0), "screen", 0, rot=(math.radians(-10), 0, 0))
    p.export("laptop")


def chair():
    p = Piece()
    for k in range(5):
        a = k * 2 * math.pi / 5
        p.box((.30, .028, .045), (math.cos(a) * .15, .07, math.sin(a) * .15), "plastic", .008, rot=(0, -a, 0))
        p.cyl(.025, .04, (math.cos(a) * .29, 0, math.sin(a) * .29), "dark", 10)
    p.cyl(.03, .3, (0, .08, 0), "metal", 12)
    p.box((.54, .09, .52), (0, .465, .0), "fabric", .035)
    p.box((.5, .46, .07), (0, .78, -.27), "fabric", .03, rot=(math.radians(-6), 0, 0))
    p.box((.05, .3, .04), (0, .55, -.2), "plastic", .006)
    for sx in (-1, 1):
        p.box((.04, .2, .04), (sx * .28, .55, -.05), "plastic", .006)
        p.box((.06, .02, .3), (sx * .28, .66, -.04), "dark", .008)
    p.export("chair")


# ---------------------------------------------------------------- lounge: a round armchair for two (origin = the centre of the table, the arc is centred on +X)
def loveseat():
    p = Piece()
    a0, a1 = -.43, .43
    p.sector(.98, 1.52, a0, a1, .06, .30, "dark", 14, .01)                       # plinth
    p.sector(.98, 1.50, a0, a1, .30, .45, "cushion", 14, .03)                    # seat cushion
    p.sector(1.50, 1.74, a0 - .03, a1 + .03, .30, .98, "sofa", 14, .05)          # curved back
    for s in (-1, 1):
        a = a1 + .03 if s > 0 else a0 - .03
        p.sector(.98, 1.74, a - (.07 if s > 0 else 0), a + (0 if s > 0 else .07), .30, .66, "sofa", 3, .03)       # arm rests
    p.export("loveseat")


def sofa():      # two-seater, faces +Z, origin under the middle of the seat plane (the two seats are at x = -.5 and +.5)
    p = Piece()
    p.box((1.9, .34, .9), (0, .17, -.02), "dark", .01)
    for sx in (-.5, .5):
        p.box((.9, .17, .72), (sx, .45, .06), "cushion", .045)
    p.box((1.9, .6, .22), (0, .66, -.34), "sofa", .06, rot=(math.radians(-6), 0, 0))
    for sx in (-1, 1):
        p.box((.16, .5, .9), (sx * .98, .4, -.02), "sofa", .05)
    p.export("sofa")


def stool():
    p = Piece()
    p.cyl(.2, .08, (0, .38, 0), "cushion", 24, .03)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        p.cyl(.015, .38, (math.cos(a) * .13, 0, math.sin(a) * .13), "metal", 8)
    p.export("stool")


def table():     # the low table by the sofa, long side along Z
    p = Piece()
    p.box((.8, .05, 1.4), (0, .365, 0), "wood", .012)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.box((.05, .34, .05), (sx * .34, .17, sz * .62), "wood_dark", .005)
    p.cyl(.09, .12, (0, .39, .3), "white", 16)
    p.export("lowtable")


def plant():
    p = Piece()
    p.cyl(.26, .38, (0, 0, 0), "pot", 20, .012)
    p.cyl(.22, .03, (0, .37, 0), "soil", 20)
    import random
    random.seed(4)
    for k in range(14):
        a = random.random() * 6.283
        r = random.random() * .13
        h = .6 + random.random() * .5
        p.sphere(.13 + random.random() * .07, (math.cos(a) * r, .38 + h * .75, math.sin(a) * r), "leaf" if k % 2 else "leaf2", (1, 1.3, 1), 12)
        p.cyl(.008, h * .7, (math.cos(a) * r * .3, .38, math.sin(a) * r * .3), "leaf2", 6)
    p.export("plant")


def cooler():
    p = Piece()
    p.box((.36, .95, .34), (0, .475, 0), "white", .02)
    p.box((.34, .04, .32), (0, .97, 0), "silver", .01)
    p.cyl(.15, .38, (0, .99, 0), "water", 20, .02)
    p.box((.08, .05, .04), (0, .74, .17), "plastic", .005)
    p.export("cooler")


def make(fn):
    reset()
    fn()


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fn in (desk, monitor, laptop, chair, loveseat, sofa, stool, table, plant, cooler):
        make(fn)
