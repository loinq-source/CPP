"""The clip library: every clip is a function of time that poses a Rigger (see anim_lib.py) and is keyed at 30 fps.
Each clip is a seamless loop except the one-shots (marked once=True). Distances scale with the character (Rigger.u, 1.0 = a 1.72 m person)."""
import math
from mathutils import Vector
from anim_lib import Rigger, FPS

S2 = lambda x: x * x * (3 - 2 * x)


def sn(t, period, ph=0.0):
    return math.sin(2 * math.pi * (t / period + ph))


class Pose:
    """parameters of one frame"""
    def __init__(self):
        self.root = Vector((0, 0, 0))          # pelvis offset in armature axes (x left, y back, z up)
        self.lean = 0.0                        # spine pitch, degrees, positive = forward
        self.side = 0.0                        # spine roll (lateral bend), degrees
        self.twist = 0.0                       # spine yaw, degrees, positive = to the left
        self.head = (0.0, 0.0, 0.0)            # pitch (positive = nod down), roll, yaw (positive = look to the left)
        self.foot = {1: None, -1: None}        # ankle targets for the left (+1) and right (-1) leg, armature space; None = rest position
        self.hand = {1: None, -1: None}        # wrist targets; None = relaxed arm hanging by the side
        self.elbow_pole = {1: Vector((.6, .7, -.2)), -1: Vector((-.6, .7, -.2))}
        self.knee_pole = Vector((0, -1, .15))
        self.arm_swing = {1: 0.0, -1: 0.0}     # shoulder swing (degrees, positive = forward) used when `hand` is None
        self.arm_open = {1: 12.0, -1: 12.0}    # arm abduction (degrees) when relaxed
        self.elbow = {1: 14.0, -1: 14.0}       # elbow flex when relaxed
        self.eye = (0.0, 0.0)                  # gaze pitch / yaw (degrees)
        self.shrug = 0.0
        self.foot_pitch = {1: 0.0, -1: 0.0}
        self.hand_head = {1: None, -1: None}   # wrist target given relative to the head (rest frame), follows the head when it moves
        self.hh_w = {1: 1.0, -1: 1.0}


SPINE = ["spine05", "spine04", "spine03", "spine02", "spine01"]
NECK = ["neck01", "neck02", "neck03"]


def apply(R: Rigger, P: Pose):
    R.reset()
    r = R.rest
    u = R.u
    # pelvis (the root bone carries the whole body)
    R.move("root", P.root)
    # spine: lean/side/twist shared by the five spine bones, weighted toward the chest
    w = [.12, .16, .22, .26, .24]
    for n, k in zip(SPINE, w):
        R.fk(n, x=P.lean * k, y=P.side * k, z=P.twist * k)
    # neck and head
    hp, hr, hy = P.head
    for n, k in zip(NECK, (.25, .25, .2)):
        R.fk(n, x=hp * k, y=hr * k, z=hy * k)
    R.fk("head", x=hp * .3, y=hr * .3, z=hy * .3)
    # eyes
    for n in ("eye.L", "eye.R"):
        R.fk(n, x=P.eye[0], z=P.eye[1])
    # legs first (they define the support), then arms
    for sd, s in ((1, "L"), (-1, "R")):
        tgt = P.foot[sd]
        hip = R.head(f"upperleg01.{s}")
        if tgt is None:
            tgt = r[f"foot.{s}"][0] + Vector((0, 0, 0))
            tgt = tgt + P.root * 0                         # planted at the rest position; the root offset is absorbed by IK
        R.ik2(f"upperleg01.{s}", f"lowerleg01.{s}", f"foot.{s}", tgt, P.knee_pole, (R.thigh, R.shin))
        if P.foot_pitch[sd]:
            R.fk(f"foot.{s}", x=P.foot_pitch[sd])
    for sd, s in ((1, "L"), (-1, "R")):
        if P.shrug:
            R.fk(f"clavicle.{s}", z=-sd * P.shrug)
        tgt = P.hand[sd]
        if P.hand_head[sd] is not None:
            hb = R.pb["head"]
            dR = hb.matrix.to_3x3() @ hb.bone.matrix_local.to_3x3().inverted()
            ht = hb.head + dR @ P.hand_head[sd]
            tgt = ht if tgt is None else tgt.lerp(ht, P.hh_w[sd])
        if tgt is None:
            # relaxed arm: the rest pose is an A-pose (about 42 degrees from the body), bring it to `arm_open` degrees, swing and bend the elbow
            ua = f"upperarm01.{s}"
            R.rot_about(ua, R.head(ua), R.euler(x=-P.arm_swing[sd], y=sd * (42.0 - P.arm_open[sd])))
            # the forearm hangs under the elbow, bent forward by `elbow` degrees (the rest pose has the forearm turned out)
            lo = f"lowerarm01.{s}"
            el = R.head(lo)
            fl = math.radians(P.elbow[sd])
            R.aim(lo, el + Vector((sd * .015, -math.sin(fl), -math.cos(fl))) * R.farm, f"wrist.{s}")
        else:
            R.ik2(f"upperarm01.{s}", f"lowerarm01.{s}", f"wrist.{s}", tgt, P.elbow_pole[sd], (R.uarm, R.farm))


# ---- standing locomotion ----------------------------------------------------------------------------------------------------------------
STRIDE = 1.02          # metres of floor per walk cycle for a 1.78 m person (the page uses the same number: WALK_STRIDE)
GAIT = .5             # how far the feet stay from the midline compared with the rest pose (the rest pose stands with the legs apart)


def rest_foot(R, sd):
    return R.rest[f"foot.{'L' if sd == 1 else 'R'}"][0].copy()


def walk_pose(R, ph, speed=1.0):
    """one frame of the walk cycle at phase ph (0..1). speed 1.0 = walking; 1.9 = running (longer, higher, more lean). The stride equals the
    distance the page moves the person per cycle, so the stance foot does not slide on the floor."""
    H = R.H
    P = Pose()
    run = max(0.0, speed - 1.0)
    cyc = (STRIDE / 1.78) * H * (1 + .62 * run)      # distance per cycle (model units): the page moves a person STRIDE*sc per cycle and draws it 1.78*sc tall
    ss = .6 - .17 * run                            # stance fraction
    A = cyc * ss / 2
    lift_h = (.075 + .06 * run) * H
    fw = {}
    for sd in (1, -1):
        p = (ph + (0.0 if sd == 1 else .5)) % 1.0
        if p < ss:
            fwd = A - 2 * A * (p / ss)
            lift = 0.0
        else:
            u = (p - ss) / (1 - ss)
            fwd = -A + 2 * A * (.5 - .5 * math.cos(math.pi * u))
            lift = math.sin(math.pi * u) * lift_h
        fw[sd] = fwd
        f = rest_foot(R, sd)
        f.x *= GAIT
        P.foot[sd] = f + Vector((0, -fwd, lift))
        # heel strike (toe up) while the foot is in front, push-off (toe down) at the back, then a swing that starts where the stance ends
        P.foot_pitch[sd] = (-10 * (p / ss) ** 3) if p < ss else (-10 + 28 * math.sin(math.pi * min(1.0, (p - ss) / (1 - ss))))
    bob = (.0 + .02 * run) * H
    # the pelvis sits between the two feet (so neither leg is stretched while the other is folded) and at the height where the stance leg is straight
    # (a little bent, never buckled): highest in mid-stance, lowest when both feet are on the floor
    cy = -(fw[1] + fw[-1]) / 2 * .8
    P.root = Vector((0, cy, 0))
    need = -1e9
    for sd in (1, -1):
        hip = R.rest[f"upperleg01.{'L' if sd == 1 else 'R'}"][0] + Vector((0, cy, 0))
        tgt = P.foot[sd]
        reach = .992 * (R.thigh + R.shin)
        dx, dy = tgt.x - hip.x, tgt.y - hip.y
        dz2 = reach * reach - dx * dx - dy * dy
        top = tgt.z + math.sqrt(max(dz2, 0.0))           # the highest the hip can be while this leg reaches its foot
        need = max(need, hip.z - top)
    P.root = Vector((.008 * H * math.sin(2 * math.pi * ph), cy, -max(need, -.03 * H)))
    P.lean = 1.5 + 9 * run
    P.twist = 5 * (fw[1] / A) * (1 + run)
    P.side = 1.2 * math.sin(2 * math.pi * ph + 1.0)
    for sd in (1, -1):
        P.arm_swing[sd] = -sd * 0 + (-(fw[sd] / A) * (24 + 22 * run))
        P.arm_open[sd] = 10 - 3 * run
        P.elbow[sd] = 14 + 38 * run + 8 * (1 - (fw[-sd] / A)) * .5
    P.head = (-2.0 * math.cos(4 * math.pi * ph) - 3 * run, 0, -P.twist * .8)
    P.eye = (0.0, 0.0)
    return P


# ---- the other standing clips ----------------------------------------------------------------------------------------------------------
def idle_pose(R, t, T=6.0):
    P = Pose()
    H = R.H
    # weight shift from one leg to the other, breathing, tiny head and gaze movement; the cycle is T seconds
    shift = sn(t, T)
    P.root = Vector((.014 * H * shift, 0, -.004 * H * abs(shift)))
    P.side = 1.8 * shift
    P.twist = 2.0 * sn(t, T, .25)
    P.lean = 1.0 + 0.9 * sn(t, T / 3, .1)            # breath
    P.head = (-1.5 + 1.2 * sn(t, T / 2, .3), 2.0 * sn(t, T, .5), 5.0 * sn(t, T, .7) + 3.0 * sn(t, T / 3, .2))
    P.eye = (2.0 * sn(t, T / 2, .1), 4.0 * sn(t, T / 3, .6))
    for sd in (1, -1):
        P.arm_swing[sd] = 3.0 * sn(t, T / 2, .1 * sd)
        P.arm_open[sd] = 12.0 + 1.5 * sn(t, T / 3, sd * .2)
        P.elbow[sd] = 16.0 + 3.0 * sn(t, T / 3, .4)
        f = R.rest[f"foot.{'L' if sd == 1 else 'R'}"][0].copy()
        P.foot[sd] = f
    P.shrug = .8 * sn(t, T / 3, .2)
    return P


def look_pose(R, t, T=8.0):
    """standing, turning the head and the eyes to look around (the eyes lead, the head follows)"""
    P = idle_pose(R, t, 6.0)
    yaw = 38 * (math.sin(2 * math.pi * t / T) * .8 + math.sin(4 * math.pi * t / T + .6) * .25)
    P.head = (-2 + 3 * sn(t, T / 2, .2), 3 * sn(t, T, .1), yaw * .75)
    P.eye = (2 * sn(t, T / 2), yaw * .3)
    P.twist += yaw * .12
    return P


def hands_front(R, t, T, amp, side_only=None, base=1.05):
    """talking gestures: wrist targets in front of the chest that wander, one hand more than the other"""
    H = R.H
    u = H / 1.8
    out = {}
    ro = R.rest["root"][0]
    for sd in (1, -1):
        if side_only and side_only != sd:
            continue
        k = 1.0 if sd == 1 else .55
        ph = 0.0 if sd == 1 else .37
        x = sd * (.14 + .08 * amp * math.sin(2 * math.pi * (t / T + ph))) * u
        y = ro.y - (.32 + .07 * amp * math.sin(2 * math.pi * (1.7 * t / T + ph + .2))) * u
        z = (base - .13 + .11 * amp * k * math.sin(2 * math.pi * (1.3 * t / T + ph + .5))) * u
        out[sd] = Vector((x, y, z))
    return out


def talk_stand_pose(R, t, T=4.0):
    P = idle_pose(R, t, 6.0)
    g = hands_front(R, t, T, 1.0)
    P.hand[1] = g[1]
    P.hand[-1] = None
    P.arm_swing[-1] = 4
    P.head = (2.0 * math.sin(2 * math.pi * t / 1.3) + 1, 3 * sn(t, T, .1), 6 * sn(t, T, .3))
    P.lean = 4.0 + 1.5 * sn(t, 1.3)
    return P


def think_stand_pose(R, t, T=6.0):
    P = idle_pose(R, t, 6.0)
    P.hand_head[-1] = Vector((-.04, -.085, -.075 + .003 * math.sin(2 * math.pi * t / T)))
    P.elbow_pole[-1] = Vector((-.3, .8, -.5))
    P.head = (4 + 2 * sn(t, T), -5, -9 * sn(t, T, .2))
    P.eye = (-10, 12 * sn(t, T))
    P.side = -3
    P.root = Vector((-.01 * R.H, 0, 0))
    return P


# ---- sitting -----------------------------------------------------------------------------------------------------------------------------
def sit_base(R, t, T=6.0):
    """the pelvis on a seat 0.51 high (page units), thighs forward, feet flat on the floor"""
    P = Pose()
    u = R.H / 1.8
    ro = R.rest["root"][0]
    seat_pelvis = .60 * u
    P.root = Vector((0, .05 * u, seat_pelvis - ro.z))
    for sd in (1, -1):
        f = R.rest[f"foot.{'L' if sd == 1 else 'R'}"][0].copy()
        P.foot[sd] = Vector((f.x * 1.15, f.y - .33 * u + .015 * u * sn(t, T, sd * .1), f.z))
        P.foot_pitch[sd] = 0
    P.knee_pole = Vector((.12, -1, .1))
    P.lean = 5
    return P


def sit_idle_pose(R, t, T=7.0):
    P = sit_base(R, t, T)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    P.lean = 2.5 + 1.0 * sn(t, T / 3)
    P.side = 1.5 * sn(t, T, .2)
    P.twist = 2 * sn(t, T, .6)
    P.head = (-1 + 1.5 * sn(t, T / 2, .3), 2 * sn(t, T, .5), 7 * sn(t, T, .8))
    P.eye = (1.5 * sn(t, T / 2), 5 * sn(t, T / 3, .2))
    for sd in (1, -1):
        P.hand[sd] = Vector((sd * .12 * u, ro.y - .23 * u, .64 * u + .004 * u * sn(t, T / 2, sd * .1)))
        P.elbow_pole[sd] = Vector((sd * .35, .9, -.4))
    return P


def sit_type_pose(R, t, T=2.4):
    P = sit_base(R, t, T)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    P.lean = 11 + 1.5 * sn(t, T * 2)
    P.head = (8 + 2 * sn(t, T * 1.5, .1), 1.5 * sn(t, T * 3), 3 * sn(t, T * 4, .2))
    P.eye = (6 + 2 * sn(t, 1.1), 3 * sn(t, T * 2))
    for sd in (1, -1):
        # the wrists stay over the keys and tap: small fast movements, the two hands out of phase
        P.hand[sd] = Vector((sd * (.13 + .018 * sn(t, T, sd * .3)) * u, ro.y - (.55 + .015 * sn(t, T / 3, sd * .17)) * u, (.81 + .014 * max(0.0, sn(t, .31 + .04 * sd, sd * .2)) ) * u))
        P.elbow_pole[sd] = Vector((sd * .4, .9, -.35))
    return P


def sit_think_pose(R, t, T=7.0):
    P = sit_base(R, t, T)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    P.lean = 4
    P.twist = -3
    P.hand_head[-1] = Vector((-.035, -.085, -.075 + .003 * math.sin(2 * math.pi * t / T)))
    P.elbow_pole[-1] = Vector((-.4, .6, -.6))
    P.hand[1] = Vector((.13 * u, ro.y - .34 * u, .74 * u))
    P.elbow_pole[1] = Vector((.8, .4, -.3))
    P.head = (5 + 2 * sn(t, T), -6, -8 * sn(t, T, .25))
    P.eye = (-10, 14 * sn(t, T, .1))
    return P


def sit_talk_pose(R, t, T=4.0):
    P = sit_base(R, t, T)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    g = hands_front(R, t, T, 1.0, base=.97)
    P.lean = 3 + 1.2 * sn(t, 1.4)
    P.hand[1] = g[1]
    P.hand[-1] = Vector((-.15 * u, ro.y - .3 * u, .7 * u))
    P.elbow_pole[-1] = Vector((-.8, .4, -.3))
    P.head = (1 + 2 * math.sin(2 * math.pi * t / 1.3), 3 * sn(t, T, .1), 6 * sn(t, T, .4))
    return P


def sit_read_pose(R, t, T=8.0):
    P = sit_base(R, t, T)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    P.lean = 9
    P.head = (16 + 2 * sn(t, T / 2), 0, 3 * sn(t, T / 4))
    P.eye = (14, 12 * sn(t, 2.2) if False else 7 * sn(t, T / 3))
    for sd in (1, -1):
        P.hand[sd] = Vector((sd * .13 * u, ro.y - .36 * u, .98 * u))
        P.elbow_pole[sd] = Vector((sd * .8, .5, -.3))
    return P


def sit_phone_pose(R, t, T=6.0):
    P = sit_base(R, t, T)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    P.lean = 8
    P.head = (14, 2, 0)
    P.eye = (14, 0)
    P.hand[1] = Vector((.04 * u, ro.y - .32 * u, 1.0 * u))
    P.hand[-1] = Vector((-.2 * u, ro.y - .3 * u, .7 * u))
    P.elbow_pole[1] = Vector((.7, .5, -.3))
    P.elbow_pole[-1] = Vector((-.8, .4, -.3))
    return P


# ---- one-shots layered on the standing pose ---------------------------------------------------------------------------------------
def celebrate_pose(R, t, T=2.4):
    """arms up, a little bounce"""
    P = idle_pose(R, t * 1.6, 6.0)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    b = abs(math.sin(2 * math.pi * t / T * 2))
    P.root = Vector((0, 0, .02 * u * b))
    for sd in (1, -1):
        P.hand[sd] = Vector((sd * (.30 + .04 * math.sin(2 * math.pi * t / T * 2 + sd)) * u, ro.y - .08 * u, (1.78 + .04 * math.sin(2 * math.pi * t / T * 2 + sd)) * u))
        P.elbow_pole[sd] = Vector((sd * .8, .2, .1))
    P.head = (-8, 0, 0)
    P.lean = -3
    return P


def help_pose(R, t, T=3.0):
    """one arm raised, waving, a worried head: the agent needs help"""
    P = idle_pose(R, t, 6.0)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    w = math.sin(2 * math.pi * t / T * 3)
    P.hand[1] = Vector(((.20 + .06 * w) * u, ro.y - .10 * u, 1.80 * u))
    P.elbow_pole[1] = Vector((.9, .2, 0))
    P.head = (-4, 6 * sn(t, T), 3 * sn(t, T / 2))
    P.lean = -2
    return P


def wait_pose(R, t, T=7.0):
    """hands folded in front of the belt, shifting weight now and then"""
    P = idle_pose(R, t, 8.0)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    for sd in (1, -1):
        P.hand[sd] = Vector((sd * .05 * u, ro.y - .31 * u, .94 * u))
        P.elbow_pole[sd] = Vector((sd * .8, .6, -.4))
    P.head = (2, 0, 5 * sn(t, T))
    return P


def drink_pose(R, t, T=5.0):
    """a cup to the mouth and back"""
    P = idle_pose(R, t, 6.0)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    k = S2(min(1, max(0, t / 1.4))) * (1 - S2(min(1, max(0, (t - 3.2) / 1.4))))
    hold = Vector((-.16 * u, ro.y - .30 * u, 1.05 * u))
    P.hand[-1] = hold
    P.hand_head[-1] = Vector((-.03 * u, -.065, -.045))
    P.hh_w[-1] = k
    P.elbow_pole[-1] = Vector((-.7, .8, -.2))
    P.head = (-6 * k + 1, 0, 0)
    P.hand[1] = None
    return P


def carry_pose(R, t, T=6.0):
    """both hands holding a folder at the chest (used while walking, with the walk blended in)"""
    P = idle_pose(R, t, 6.0)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    for sd in (1, -1):
        P.hand[sd] = Vector((sd * .12 * u, ro.y - .25 * u, 1.17 * u))      # at the chest
        P.elbow_pole[sd] = Vector((sd * .8, .4, -.4))
    return P


def give_pose(R, t, T=3.0):
    """one arm stretched out handing something over"""
    P = idle_pose(R, t, 6.0)
    u = R.H / 1.8
    ro = R.rest["root"][0]
    k = S2(min(1, t / .6)) * (1 - S2(min(1, max(0, (t - 2.0) / .6))))
    P.hand[1] = Vector((.12 * u, ro.y - (.30 + .30 * k) * u, 1.04 * u))
    P.hand[-1] = Vector((-.12 * u, ro.y - .30 * u, 1.04 * u))
    P.elbow_pole[1] = Vector((.8, .4, -.4))
    P.elbow_pole[-1] = Vector((-.8, .4, -.4))
    P.lean = 4 + 4 * k
    return P


CLIPS = {
    # name: (pose function, duration seconds, loop)
    "idle": (idle_pose, 6.0, True),
    "look": (look_pose, 8.0, True),
    "walk": (lambda R, t: walk_pose(R, t / 1.0, 1.0), 1.0, True),
    "run": (lambda R, t: walk_pose(R, t / .68, 1.9), .68, True),
    "talk": (talk_stand_pose, 4.0, True),
    "think": (think_stand_pose, 6.0, True),
    "wait": (wait_pose, 8.0, True),
    "celebrate": (celebrate_pose, 2.4, True),
    "help": (help_pose, 3.0, True),
    "drink": (drink_pose, 5.0, False),
    "carry": (carry_pose, 6.0, True),
    "give": (give_pose, 3.0, False),
    "sit_idle": (sit_idle_pose, 7.0, True),
    "sit_type": (sit_type_pose, 2.4, True),
    "sit_think": (sit_think_pose, 7.0, True),
    "sit_talk": (sit_talk_pose, 4.0, True),
    "sit_read": (sit_read_pose, 8.0, True),
    "sit_phone": (sit_phone_pose, 6.0, True),
}


def blend_pose(A, B, w):
    """mix two Poses of the same clip (used to close loops)"""
    P = Pose()
    def mix(a, b):
        if a is None or b is None:
            return a if w < .5 else b
        if isinstance(a, (int, float)):
            return a + (b - a) * w
        if isinstance(a, tuple):
            return tuple(mix(x, y) for x, y in zip(a, b))
        if isinstance(a, dict):
            return {k: mix(a[k], b[k]) for k in a}
        return a.lerp(b, w)
    for k in vars(P):
        setattr(P, k, mix(getattr(A, k), getattr(B, k)))
    return P


def pose_at(R, name, t):
    fn, dur, loop = CLIPS[name]
    P = fn(R, t)
    if loop and name not in ("walk", "run"):           # close the loop: over the last quarter fade into the pose the clip starts with
        X = dur * .25
        if t > dur - X:
            w = S2(min(1.0, (t - (dur - X)) / X))
            P = blend_pose(P, fn(R, t - dur), w)
    return P


def build_actions(R, names=None):
    """key every clip (an Action each, with a fake user so the exporter keeps it). The armature has no action while it is posed."""
    made = {}
    R.arm.animation_data_create()
    R.arm.animation_data.action = None
    for name in (names or CLIPS):
        fn, dur, loop = CLIPS[name]
        R.driven = set()
        frames = {}
        n = int(round(dur * FPS))
        for f in range(n + 1):
            apply(R, pose_at(R, name, f / FPS))
            frames[f] = R.sample()
        made[name] = R.write_action(name, frames)
    R.reset()
    return made
