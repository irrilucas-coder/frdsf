"""shot: camera, lenses, focus, framing and camera moves.

Cinematic defaults: 50 mm for characters (natural), 85-135 mm for product beauty (flatter, compressed, creamy
background), 24-35 mm for environments and energy; f/2.8-f/5.6 for gentle depth of field. Camera motion should
be motivated and eased (moves start and end softly), never linear robotic glides.
Coordinates: the camera usually sits on -Y looking +Y at the subject, Z up.
"""
import math
import bpy
from mathutils import Vector

from .core import empty, link, bounds, sec, fps
from . import motion as mo


def camera(name='camera', lens=50, location=(0, -6, 1.6), target=(0, 0, 0.8), focus=None, fstop=None, sensor=36,
           active=True, coll='Camera', shift=(0, 0), clip=(0.05, 500)):
    """Create a camera aimed at `target` (object or point; a Track To keeps it aimed while either moves).
    focus: object/point to keep sharp (depth of field on when fstop is set, e.g. fstop=2.8)."""
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = sensor
    cd.sensor_fit = 'HORIZONTAL'
    cd.clip_start, cd.clip_end = clip
    cd.shift_x, cd.shift_y = shift
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    link(ob, coll)
    ob.location = Vector(location)
    aim = None
    if target is not None:
        aim = target if isinstance(target, bpy.types.Object) else empty(name + '_alvo', target, 0.15, coll=coll)
        c = ob.constraints.new('TRACK_TO')
        c.target = aim
        c.track_axis = 'TRACK_NEGATIVE_Z'
        c.up_axis = 'UP_Y'
    ob['alvo'] = aim.name if aim else ''
    if fstop:
        dof(ob, focus if focus is not None else aim, fstop)
    if active:
        bpy.context.scene.camera = ob
    return ob


def target_of(cam):
    """The empty/object a camera aims at (animate it to pan/tilt the shot smoothly)."""
    n = cam.get('alvo')
    return bpy.data.objects.get(n) if n else None


def dof(cam, focus=None, fstop=2.8, blades=7):
    """Depth of field. focus: object/point (object = tracks automatically) or a float distance in metres."""
    d = cam.data.dof
    d.use_dof = True
    d.aperture_fstop = fstop
    d.aperture_blades = blades
    if isinstance(focus, bpy.types.Object):
        d.focus_object = focus
    elif isinstance(focus, (tuple, list, Vector)):
        d.focus_object = empty(cam.name + '_foco', focus, 0.1, coll='Camera')
    elif isinstance(focus, (int, float)):
        d.focus_distance = focus
    return d


def frame_objects(cam, objects, margin=1.15, direction=(0, -1, 0.25), lens=None):
    """Place the camera so `objects` fill the frame (margin > 1 leaves room), looking along `direction`.
    Use it to get a correct starting framing, then adjust by hand/with moves."""
    if lens:
        cam.data.lens = lens
    lo, hi, c, s = bounds(objects)
    r = s.length / 2 * margin
    sc = bpy.context.scene
    aspect = sc.render.resolution_x / sc.render.resolution_y
    fov_h = 2 * math.atan(cam.data.sensor_width / (2 * cam.data.lens))
    fov_v = 2 * math.atan(math.tan(fov_h / 2) / aspect)
    dist = r / math.sin(min(fov_h, fov_v) / 2)
    dvec = Vector(direction).normalized()
    cam.location = c + dvec * dist
    t = target_of(cam)
    if t:
        t.location = c
    return dist


def cut(frame, cam):
    """Edit inside one render: from `frame` on, `cam` is the active camera (timeline marker bound to the camera).
    Several cameras + cuts = a multi-shot sequence in one .blend."""
    m = bpy.context.scene.timeline_markers.new('corte_' + cam.name, frame=frame)
    m.camera = cam
    return m


# ------------------------------------------------------------------------------------------ moves
def dolly(cam, to, f0, f1, ease='inout', by=False):
    """Move the camera body from where it is (at f0) to `to` (absolute, or offset if by=True). Eased."""
    start = mo.value_at(cam, 'location', f0)
    end = start + Vector(to) if by else Vector(to)
    mo.move(cam, start, end, f0, f1, ease)
    return cam


def push_in(cam, f0, f1, amount=0.25, ease='inout'):
    """Slow push towards the target (emotion, emphasis). amount = fraction of the distance."""
    t = target_of(cam)
    aim = mo.value_at(t, 'location', f1) if t else Vector((0, 0, 0))
    start = mo.value_at(cam, 'location', f0)
    end = start.lerp(aim, amount)
    mo.move(cam, start, end, f0, f1, ease)
    return cam


def zoom(cam, lens_to, f0, f1, ease='inout'):
    """Change focal length (a zoom; feels different from a dolly: perspective stays, background compresses)."""
    l0 = mo.value_at(cam.data, 'lens', f0)
    mo.bake(cam.data, 'lens', lambda u: l0 + (lens_to - l0) * mo.E[ease](u), f0, f1)
    return cam


def dolly_zoom(cam, f0, f1, factor=1.6):
    """Vertigo: move in while zooming out (or vice versa) so the subject keeps its size and the world warps."""
    t = target_of(cam)
    aim = mo.value_at(t, 'location', f0) if t else Vector((0, 0, 0))
    p0 = mo.value_at(cam, 'location', f0)
    l0 = mo.value_at(cam.data, 'lens', f0)
    d0 = (p0 - aim).length

    def pos(u):
        d = d0 * (1 + (factor - 1) * mo.E['inout'](u))
        return aim + (p0 - aim).normalized() * d
    mo.bake_vec(cam, 'location', pos, f0, f1)
    mo.bake(cam.data, 'lens', lambda u: l0 * (1 + (factor - 1) * mo.E['inout'](u)), f0, f1)
    return cam


def orbit(cam, f0, f1, degrees=60, center=None, height=None, ease='inout'):
    """Arc around the target (product turntable feel, character reveal). Keeps distance, eases in/out."""
    t = target_of(cam)
    c = Vector(center) if center is not None else (mo.value_at(t, 'location', f0) if t else Vector((0, 0, 0)))
    c0 = mo.value_at(cam, 'location', f0)
    p = c0 - c
    r = math.hypot(p.x, p.y)
    a0 = math.atan2(p.y, p.x)
    z0 = c0.z
    z1 = height if height is not None else z0

    def pos(u):
        e = mo.E[ease](u)
        a = a0 + math.radians(degrees) * e
        return Vector((c.x + r * math.cos(a), c.y + r * math.sin(a), z0 + (z1 - z0) * e))
    mo.bake_vec(cam, 'location', pos, f0, f1)
    return cam


def crane(cam, f0, f1, up=1.5, ease='inout'):
    """Rise (or fall with up<0) while staying aimed: establishing shots, endings."""
    return dolly(cam, (0, 0, up), f0, f1, ease, by=True)


def handheld(cam, strength=1.0, speed=1.0, f0=None, f1=None):
    """Subtle organic camera shake via noise modifiers on rotation (documentary/energy). strength 1 = gentle."""
    cam.rotation_mode = 'XYZ'
    for i in range(3):
        mo.noise(cam, 'rotation_euler', index=i, strength=math.radians(0.35 * strength) * (1.0 if i != 1 else 0.5),
                 scale=22 / speed, f0=f0, f1=f1, seed=11 + i)
    for i in range(3):
        mo.noise(cam, 'location', index=i, strength=0.006 * strength, scale=30 / speed, f0=f0, f1=f1, seed=31 + i)
    return cam


def rack_focus(cam, a, b, f0, f1, ease='inout'):
    """Pull focus from object/point a to b between f0 and f1 (a moving focus empty)."""
    pa = a.matrix_world.translation.copy() if isinstance(a, bpy.types.Object) else Vector(a)
    pb = b.matrix_world.translation.copy() if isinstance(b, bpy.types.Object) else Vector(b)
    f = empty(cam.name + '_foco_rack', pa, 0.1, coll='Camera')
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = f
    mo.move(f, pa, pb, f0, f1, ease)
    return f


def look(cam, point, f0, f1, ease='inout'):
    """Pan/tilt: move what the camera aims at from where it is to `point`."""
    t = target_of(cam)
    if not t:
        raise RuntimeError('a câmera não tem alvo (crie com target=)')
    mo.move(t, mo.value_at(t, 'location', f0), Vector(point), f0, f1, ease)
    return t


def shutter(fps_value=None, shutter=0.55):
    """Motion blur from the brief: 30 fps with shutter 0.55 (a bit more than 180 degrees = 0.5)."""
    sc = bpy.context.scene
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = shutter
    return sc
