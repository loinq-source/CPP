"""Blender preview render of the current scene: python preview.py -- out.png [yaw_deg] [engine]. Used to look at a character before exporting it."""
import sys, math, bpy
from mathutils import Vector
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out = argv[0] if argv else "/tmp/preview.png"
yaw = math.radians(float(argv[1])) if len(argv) > 1 else 0.0
engine = argv[2] if len(argv) > 2 else "BLENDER_WORKBENCH"
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
hi = max(max((o.matrix_world @ Vector(c)).z for c in o.bound_box) for o in meshes)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); bpy.context.scene.collection.objects.link(cam)
cam.data.lens = 70
d = float(argv[3]) if len(argv) > 3 else 5.2
zc = float(argv[4]) if len(argv) > 4 else hi * .5
cam.location = (math.sin(yaw) * d, math.cos(yaw) * -d, zc)
cam.rotation_euler = (math.radians(90), 0, yaw)
bpy.context.scene.camera = cam
sc = bpy.context.scene
sc.render.engine = engine
sc.render.resolution_x, sc.render.resolution_y = 700, 1000
sc.render.filepath = out
if engine == "BLENDER_WORKBENCH":
    sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "TEXTURE"; sh.show_cavity = False
    sc.world = bpy.data.worlds.new("w"); sc.world.color = (.2, .25, .35)
else:
    w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.35, .4, .5, 1); sc.world = w
    for loc, e in (((-3, -4, 4), 400), ((4, -3, 2), 200)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = e; l.data.size = 3; l.location = loc; l.rotation_euler = (math.radians(60), 0, math.radians(-30)); sc.collection.objects.link(l)
bpy.ops.render.render(write_still=True)
print("RENDERED", out)
