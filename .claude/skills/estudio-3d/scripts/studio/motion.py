"""motion: animation as code, with the 12 principles built in.

Two ways to animate, both deterministic (same script = same film):
  1. key()/keys(): hand-placed keys with Bezier "slow in / slow out" (acting, holds, poses).
  2. bake(fn): any pure function of time sampled every frame (springs, overshoot, physics-like arcs, procedural
     motion graphics). Think "update(t) is pure": no randomness that changes between runs.
Principle helpers: anticipate (wind-up before the action), spring_to (overshoot + settle), squash (volume-keeping
squash & stretch), hop/drop (arcs + timing), delay/follow (follow-through and overlapping action, e.g. eyes lead
and the body follows 4 frames later), noise (organic life), breathe (idle), on_twos (stop-motion stepping).
Times are FRAMES. Use core.sec(1.5) to convert seconds to frames.
"""
import math
import bpy
from mathutils import Vector

try:
    from bpy_extras import anim_utils as _au
except Exception:  # pragma: no cover
    _au = None


# ------------------------------------------------------------------------------------------ easing
def _back_out(u, s=1.70158):
    u -= 1
    return u * u * ((s + 1) * u + s) + 1


def _back_in(u, s=1.70158):
    return u * u * ((s + 1) * u - s)


def _elastic_out(u):
    if u in (0, 1):
        return u
    return 2 ** (-10 * u) * math.sin((u * 10 - 0.75) * (2 * math.pi) / 3) + 1


def _bounce_out(u):
    n, d = 7.5625, 2.75
    if u < 1 / d:
        return n * u * u
    if u < 2 / d:
        u -= 1.5 / d
        return n * u * u + 0.75
    if u < 2.5 / d:
        u -= 2.25 / d
        return n * u * u + 0.9375
    u -= 2.625 / d
    return n * u * u + 0.984375


E = {
    'linear': lambda u: u,
    'in': lambda u: u ** 3,
    'out': lambda u: 1 - (1 - u) ** 3,
    'inout': lambda u: 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2,
    'sine': lambda u: -(math.cos(math.pi * u) - 1) / 2,
    'smooth': lambda u: u * u * (3 - 2 * u),
    'expo_out': lambda u: 1 if u >= 1 else 1 - 2 ** (-10 * u),
    'expo_inout': lambda u: 0 if u <= 0 else 1 if u >= 1 else (2 ** (20 * u - 10) / 2 if u < 0.5 else (2 - 2 ** (-20 * u + 10)) / 2),
    'back_out': _back_out,      # overshoots the target, comes back (pop-ins, snappy arrivals)
    'back_in': _back_in,        # pulls back first (anticipation built into the curve)
    'back_inout': lambda u: (_back_in(u * 2, 2.59) / 2) if u < 0.5 else (_back_out(u * 2 - 1, 2.59) / 2 + 0.5),
    'elastic_out': _elastic_out,
    'bounce_out': _bounce_out,
}


def spring(u_seconds, freq=2.2, damping=0.35):
    """Damped spring step response 0 -> 1 with overshoot. u_seconds = time since release in seconds.
    freq (Hz) = how fast it wobbles, damping 0.2 (jelly) .. 0.6 (firm) .. 1 (no overshoot)."""
    w = 2 * math.pi * freq
    z = min(damping, 0.999)
    wd = w * math.sqrt(1 - z * z)
    t = max(0.0, u_seconds)
    return 1 - math.exp(-z * w * t) * (math.cos(wd * t) + z * w / wd * math.sin(wd * t))


def _fps():
    sc = bpy.context.scene
    return sc.render.fps / sc.render.fps_base


# ------------------------------------------------------------------------------------------ fcurves
def _path(owner, prop):
    idd = owner.id_data
    return prop if owner == idd else owner.path_from_id(prop)


def fcurves(id_data):
    """All F-curves animating an ID (object, camera data, material node tree...), Blender 4.4+ layered actions
    and older flat actions alike."""
    ad = id_data.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    if _au and hasattr(act, 'layers'):
        cb = _au.action_get_channelbag_for_slot(act, ad.action_slot)
        return list(cb.fcurves) if cb else []
    return list(act.fcurves)


def fcurve(owner, prop, index=0, create_at=None):
    """The F-curve for owner.prop[index]; created (by keying the current value at create_at) when missing."""
    path = _path(owner, prop)
    for fc in fcurves(owner.id_data):
        if fc.data_path == path and fc.array_index == index:
            return fc
    if create_at is None:
        return None
    owner.keyframe_insert(prop, index=index if _is_array(owner, prop) else -1, frame=create_at)
    for fc in fcurves(owner.id_data):
        if fc.data_path == path and fc.array_index == index:
            return fc
    return None


def _is_array(owner, prop):
    v = getattr(owner, prop)
    return hasattr(v, '__len__') and not isinstance(v, str)


def value_at(owner, prop, frame, index=None):
    """The ANIMATED value of owner.prop at `frame` (evaluates its F-curves; the plain value when not animated).
    Always build a new move from value_at(...) of its first frame: after a bake the property itself still holds
    the bake's first value, so chaining moves from ob.location would jump back."""
    cur = getattr(owner, prop)
    if _is_array(owner, prop):
        out = list(cur)
        for i in range(len(out)):
            fc = fcurve(owner, prop, i)
            if fc:
                out[i] = fc.evaluate(frame)
        return out[index] if index is not None else Vector(out)
    fc = fcurve(owner, prop, 0)
    return fc.evaluate(frame) if fc else cur


def _set(owner, prop, value, index=None):
    if index is None or index < 0:
        if _is_array(owner, prop) and not hasattr(value, '__len__'):
            value = [value] * len(getattr(owner, prop))
        setattr(owner, prop, value)
    else:
        arr = getattr(owner, prop)
        arr[index] = value


def _interp(fc, f0, f1, interp, easing=None, handles=None):
    for kp in fc.keyframe_points:
        if f0 - 1e-3 <= kp.co.x <= f1 + 1e-3:
            kp.interpolation = interp
            if easing:
                kp.easing = easing
            if handles:
                kp.handle_left_type = kp.handle_right_type = handles
    fc.update()


# ------------------------------------------------------------------------------------------ keys
def key(owner, prop, frame, value=None, index=None, interp='BEZIER', handles='AUTO_CLAMPED', easing=None):
    """Key owner.prop at frame (optionally setting value first). Bezier + auto-clamped = slow in/slow out and no
    overshoot between holds (the default animator curve). interp: BEZIER | LINEAR | CONSTANT | BACK | ELASTIC |
    BOUNCE | SINE | CUBIC | EXPO (with easing EASE_IN/EASE_OUT/EASE_IN_OUT)."""
    if value is None:
        value = value_at(owner, prop, frame, index)
    _set(owner, prop, value, index)
    owner.keyframe_insert(prop, index=-1 if index is None else index, frame=frame)
    n = len(getattr(owner, prop)) if _is_array(owner, prop) else 1
    for i in (range(n) if index is None else [index]):
        fc = fcurve(owner, prop, i if n > 1 else 0)
        if fc:
            _interp(fc, frame, frame, interp, easing, handles if interp == 'BEZIER' else None)
    return owner


def keys(owner, prop, pairs, index=None, interp='BEZIER', handles='AUTO_CLAMPED', easing=None):
    """keys(obj, 'location', [(1, (0,0,0)), (24, (2,0,0)), (40, (2,0,1))]). Values in the property's units
    (rotation_euler in RADIANS: use rot() or math.radians)."""
    for f, v in pairs:
        key(owner, prop, f, v, index, interp, handles, easing)
    return owner


def rot(*deg):
    """Degrees -> radians tuple for rotation keys: rot(0, 0, 90)."""
    return tuple(math.radians(d) for d in deg)


def hold(owner, prop, frame, index=None):
    """Key the animated value at `frame` again (a hold: the pose stays still between two keys)."""
    return key(owner, prop, frame, None, index)


def bake(owner, prop, fn, f0, f1, index=None, step=1, interp='LINEAR', by_frame=False):
    """Sample fn every `step` frames from f0 to f1 and key it. fn(u) gets u in 0..1 (or the frame number when
    by_frame=True) and returns a float (or a vector for array props when index is None)."""
    f0, f1 = int(f0), int(f1)
    span = max(1, f1 - f0)
    arr = _is_array(owner, prop)
    n = len(getattr(owner, prop)) if arr else 1
    comps = range(n) if (arr and index is None) else [index if arr else 0]
    curves = {}
    frame = f0
    while True:
        u = frame if by_frame else (frame - f0) / span
        v = fn(u)
        for i in comps:
            val = v[i] if (arr and index is None) else v
            if i not in curves:
                _set(owner, prop, val, i if arr else None)
                owner.keyframe_insert(prop, index=i if arr else -1, frame=frame)
                curves[i] = fcurve(owner, prop, i)
            else:
                curves[i].keyframe_points.insert(frame, float(val), options={'FAST'})  # NOT 'REPLACE' (= only existing keys)
        if frame >= f1:
            break
        frame = min(f1, frame + step)
    for fc in curves.values():
        _interp(fc, f0, f1, 'CONSTANT' if step > 1 and interp == 'LINEAR' else interp)
    return owner


def bake_vec(owner, prop, fn, f0, f1, step=1, interp='LINEAR'):
    return bake(owner, prop, fn, f0, f1, None, step, interp)


def move(ob, start, end, f0, f1, ease='inout', prop='location'):
    """Eased move of a vector property from start to end (location by default)."""
    a, b = Vector(start), Vector(end)
    return bake(ob, prop, lambda u: a.lerp(b, E[ease](u)), f0, f1)


def tween(owner, prop, a, b, f0, f1, ease='inout', index=None):
    """Eased change from a to b: a number (or one component with index), or a whole vector/colour, e.g.
    tween(lamp.data, 'color', st.rgb('#ffffff'), st.rgb('#2fd27a'), f0, f1) (extra alpha is dropped for RGB props)."""
    if hasattr(a, '__len__') or hasattr(b, '__len__'):
        n = len(getattr(owner, prop)) if (index is None and _is_array(owner, prop)) else None
        A, B = list(a)[:n], list(b)[:n]
        return bake(owner, prop, lambda u: [x + (y - x) * E[ease](u) for x, y in zip(A, B)], f0, f1, index)
    return bake(owner, prop, lambda u: a + (b - a) * E[ease](u), f0, f1, index)


# ------------------------------------------------------------------------------------------ principles
def spring_to(owner, prop, start, end, f0, frames=36, freq=2.2, damping=0.35, index=None):
    """Snap from start to end with overshoot and settle (arrivals, heads turning, things landing on a mark)."""
    fps = _fps()
    if hasattr(start, '__len__'):
        a, b = Vector(start), Vector(end)
        return bake(owner, prop, lambda fr: a.lerp(b, spring((fr - f0) / fps, freq, damping)), f0, f0 + frames,
                    by_frame=True)
    return bake(owner, prop, lambda fr: start + (end - start) * spring((fr - f0) / fps, freq, damping), f0,
                f0 + frames, index, by_frame=True)


def anticipate(owner, prop, start, end, f0, f1, amount=0.15, wind=0.3, ease='inout', index=None):
    """Wind up in the opposite direction before the move (amount = fraction of the move, wind = share of the time
    spent winding up). Then the action overshoots slightly and settles. The most readable motion there is."""
    def curve(u):
        if u < wind:
            return -amount * E['sine'](u / wind)
        v = (u - wind) / (1 - wind)
        return -amount + (1 + amount) * E['back_out'](v) if v < 1 else 1.0
    if hasattr(start, '__len__'):
        a, b = Vector(start), Vector(end)
        return bake(owner, prop, lambda u: a + (b - a) * curve(u), f0, f1)
    return bake(owner, prop, lambda u: start + (end - start) * curve(u), f0, f1, index)


def squash(ob, frame, amount=0.3, axis=2, attack=3, recover=10, base=None):
    """Volume-preserving squash on impact at `frame`, then a stretch overshoot and settle (rubber, clay, plush).
    The object's ORIGIN is the pivot: put it at the contact point (core.origin_to(ob, 'BOUNDS_BOTTOM'))."""
    s0 = Vector(base) if base is not None else value_at(ob, 'scale', frame - attack)
    fps = _fps()

    def k(fr):
        t = fr - frame
        if t < 0:
            v = 1 - amount * E['in']((t + attack) / attack) if t > -attack else 1
            v = max(v, 1 - amount)
        else:
            v = 1 - amount * (1 - spring(t / fps, freq=3.0, damping=0.3))
        return v

    def scale(fr):
        a = k(fr)
        side = 1 / math.sqrt(max(a, 1e-3))
        out = [s0.x * side, s0.y * side, s0.z * side]
        out[axis] = s0[axis] * a
        return Vector(out)
    return bake(ob, 'scale', scale, frame - attack, frame + recover, by_frame=True)


def stretch(ob, f0, f1, amount=0.2, axis=2, base=None):
    """Stretch along the motion while moving fast (in-air, whips), back to rest at the ends."""
    s0 = Vector(base) if base is not None else value_at(ob, 'scale', f0)

    def scale(u):
        a = 1 + amount * math.sin(math.pi * u)
        side = 1 / math.sqrt(a)
        out = [s0.x * side, s0.y * side, s0.z * side]
        out[axis] = s0[axis] * a
        return Vector(out)
    return bake(ob, 'scale', scale, f0, f1)


def hop(ob, f0, f1, to=None, height=0.6, squash_amount=0.25, anticipation=6):
    """A jump on an arc from the current location to `to` (or in place): crouch (anticipation), stretch on the
    way up, squash on landing. Origin must be at the feet."""
    p0 = value_at(ob, 'location', f0)
    p1 = Vector(to) if to is not None else p0.copy()
    s0 = value_at(ob, 'scale', f0)
    air0 = f0 + anticipation

    def pos(fr):
        if fr <= air0:
            return p0
        u = (fr - air0) / max(1, f1 - air0)
        p = p0.lerp(p1, E['smooth'](u))
        p.z += 4 * height * u * (1 - u)
        return p
    bake(ob, 'location', pos, f0, f1, by_frame=True)
    squash(ob, air0, squash_amount * 0.8, attack=anticipation, recover=0, base=s0)
    stretch(ob, air0, f1, squash_amount * 0.7, base=s0)
    squash(ob, f1, squash_amount, attack=2, recover=12, base=s0)
    return ob


def drop(ob, f0, from_z, to_z=0.0, bounces=3, restitution=0.45, squash_amount=0.25):
    """Fall under gravity and bounce `bounces` times (real timing: g = 9.81 m/s^2), squashing on each contact."""
    fps = _fps()
    g = 9.81
    h = from_z - to_z
    t_fall = math.sqrt(2 * h / g)
    v = g * t_fall
    events = [(0.0, t_fall, 'fall')]
    t = t_fall
    for i in range(bounces):
        v *= restitution
        dur = 2 * v / g
        events.append((t, t + dur, v))
        t += dur
    p = value_at(ob, 'location', f0)
    x, y = p.x, p.y

    def z(fr):
        tt = (fr - f0) / fps
        for (a, b, kind) in events:
            if a <= tt <= b:
                if kind == 'fall':
                    return Vector((x, y, from_z - 0.5 * g * tt * tt))
                s = tt - a
                return Vector((x, y, to_z + kind * s - 0.5 * g * s * s))
        return Vector((x, y, to_z))
    end = f0 + int(math.ceil(t * fps)) + 1
    s0 = value_at(ob, 'scale', f0)
    bake(ob, 'location', z, f0, end, by_frame=True)
    for i, (a, b, kind) in enumerate(events):
        amt = squash_amount * (restitution ** i)
        if amt > 0.03:
            squash(ob, f0 + int(round(b * fps)), amt, attack=2, recover=8, base=s0)
    return end


def pop_in(ob, frame, frames=10, overshoot=True, from_scale=0.0):
    """Appear with a springy scale-up (motion graphics, icons, labels). Hidden before `frame`."""
    s1 = value_at(ob, 'scale', frame)
    fps = _fps()
    visible(ob, frame)
    if overshoot:
        bake(ob, 'scale', lambda fr: s1 * (from_scale + (1 - from_scale) * spring((fr - frame) / fps, 2.4, 0.4)),
             frame, frame + frames * 2, by_frame=True)
    else:
        bake(ob, 'scale', lambda u: s1 * (from_scale + (1 - from_scale) * E['out'](u)), frame, frame + frames)
    return ob


def pop_out(ob, frame, frames=8):
    s1 = value_at(ob, 'scale', frame)
    bake(ob, 'scale', lambda u: s1 * (1 - E['back_in'](u)) if u < 1 else s1 * 0.0, frame, frame + frames)
    visible(ob, frame + frames, False)
    return ob


def visible(ob, frame, on=True):
    """Show (or hide) an object from `frame` on (stepped keys on render + viewport visibility)."""
    for prop in ('hide_render', 'hide_viewport'):
        setattr(ob, prop, on)
        ob.keyframe_insert(prop, frame=frame - 1)
        setattr(ob, prop, not on)
        ob.keyframe_insert(prop, frame=frame)
        fc = fcurve(ob, prop, 0)
        if fc:
            _interp(fc, -1e9, 1e9, 'CONSTANT')
    return ob


def delay(src, dst, prop, frames=4, scale=1.0, index=None, offset=None):
    """Follow-through / overlapping action: dst copies src's animation on `prop`, `frames` later, scaled.
    The brief's rule "eyes first, body 4 frames later" is delay(eyes_target, body_pivot, ..., 4)."""
    sc = bpy.context.scene
    f0, f1 = sc.frame_start, sc.frame_end
    base = getattr(dst, prop)
    base = Vector(base) if _is_array(dst, prop) else base

    def sample(fr):
        sc.frame_set(int(fr))
        return getattr(src, prop)
    vals = {}
    for fr in range(f0 - frames, f1 + 1):
        v = sample(max(f0, fr))
        vals[fr + frames] = Vector(v) if _is_array(src, prop) else v
    rest = vals[f0]
    sc.frame_set(f0)

    def fn(fr):
        v = vals.get(fr, rest)
        d = (v - rest) * scale
        return base + d if offset is None else base + d + Vector(offset)
    return bake(dst, prop, fn, f0, f1, index, by_frame=True)


def noise(owner, prop, index=0, strength=0.05, scale=20.0, f0=None, f1=None, seed=1, blend=6):
    """Organic random drift (handheld camera, idle sway, floating, flicker) as an F-curve Noise modifier.
    Deterministic for a given seed. strength in the property's units (radians for rotations)."""
    sc = bpy.context.scene
    fc = fcurve(owner, prop, index, create_at=sc.frame_start)
    m = fc.modifiers.new('NOISE')
    m.strength = strength * 2
    m.scale = scale
    m.phase = seed * 13.37
    m.blend_type = 'ADD'
    if f0 is not None or f1 is not None:
        m.use_restricted_range = True
        m.frame_start = f0 if f0 is not None else sc.frame_start
        m.frame_end = f1 if f1 is not None else sc.frame_end
        m.blend_in = m.blend_out = blend
    return m


def breathe(ob, f0=None, f1=None, amount=0.02, period=3.2, axis=2):
    """Idle life: a slow volume-keeping scale pulse (characters must never be perfectly still)."""
    sc = bpy.context.scene
    f0 = sc.frame_start if f0 is None else f0
    f1 = sc.frame_end if f1 is None else f1
    s0 = value_at(ob, 'scale', f0)
    fps = _fps()

    def sc_(fr):
        a = 1 + amount * math.sin(2 * math.pi * (fr - f0) / (period * fps))
        side = 1 / math.sqrt(a)
        out = [s0.x * side, s0.y * side, s0.z * side]
        out[axis] = s0[axis] * a
        return Vector(out)
    return bake(ob, 'scale', sc_, f0, f1, by_frame=True)


def turntable(ob, f0, f1, degrees=360, ease='linear', axis=2):
    r0 = value_at(ob, 'rotation_euler', f0, axis)
    return bake(ob, 'rotation_euler', lambda u: r0 + math.radians(degrees) * E[ease](u), f0, f1, axis)


def follow_path(ob, points, f0, f1, ease='inout', bank=False):
    """Move along a smooth path through points (Catmull-Rom), eased, facing the direction of travel."""
    P = [Vector(p) for p in points]

    def cr(u):
        n = len(P) - 1
        x = min(n - 1e-6, max(0.0, u * n))
        i = int(x)
        t = x - i
        p0, p1, p2, p3 = P[max(0, i - 1)], P[i], P[min(n, i + 1)], P[min(n, i + 2)]
        return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)
    bake(ob, 'location', lambda u: cr(E[ease](u)), f0, f1)

    def heading(u):
        a, b = cr(E[ease](max(0, u - 0.01))), cr(E[ease](min(1, u + 0.01)))
        d = b - a
        return math.atan2(d.y, d.x) - math.pi / 2
    bake(ob, 'rotation_euler', heading, f0, f1, 2)
    return ob


def stagger(objects, fn, f0, step=3):
    """Run fn(obj, frame) for each object, `step` frames apart (cascades of pops, letters, cards)."""
    for i, o in enumerate(objects):
        fn(o, f0 + i * step)
    return objects


def on_twos(id_datas=None, step=2):
    """Stop-motion/clay look: every animation holds each pose for `step` frames (Stepped modifier).
    Apply to the animated objects (camera usually stays smooth)."""
    if id_datas is None:
        id_datas = [o for o in bpy.context.scene.objects if o.type != 'CAMERA']
    for idd in id_datas:
        for fc in fcurves(idd):
            if not any(m.type == 'STEPPED' for m in fc.modifiers):
                m = fc.modifiers.new('STEPPED')
                m.frame_step = step
    return id_datas


def shape_key(ob, name, frame, value, interp='BEZIER'):
    """Key a shape key's value (mouth shapes, blinks on a mesh, morphs)."""
    kb = ob.data.shape_keys.key_blocks[name]
    return key(kb, 'value', frame, value, None, interp)
