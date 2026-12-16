"""core: scene, units, colour, collections, objects, modifiers, saving. Blender 4.2+ (tested on 5.3).

Everything is built from code: a scene script is the source of truth, the .blend is a build product.
Colours are hex strings ('#ff6b4a') in sRGB, converted to linear for Blender, so values match a design palette.
"""
import math
import os
import json

import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

STATE = {'seed': 7}


# ----------------------------------------------------------------------------------------------- colour
def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb(color, alpha=1.0):
    """'#ff6b4a' | (r, g, b) in 0..1 sRGB | (r, g, b, a) -> linear RGBA tuple for Blender."""
    if isinstance(color, str):
        h = color.lstrip('#')
        if len(h) == 3:
            h = ''.join(ch * 2 for ch in h)
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
        a = int(h[6:8], 16) / 255 if len(h) == 8 else alpha
        return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), a)
    c = tuple(color)
    if len(c) == 3:
        c = c + (alpha,)
    return (srgb_to_linear(c[0]), srgb_to_linear(c[1]), srgb_to_linear(c[2]), c[3])


def kelvin(k):
    """Colour temperature (1000-40000 K) -> linear RGB tuple (Tanner Helland fit). 2700 tungsten, 5600 daylight,
    6500 overcast, 8000+ blue sky / cool rim."""
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = [max(0, min(255, v)) / 255 for v in (r, g, b)]
    return tuple(srgb_to_linear(v) for v in c)


def mix(a, b, t):
    return a + (b - a) * t


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


# ----------------------------------------------------------------------------------------------- scene
def new_scene(fps=30, seconds=None, frames=None, resolution=(1920, 1080), start=1, units='METRIC',
              view='AgX', look='AgX - Medium High Contrast', exposure=0.0, seed=7, keep=False):
    """Start from an empty scene (removes the default cube, light and camera).
    seconds or frames sets the length; frame range is start..start+frames-1. Returns the scene."""
    STATE['seed'] = seed
    if not keep:
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        pools = [bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.curves,
                 bpy.data.images, bpy.data.actions, bpy.data.particles]
        if hasattr(bpy.data, 'hair_curves'):
            pools.append(bpy.data.hair_curves)
        for pool in pools:
            for d in list(pool):
                if d.users == 0:
                    pool.remove(d)
    sc = bpy.context.scene
    sc.render.fps = int(round(fps))
    sc.render.fps_base = sc.render.fps / fps if fps else 1
    n = frames if frames else int(round((seconds or 5) * fps))
    sc.frame_start, sc.frame_end = start, start + n - 1
    sc.frame_set(start)
    sc.render.resolution_x, sc.render.resolution_y = resolution
    sc.render.resolution_percentage = 100
    sc.render.pixel_aspect_x = sc.render.pixel_aspect_y = 1
    sc.unit_settings.system = units
    sc.unit_settings.scale_length = 1.0
    color_management(view, look, exposure)
    sc['estudio'] = json.dumps({'fps': fps, 'frames': n, 'start': start})
    if 'estudio_cues' in sc:
        del sc['estudio_cues']
    sc.timeline_markers.clear()
    return sc


def color_management(view='AgX', look='AgX - Medium High Contrast', exposure=0.0, gamma=1.0):
    """AgX (default, filmic highlight roll-off) | 'Khronos PBR Neutral' (product colours exactly as designed) |
    'Standard' (flat graphics, logos). Looks for AgX: 'AgX - Base Contrast', 'AgX - Medium High Contrast',
    'AgX - Punchy', 'AgX - High Contrast', 'AgX - Medium Low Contrast', 'AgX - Low Contrast', 'None'."""
    vs = bpy.context.scene.view_settings
    bpy.context.scene.display_settings.display_device = 'sRGB'
    vs.view_transform = view
    try:
        vs.look = look if view == 'AgX' else 'None'
    except TypeError:
        vs.look = 'None'
    vs.exposure = exposure
    vs.gamma = gamma


def frames():
    sc = bpy.context.scene
    return sc.frame_start, sc.frame_end


def fps():
    sc = bpy.context.scene
    return sc.render.fps / sc.render.fps_base


def sec(s):
    """seconds -> frame number (scene start + s * fps). Write timing in seconds, key in frames."""
    return bpy.context.scene.frame_start + int(round(s * fps()))


def collection(name, parent=None):
    """Get or create a collection (organise: 'Cenario', 'Personagem', 'Luzes', 'Camera')."""
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def link(ob, coll=None):
    coll = coll if coll is not None else bpy.context.scene.collection
    if isinstance(coll, str):
        coll = collection(coll)
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    coll.objects.link(ob)
    return ob


def place(ob, location=None, rotation=None, scale=None, parent=None, coll=None):
    """location (m), rotation in DEGREES (x, y, z), scale (float or 3-tuple)."""
    if location is not None:
        ob.location = Vector(location)
    if rotation is not None:
        ob.rotation_euler = Euler([math.radians(a) for a in rotation])
    if scale is not None:
        ob.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    if parent is not None:
        ob.parent = parent
    if coll is not None:
        link(ob, coll)
    return ob


def empty(name, location=(0, 0, 0), size=0.2, kind='PLAIN_AXES', parent=None, coll=None):
    """Empty: pivots, look-at targets, focus points, rig roots. Animate empties, parent geometry to them."""
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = kind
    ob.empty_display_size = size
    bpy.context.scene.collection.objects.link(ob)
    if coll:
        link(ob, coll)
    ob.location = Vector(location)
    if parent:
        ob.parent = parent
    return ob


def mesh_object(name, bm_or_mesh, coll=None, smooth=True):
    if isinstance(bm_or_mesh, bmesh.types.BMesh):
        me = bpy.data.meshes.new(name)
        bm_or_mesh.to_mesh(me)
        bm_or_mesh.free()
    else:
        me = bm_or_mesh
    ob = bpy.data.objects.new(name, me)
    (bpy.context.scene.collection).objects.link(ob)
    if coll:
        link(ob, coll)
    if smooth:
        shade_smooth(ob)
    return ob


def shade_smooth(ob, smooth=True):
    if ob.type == 'MESH':
        for p in ob.data.polygons:
            p.use_smooth = smooth
    return ob


def apply_transform(ob, location=False, rotation=True, scale=True):
    with bpy.context.temp_override(selected_editable_objects=[ob], active_object=ob, object=ob):
        bpy.ops.object.transform_apply(location=location, rotation=rotation, scale=scale)
    return ob


def origin_to(ob, where='BOUNDS_BOTTOM'):
    """Move the origin without moving the mesh: 'BOUNDS_BOTTOM' (stand on the floor, squash from the feet),
    'BOUNDS_CENTER', 'GEOMETRY'. Squash & stretch and rotations pivot on the origin, so set it on purpose."""
    me = ob.data
    vs = [v.co for v in me.vertices]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    c = (lo + hi) / 2
    if where == 'BOUNDS_BOTTOM':
        pivot = Vector((c.x, c.y, lo.z))
    elif where == 'BOUNDS_TOP':
        pivot = Vector((c.x, c.y, hi.z))
    else:
        pivot = c
    me.transform(Matrix.Translation(-pivot))
    ob.location = ob.matrix_world @ pivot if ob.parent is None else ob.location + pivot
    return ob


def bounds(ob_or_list):
    """World-space bounding box (min, max, center, size) of one or several objects (evaluated, with modifiers)."""
    obs = ob_or_list if isinstance(ob_or_list, (list, tuple)) else [ob_or_list]
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for ob in obs:
        e = ob.evaluated_get(dg)
        pts += [e.matrix_world @ Vector(c) for c in e.bound_box]
        for ch in ob.children_recursive:
            if ch.type in {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META', 'CURVES'}:
                ee = ch.evaluated_get(dg)
                pts += [ee.matrix_world @ Vector(c) for c in ee.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi, (lo + hi) / 2, hi - lo


# ----------------------------------------------------------------------------------------------- modifiers
def bevel(ob, width=0.02, segments=4, angle=30, harden=True, profile=0.5):
    """Rounded edges catch highlights: the single biggest step from 'CG' to 'product'. Nothing real has razor edges."""
    m = ob.modifiers.new('Bevel', 'BEVEL')
    m.width, m.segments, m.profile = width, segments, profile
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    m.harden_normals = harden
    m.use_clamp_overlap = True
    shade_smooth(ob)
    return m


def subsurf(ob, levels=2, render_levels=None):
    m = ob.modifiers.new('Subdivision', 'SUBSURF')
    m.levels = levels
    m.render_levels = render_levels if render_levels is not None else levels
    shade_smooth(ob)
    return m


def solidify(ob, thickness=0.01, offset=-1):
    m = ob.modifiers.new('Solidify', 'SOLIDIFY')
    m.thickness, m.offset = thickness, offset
    return m


def displace(ob, strength=0.05, scale=1.5, detail=2, kind='CLOUDS', coords='LOCAL'):
    """Organic lumpiness (clay, rocks, terrain). Needs enough subdivision underneath."""
    tex = bpy.data.textures.new(ob.name + '_disp', kind)
    if hasattr(tex, 'noise_scale'):
        tex.noise_scale = scale
    if hasattr(tex, 'noise_depth'):
        tex.noise_depth = detail
    m = ob.modifiers.new('Displace', 'DISPLACE')
    m.texture, m.strength, m.texture_coords = tex, strength, coords
    return m


def array(ob, count=3, offset=(1.1, 0, 0), relative=True):
    m = ob.modifiers.new('Array', 'ARRAY')
    m.count = count
    if relative:
        m.use_relative_offset, m.relative_offset_displace = True, offset
    else:
        m.use_relative_offset, m.use_constant_offset, m.constant_offset_displace = False, True, offset
    return m


def boolean(ob, cutter, op='DIFFERENCE', hide=True):
    m = ob.modifiers.new('Bool', 'BOOLEAN')
    m.object, m.operation, m.solver = cutter, op, 'EXACT'
    if hide:
        cutter.hide_render = True
        cutter.display_type = 'WIRE'
    return m


def apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return ob


# ----------------------------------------------------------------------------------------------- misc
def rng(seed=None):
    import random
    return random.Random(STATE['seed'] if seed is None else seed)


def save(path=None):
    """Save the .blend (default: next to the scene script, same name). Relative paths are kept relative."""
    if path is None:
        path = os.environ.get('ESTUDIO_BLEND') or (os.path.splitext(os.environ.get('ESTUDIO_SCRIPT', 'cena.py'))[0] + '.blend')
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    return path


def info():
    """Short summary of the scene (printed by the CLI after a build)."""
    sc = bpy.context.scene
    obs = [o for o in sc.objects]
    return {
        'frames': [sc.frame_start, sc.frame_end], 'fps': fps(), 'seconds': (sc.frame_end - sc.frame_start + 1) / fps(),
        'resolution': [sc.render.resolution_x, sc.render.resolution_y], 'engine': sc.render.engine,
        'camera': sc.camera.name if sc.camera else None,
        'cameras': [o.name for o in obs if o.type == 'CAMERA'],
        'lights': [o.name for o in obs if o.type == 'LIGHT'],
        'meshes': len([o for o in obs if o.type == 'MESH']),
        'no_material': [o.name for o in obs if o.type == 'MESH' and not o.data.materials and not o.hide_render][:20],
        'samples': sc.cycles.samples if sc.render.engine == 'CYCLES' else None,
        'motion_blur': sc.render.use_motion_blur,
        'view': sc.view_settings.view_transform, 'look': sc.view_settings.look,
        'markers': [(m.frame, m.name) for m in sc.timeline_markers][:60],
    }
