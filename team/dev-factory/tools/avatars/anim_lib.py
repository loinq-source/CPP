"""Procedural body animation for the MPFB "default" rig (163 bones), authored with Blender's Python API.

A pose is built every frame from a few parameters (root offset, spine lean/twist, head, arm and leg targets), the bones are placed with
2-bone IK for the legs and arms and FK for the spine, and the result is keyed. No motion capture and no downloaded animation is used.
Conventions (armature space, as the rig is built): +X = the character's left, -Y = front, +Z = up. The glTF export turns it into Y-up, +Z front.
"""
import math
import bpy
from mathutils import Vector, Matrix, Quaternion

FPS = 30


class Rigger:
    def __init__(self, arm, height=None):
        self.arm = arm
        self.pb = arm.pose.bones
        self.rest = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in arm.data.bones}
        for p in self.pb:
            p.rotation_mode = "QUATERNION"
        self.driven = set()
        # the height of the character: the top of its meshes when given (the page scales the model by its mesh height), else the highest bone + a head
        self.H = float(height) if height else max(v[0].z for v in self.rest.values()) + 0.2
        self.u = self.H / 1.72                                          # scale against a 1.72 m reference person
        r = self.rest
        self.thigh = (r["lowerleg01.L"][0] - r["upperleg01.L"][0]).length
        self.shin = (r["foot.L"][0] - r["lowerleg01.L"][0]).length
        self.uarm = (r["lowerarm01.L"][0] - r["upperarm01.L"][0]).length
        self.farm = (r["wrist.L"][0] - r["lowerarm01.L"][0]).length

    # -- low level ---------------------------------------------------------------------------------------------------------------
    def update(self):
        bpy.context.view_layer.update()

    def reset(self):
        for p in self.pb:
            p.location = (0, 0, 0)
            p.rotation_quaternion = (1, 0, 0, 0)
            p.scale = (1, 1, 1)
        self.update()

    def head(self, name):
        return self.pb[name].head.copy()

    def rot_about(self, name, pivot, delta3):
        """rotate the posed bone about `pivot` (armature space) by the 3x3 rotation `delta3` and keep its children following"""
        p = self.pb[name]
        T = Matrix.Translation(pivot) @ delta3.to_4x4() @ Matrix.Translation(-pivot)
        p.matrix = T @ p.matrix
        p.scale = (1, 1, 1)            # a matrix assignment can leave a tiny scale behind: keep the bones rigid
        self.update()
        self.driven.add(name)

    def move(self, name, offset):
        p = self.pb[name]
        p.matrix = Matrix.Translation(offset) @ p.matrix
        p.scale = (1, 1, 1)
        self.update()
        self.driven.add(name)

    def euler(self, x=0.0, y=0.0, z=0.0):
        """a rotation in armature axes (degrees): x = pitch (positive leans the top toward the front), y = roll, z = yaw (positive turns to the left)"""
        return (Matrix.Rotation(math.radians(z), 3, "Z") @ Matrix.Rotation(math.radians(y), 3, "Y") @ Matrix.Rotation(math.radians(x), 3, "X"))

    def fk(self, name, x=0.0, y=0.0, z=0.0):
        self.rot_about(name, self.head(name), self.euler(x, y, z))

    def aim(self, name, target_pos, via):
        """turn `name` about its head so that the posed point `via` (a child head) ends up on the line toward target_pos"""
        h = self.head(name)
        cur = self.head(via) - h
        want = target_pos - h
        if cur.length < 1e-6 or want.length < 1e-6:
            return
        q = cur.rotation_difference(want)
        self.rot_about(name, h, q.to_matrix())

    # -- IK ------------------------------------------------------------------------------------------------------------------------
    def ik2(self, a, b, end, target, pole, lens):
        """2-bone IK. a = root joint bone (its head is the joint), b = middle joint bone, end = end joint bone. Moves the posed joints so that
        head(end) reaches `target` (as far as the limb allows), the middle joint bending toward `pole` (a direction)."""
        A = self.head(a)
        l1, l2 = lens
        d = target - A
        dist = min(max(d.length, abs(l1 - l2) + 1e-4), l1 + l2 - 1e-4)
        dirn = d.normalized()
        cosA = (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)
        ang = math.acos(max(-1.0, min(1.0, cosA)))
        pv = (pole - dirn * pole.dot(dirn))
        if pv.length < 1e-6:
            pv = Vector((0, -1, 0))
        pv.normalize()
        mid = A + dirn * (math.cos(ang) * l1) + pv * (math.sin(ang) * l1)
        endp = A + dirn * dist
        self.aim(a, mid, b)
        self.aim(b, endp, end)

    # -- keying ----------------------------------------------------------------------------------------------------------------------
    def sample(self):
        """the current local transform of every driven bone, as {bone: (location xyz, quaternion wxyz)}"""
        return {n: (tuple(self.pb[n].location), tuple(self.pb[n].rotation_quaternion)) for n in self.driven}

    def write_action(self, name, frames):
        """frames: {frame number: sample()} -> a new Action with one F-curve per channel (written directly, so no animation is evaluated while posing)"""
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        bones = sorted({b for f in frames.values() for b in f})
        for b in bones:
            for kind, n in (("location", 3), ("rotation_quaternion", 4)):
                for i in range(n):
                    fc = act.fcurves.new(data_path=f'pose.bones["{b}"].{kind}', index=i, action_group=b)
                    for fr in sorted(frames):
                        if b in frames[fr]:
                            v = frames[fr][b][0 if kind == "location" else 1][i]
                            fc.keyframe_points.insert(fr, v, options={"FAST"})
                    fc.update()
        return act
