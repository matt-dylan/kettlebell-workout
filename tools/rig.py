"""Parametric figure rig for Swift Swing.

Replaces hand-typed joint coordinates with real kinematics:

  * anthropometric bone lengths derived from stature, so every limb is the same
    length in every keyframe -- no rubber arms, no rigidify() patch needed.
  * poses are authored as JOINT ANGLES / targets, not pixels.
  * 2-bone IK plants feet on the floor (or a box) and puts hands exactly on the
    bell handle, so nothing floats and nothing stretches.
  * each keyframe is built once in 3D author space and projected to BOTH views,
    so side and front can never disagree.

Author space: X = forward (way the figure faces), Y = up (0 = floor),
              Z = the figure's LEFT.
"""
import math

H = 118.0                 # stature in viewBox units
GROUND = 164.0            # floor line in the 220x180 viewBox (matches app.js)
HEAD_R = 9.0
KB_R = 13.0

A_ANKLE = 0.039 * H       # floor -> ankle
A_SHANK = 0.246 * H       # ankle -> knee
A_THIGH = 0.245 * H       # knee -> hip
A_TRUNK = 0.288 * H       # hip -> shoulder
A_HEAD = 0.174 * H        # shoulder -> crown
A_UARM = 0.186 * H        # shoulder -> elbow
A_FARM = 0.146 * H        # elbow -> wrist
A_FOOT = 0.152 * H        # ankle -> toe
SHO_HW = 15.0             # shoulder half-width
HIP_HW = 10.0             # hip half-width
GRIP = 17.0               # wrist -> bell centre, bell hanging from the hand

D2R = math.pi / 180.0


# --------------------------------------------------------------- vectors ----
def vadd(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def vsub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def vmul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def vdot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def vlen(a): return math.sqrt(vdot(a, a))


def vnorm(a):
    l = vlen(a)
    return (a[0] / l, a[1] / l, a[2] / l) if l > 1e-9 else (0.0, 0.0, 0.0)


def dirv(theta, phi):
    """Unit direction away from a joint.

    theta = angle away from straight DOWN (0 = hanging, 90 = horizontal,
            180 = straight up);  phi = azimuth, 0 = forward, +90 = figure's
            left, 180 = backward.
    """
    t, p = theta * D2R, phi * D2R
    return (math.sin(t) * math.cos(p), -math.cos(t), math.sin(t) * math.sin(p))


def upv(lean, lat=0.0):
    """Upward direction tilted `lean` deg forward, `lat` deg toward the left."""
    t, p = lean * D2R, lat * D2R
    return (math.sin(t) * math.cos(p), math.cos(t), math.sin(t) * math.sin(p))


# ------------------------------------------------------------------ IK ----
def ik2(root, target, l1, l2, pole):
    """Two-bone IK -> (middle joint, end joint).

    Bone lengths are never broken: an unreachable target is clamped to a straight
    limb aimed at the target. `pole` is the direction the middle joint bulges
    toward (knees forward, elbows back/down).
    """
    d = vsub(target, root)
    dist = vlen(d)
    u = vnorm(d) if dist > 1e-9 else (1.0, 0.0, 0.0)
    dmax, dmin = (l1 + l2) * 0.9995, abs(l1 - l2) + 1e-3
    dd = min(max(dist, dmin), dmax)
    w = vsub(pole, vmul(u, vdot(pole, u)))
    if vlen(w) < 1e-6:
        alt = (0.0, 0.0, 1.0) if abs(u[0]) < 0.9 else (1.0, 0.0, 0.0)
        w = vsub(alt, vmul(u, vdot(alt, u)))
    w = vnorm(w)
    a = (l1 * l1 - l2 * l2 + dd * dd) / (2 * dd)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    mid = vadd(vadd(root, vmul(u, a)), vmul(w, h))
    if dist > dmax:
        end = vadd(root, vmul(u, l1 + l2))
    elif dist < dmin:
        end = vadd(root, vmul(u, max(1e-3, l1 - l2)))
    else:
        end = target
    return mid, end


def chain(root, d1, l1, d2, l2):
    """Forward kinematics for a two-segment limb given both directions."""
    a = vadd(root, vmul(d1, l1))
    return a, vadd(a, vmul(d2, l2))


# ------------------------------------------------------------ projection ----
DEPTH_SIDE = 0.20      # oblique shear so near/far limbs separate in the side view
DEPTH_FRONT = 0.16


def proj_side(p, anchor=104.0):
    return (anchor + p[0] + DEPTH_SIDE * p[2], GROUND - p[1])


def proj_front(p, anchor=110.0):
    # the app mirrors the front view, so authoring +Z (figure's left) here lands
    # on the viewer's right -- correct anatomy for a figure facing us.
    return (anchor - p[2] - DEPTH_FRONT * p[0], GROUND - p[1])


# ---------------------------------------------------------------- pose ----
def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _v3(p, z=0.0):
    """Author points may be 2D (sagittal plane) or full 3D."""
    p = tuple(p)
    return p if len(p) == 3 else (p[0], p[1], z)


def frames_of(spec):
    """Solve one keyframe.  Returns {'side': frame, 'front': frame} in the exact
    flat-array shape app.js consumes (head, spine, armsF/B, legsF/B, kb).

    spec keys
      pelvis (x,y)     hip centre; x forward, y = height above the floor
      lean, lat        torso tilt (deg): forward and sideways
      feet   {'F':(x,y,z), 'B':...}   ankle targets (default: planted under hips)
      toes   {'F':(x,y,z), 'B':...}   toe targets (default: flat on the floor)
      bell   (x,y,z) bell centre, or None
      grips  {'F':(dx,dy,dz), 'B':...}  wrist offset from the bell centre
      free   {'F': wrist target | ('hang',phi) | ('dir',d1,d2), 'B': ...}
      poles  {'F':(x,y,z), 'B':...}   elbow-bulge direction (default back/down)
      head   deg        extra head tilt along the torso
    """
    pelvis = _v3(spec['pelvis'])
    px, py = pelvis[0], pelvis[1]
    lean = spec.get('lean', 0.0)
    lat = spec.get('lat', 0.0)
    u = upv(lean, lat)                                   # torso up
    L = vnorm(vsub((0, 0, 1), vmul(u, vdot(u, (0, 0, 1)))))   # shoulder/hip line
    F = vnorm(cross(u, L))                               # chest-facing direction

    sho_c = vadd(pelvis, vmul(u, A_TRUNK))
    hip_L, hip_R = vadd(pelvis, vmul(L, HIP_HW)), vsub(pelvis, vmul(L, HIP_HW))
    sho_L, sho_R = vadd(sho_c, vmul(L, SHO_HW)), vsub(sho_c, vmul(L, SHO_HW))
    head = vadd(sho_c, vmul(u, A_HEAD - HEAD_R + spec.get('head', 0.0)))
    if spec.get('headshift'):
        head = vadd(head, vmul(F, spec['headshift']))   # chin tuck / head back

    # ---- optional: place the bell from a straight-arm angle ----------------
    # Authoring "arms hang 16 deg behind vertical" is how a lift is actually
    # taught, and it guarantees the hand can reach the handle -- the bell can
    # never be parked somewhere the arm cannot get to.
    bell = _v3(spec['bell']) if spec.get('bell') is not None else None
    armang = spec.get('armang') or {}
    woff = _v3(spec['woff']) if spec.get('woff') is not None else (0.0, -GRIP, 0.0)
    if bell is not None and armang:
        two = 'F' in armang and 'B' in armang
        s0 = 'F' if 'F' in armang else 'B'
        th, ph = armang[s0]
        # two-hand hold: the bell sits on the midline, so swing it off the
        # shoulder centre; one-hand hold: off the working shoulder.
        sho0 = sho_c if two else (sho_L if s0 == 'F' else sho_R)
        reach = (A_UARM + A_FARM) * 0.97
        bell = vadd(vadd(sho0, vmul(dirv(th, ph), reach)), woff)

    J = {'head': head, 'sho': sho_c, 'pelvis': pelvis, 'L': L, 'F': F, 'u': u}

    # ---- legs: ankle planted, knee solved forward -------------------------
    feet = spec.get('feet') or {}
    toes = spec.get('toes') or {}
    legs = {}
    for side, hipj, sgn in (('F', hip_L, 1.0), ('B', hip_R, -1.0)):
        ank = feet.get(side)
        if ank is None:
            ank = (px + 2.0, A_ANKLE, sgn * 7.0)
        ank = _v3(ank)
        knee, ank_end = ik2(hipj, ank, A_THIGH, A_SHANK,
                            vnorm(vadd(vmul(F, 1.0), vmul(L, 0.10 * sgn))))
        if vlen(vsub(ank_end, ank)) > 1e-6:
            ank = ank_end          # unreachable: straighten toward it, never break bone
        toe = _v3(toes[side]) if side in toes else None
        if toe is None:
            drop = ank[1] / A_FOOT                        # level the foot on floor
            drop = min(0.95, max(0.0, drop))
            fd = vnorm(vadd(vmul(F, math.sqrt(1 - drop * drop)), (0, -drop, 0)))
            toe = vadd(ank, vmul(fd, A_FOOT))
        legs[side] = (hipj, knee, ank, tuple(toe))
    J['legs'] = legs

    # ---- arms -------------------------------------------------------------
    grips = spec.get('grips') or {}
    free = spec.get('free') or {}
    poles = spec.get('poles') or {}
    arms = {}
    for side, sho in (('F', sho_L), ('B', sho_R)):
        sgn = 1.0 if side == 'F' else -1.0
        if bell is not None and (side in grips or armang):
            g = _v3(grips[side]) if side in grips else vmul(woff, -1.0)
            target = vadd(bell, g)
            pole = _v3(poles[side]) if side in poles else vnorm(vadd(vmul(F, -0.75), (0, -0.55, 0)))
            mid, end = ik2(sho, target, A_UARM, A_FARM, pole)
        elif side in free:
            f = free[side]
            if f == 'hang' or (isinstance(f, tuple) and f and f[0] == 'hang'):
                phi = (f[1] if isinstance(f, tuple) and len(f) > 1 else 0.0) * sgn
                target = vadd(sho, vnorm(vadd(vmul(dirv(8, phi), (A_UARM + A_FARM) * 0.99),
                                              (0, -0.001, 0))))
                pole = poles.get(side) or (-1.0, 0, 0)
                mid, end = ik2(sho, target, A_UARM, A_FARM, pole)
            elif isinstance(f, tuple) and f and f[0] == 'dir':
                mid, end = chain(sho, dirv(*f[1]), A_UARM, dirv(*f[2]), A_FARM)
            else:
                target = _v3(f)
                pole = _v3(poles[side]) if side in poles else vnorm(vadd(vmul(F, -0.75), (0, -0.55, 0)))
                mid, end = ik2(sho, target, A_UARM, A_FARM, pole)
        else:                                            # default: hang
            target = vadd(sho, (0, -(A_UARM + A_FARM) * 0.99, 0))
            mid, end = ik2(sho, target, A_UARM, A_FARM, (-1.0, 0, 0))
        arms[side] = (sho, mid, end)
    J['arms'] = arms
    J['bell'] = bell
    return J


def _flat(pts, proj):
    out = []
    for p in pts:
        x, y = proj(p)
        out += [round(x, 1), round(y, 1)]
    return out


def emit(J, anchor_side=104.0, anchor_front=110.0):
    """Project a solved keyframe into both views, in app.js frame format."""
    def one(proj, side_anchor):
        f = {
            'head': [round(v, 1) for v in proj(J['head'])],
            'spine': [[round(v, 1) for v in proj(J['sho'])],
                      [round(v, 1) for v in proj(J['pelvis'])]],
            'armsF': _flat(J['arms']['F'], proj),
            'armsB': _flat(J['arms']['B'], proj),
            'legsF': _flat(J['legs']['F'], proj),
            'legsB': _flat(J['legs']['B'], proj),
        }
        if J['bell'] is not None:
            f['kb'] = [round(v, 1) for v in proj(J['bell'])]
        return f
    return {'side': one(lambda p: proj_side(p, anchor_side), anchor_side),
            'front': one(lambda p: proj_front(p, anchor_front), anchor_front)}


def build(spec, **kw):
    """Solve + project.  Returns (side_frame, front_frame)."""
    a = emit(frames_of(spec), **kw)
    return a['side'], a['front']
