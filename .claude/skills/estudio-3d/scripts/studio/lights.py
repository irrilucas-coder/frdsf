"""lights: lighting rigs that read well under Cycles + AgX.

Light is what makes it look like a film. Defaults follow the Pixar-ish recipe from the brief:
  key  = the main, soft, warm-ish light from the side-front-above (sculpts the form)
  fill = big, dim, cool light from the other side (keeps shadows readable, never black)
  rim  = behind the subject, strong, separates silhouette from background (hair/fur edges glow)
plus a world that gives a gentle ambient and reflections. Keep the key:fill ratio around 3:1 to 4:1 for
friendly, 8:1+ for drama. Powers are in watts for area lights (Cycles), scaled by distance squared.
"""
import math
import bpy
from mathutils import Vector

from .core import rgb, kelvin, link, bounds


def _aim(ob, target):
    """Point a light/camera at a target object or point (Track To constraint, so it keeps aiming when things move)."""
    if target is None:
        return ob
    if not isinstance(target, bpy.types.Object):
        from .core import empty
        target = empty(ob.name + '_alvo', target, 0.1)
    c = ob.constraints.new('TRACK_TO')
    c.target = target
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'
    return ob


def _color(color, temperature):
    if temperature:
        return kelvin(temperature)
    return rgb(color)[:3]


def area(name='luz_area', location=(3, -3, 4), target=(0, 0, 0.5), power=400, size=2.0, size_y=None, color='#ffffff',
         temperature=None, shape=None, spread=180, coll='Luzes', shadows=True, visible=False):
    """Softbox. Bigger = softer shadows. spread < 180 makes it a gridded/directional softbox (cleaner falloff)."""
    d = bpy.data.lights.new(name, 'AREA')
    d.energy = power
    d.color = _color(color, temperature)
    d.shape = shape or ('RECTANGLE' if size_y else 'SQUARE')
    d.size = size
    if size_y:
        d.size_y = size_y
    d.spread = math.radians(spread)
    d.use_shadow = shadows
    ob = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(location)
    if not visible:
        ob.visible_camera = False
    link(ob, coll)
    return _aim(ob, target)


def spot(name='luz_spot', location=(0, -4, 5), target=(0, 0, 0), power=800, angle=35, blend=0.3, radius=0.1,
         color='#ffffff', temperature=None, coll='Luzes'):
    """Theatre/spotlight look (stage, product reveals). radius sets shadow softness."""
    d = bpy.data.lights.new(name, 'SPOT')
    d.energy = power
    d.color = _color(color, temperature)
    d.spot_size = math.radians(angle)
    d.spot_blend = blend
    d.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(location)
    link(ob, coll)
    return _aim(ob, target)


def point(name='luz_ponto', location=(0, 0, 2), power=100, radius=0.1, color='#ffffff', temperature=None, coll='Luzes'):
    """Practical light (bulb, candle, LED). Pair with an emissive object at the same spot."""
    d = bpy.data.lights.new(name, 'POINT')
    d.energy = power
    d.color = _color(color, temperature)
    d.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(location)
    link(ob, coll)
    return ob


def sun(name='sol', elevation=35, azimuth=-40, strength=3.0, angle=1.5, color='#ffffff', temperature=5600, coll='Luzes'):
    """Directional sunlight. elevation/azimuth in degrees (azimuth 0 = light coming from -Y, i.e. from camera side).
    angle = apparent size in degrees (0.5 crisp noon, 3-6 hazy/soft)."""
    d = bpy.data.lights.new(name, 'SUN')
    d.energy = strength
    d.angle = math.radians(angle)
    d.color = _color(color, temperature)
    ob = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(ob)
    el, az = math.radians(elevation), math.radians(azimuth)
    ob.rotation_euler = (math.pi / 2 - el, 0, az)
    link(ob, coll)
    return ob


def three_point(target=None, distance=None, key_power=None, ratio=3.5, rim_power=None, warm=4800, cool=7500,
                key_side=-1, height=1.0, softness=1.0, coll='Luzes'):
    """Classic key / fill / rim around a subject (object or point). Sizes and powers scale with the subject's size
    so it works for a 5 cm product and a 3 m character alike. key_side -1 = key from camera-left (camera at -Y).
    Returns dict(key, fill, rim)."""
    if isinstance(target, bpy.types.Object):
        lo, hi, c, s = bounds(target)
        size = max(s.x, s.y, s.z)
        aim = c
    else:
        aim = Vector(target or (0, 0, 0.5))
        size = 1.0
    d = distance or max(1.5, size * 2.8)
    kp = key_power or 40 * d * d   # ~300 W for a 1 m subject at ~2.8 m: AgX mid-grey on the key side
    k = area('key', aim + Vector((key_side * d * 0.75, -d * 0.75, d * 0.6 * height)), aim, kp, size * 1.4 * softness,
             temperature=warm, coll=coll)
    # fill: big and far, from the camera side, so the edge of its light (an area light only lights what is in
    # front of its plane) falls behind the camera instead of cutting a dark diagonal across the floor
    f = area('fill', aim + Vector((-key_side * d * 0.7, -d * 1.6, d * 0.35 * height)), aim, kp / ratio * 2.5,
             size * 3.2 * softness, temperature=cool, coll=coll)
    r = area('rim', aim + Vector((key_side * -0.4 * d, d * 0.9, d * 0.7 * height)), aim, rim_power or kp * 1.2,
             size * 0.9 * softness, temperature=cool + 1000, coll=coll)
    return {'key': k, 'fill': f, 'rim': r}


def world_color(color='#1b1d22', strength=1.0):
    """Plain ambient world (also what reflective surfaces see)."""
    w = bpy.context.scene.world or bpy.data.worlds.new('Mundo')
    bpy.context.scene.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = rgb(color)
    bg.inputs['Strength'].default_value = strength
    return w


def world_gradient(top='#9cc2ff', horizon='#f4efe8', bottom='#3a3530', strength=1.0, camera_color=None):
    """Soft studio/sky gradient world: gives every glossy object a readable horizon in its reflections.
    camera_color: what the camera sees directly as background (different from the lighting), e.g. '#101114'."""
    w = world_color(horizon, strength)
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    nrm = nt.nodes.new('ShaderNodeVectorMath')
    nrm.operation = 'NORMALIZE'
    nt.links.new(tc.outputs['Generated'], nrm.inputs[0])
    sep2 = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(nrm.outputs['Vector'], sep2.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = -1
    mr.inputs['From Max'].default_value = 1
    nt.links.new(sep2.outputs['Z'], mr.inputs['Value'])
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.interpolation = 'EASE'
    cr.color_ramp.elements[0].color = rgb(bottom)
    cr.color_ramp.elements[1].color = rgb(top)
    mid = cr.color_ramp.elements.new(0.5)
    mid.color = rgb(horizon)
    nt.links.new(mr.outputs['Result'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], bg.inputs['Color'])
    if camera_color:
        _camera_background(w, camera_color)
    return w


def _camera_background(w, color):
    nt = w.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    cam = nt.nodes.new('ShaderNodeBackground')
    cam.inputs['Color'].default_value = rgb(color)
    lp = nt.nodes.new('ShaderNodeLightPath')
    mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs['Fac'])
    nt.links.new(bg.outputs['Background'], mx.inputs[1])
    nt.links.new(cam.outputs['Background'], mx.inputs[2])
    nt.links.new(mx.outputs['Shader'], out.inputs['Surface'])


def world_sky(elevation=25, rotation=0, strength=0.6, model='MULTIPLE_SCATTERING', air=1.0, dust=1.0, ozone=1.0,
              with_sun=True, sun_strength=None, sun_angle=1.0):
    """Physical sky (Blender 5: 'MULTIPLE_SCATTERING' | 'SINGLE_SCATTERING' | 'PREETHAM' | 'HOSEK_WILKIE';
    older: 'NISHITA'). elevation in degrees: 2-8 golden hour, 25-45 day, 60+ noon. Adds a matching sun lamp."""
    w = world_color('#ffffff', strength)
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    sky = nt.nodes.new('ShaderNodeTexSky')
    for m in (model, 'MULTIPLE_SCATTERING', 'NISHITA', 'HOSEK_WILKIE'):
        try:
            sky.sky_type = m
            break
        except TypeError:
            continue
    for prop, val in (('sun_elevation', math.radians(elevation)), ('sun_rotation', math.radians(rotation)),
                      ('air_density', air), ('aerosol_density', dust), ('dust_density', dust), ('ozone_density', ozone),
                      ('sun_disc', False)):
        if hasattr(sky, prop):
            setattr(sky, prop, val)
    nt.links.new(sky.outputs['Color'], bg.inputs['Color'])
    if with_sun:
        warm = 2600 + 3000 * min(1.0, elevation / 40.0)
        s = sun('sol', elevation, math.degrees(math.radians(rotation)) + 180, sun_strength or (1.5 + 3.0 * min(1, elevation / 40)),
                sun_angle, temperature=warm)
        return w, s
    return w, None


def world_hdri(path, strength=1.0, rotation=0.0, camera_color=None, blur=0.0):
    """Photographed sky / HDRI (.hdr/.exr) as world light and reflections. Only with a file the user gave or allowed
    you to download (Poly Haven is CC0, but downloading still needs the user's OK). rotation: degrees around Z to
    move the sun. camera_color: hide the photo from the camera (shows a flat colour) but keep its light.
    blur 0..1: soften the background seen through the lens (lighting stays sharp)."""
    import bpy as _b
    w = world_color('#ffffff', strength)
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    env = nt.nodes.new('ShaderNodeTexEnvironment')
    env.image = _b.data.images.load(path, check_existing=True)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Rotation'].default_value[2] = math.radians(rotation)
    nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], env.inputs['Vector'])
    nt.links.new(env.outputs['Color'], bg.inputs['Color'])
    if blur > 0 and not camera_color:
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
        env2 = nt.nodes.new('ShaderNodeTexEnvironment')
        env2.image = env.image
        env2.interpolation = 'Smart'
        nz = nt.nodes.new('ShaderNodeTexWhiteNoise')
        mx_v = nt.nodes.new('ShaderNodeMix')
        mx_v.data_type = 'VECTOR'
        mx_v.inputs['Factor'].default_value = blur * 0.08
        nt.links.new(mp.outputs['Vector'], mx_v.inputs['A'])
        nt.links.new(nz.outputs['Color'], mx_v.inputs['B'])
        nt.links.new(mx_v.outputs['Result'], env2.inputs['Vector'])
        bg2 = nt.nodes.new('ShaderNodeBackground')
        bg2.inputs['Strength'].default_value = strength
        nt.links.new(env2.outputs['Color'], bg2.inputs['Color'])
        lp = nt.nodes.new('ShaderNodeLightPath')
        mx = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs['Fac'])
        nt.links.new(bg.outputs['Background'], mx.inputs[1])
        nt.links.new(bg2.outputs['Background'], mx.inputs[2])
        nt.links.new(mx.outputs['Shader'], out.inputs['Surface'])
    if camera_color:
        _camera_background(w, camera_color)
    return w


def preset(name, target=None, **kw):
    """One call lighting looks:
       'pixar'     warm key, cool fill, strong cool rim, soft gradient world (characters, mascots)
       'produto'   two big softboxes + top strip + rim, white studio world (product/commercial)
       'dramatico' single hard-ish key from the side, deep shadows, thin rim, dark world
       'noite'     moon-blue fill, warm practical key, dark world
       'por_do_sol' golden-hour sky + low warm sun
       'neon'      dark world, saturated coloured rims (pair with emissive neon tubes)
    Returns a dict of the lights it made."""
    t = target
    if name == 'pixar':
        world_gradient('#a9c7ff', '#f2e6d8', '#4a4038', 0.35)
        return three_point(t, ratio=3.2, warm=4600, cool=7800, **kw)
    if name == 'produto':
        world_gradient('#ffffff', '#f3f3f3', '#d0d0d0', 0.6)
        r = three_point(t, ratio=2.2, warm=5600, cool=6500, softness=1.8, **kw)
        lo, hi, c, s = bounds(t) if isinstance(t, bpy.types.Object) else (None, None, Vector((0, 0, 0.5)), Vector((1, 1, 1)))
        size = max(s)
        r['top'] = area('top_strip', c + Vector((0, 0, size * 3)), c, 60 * size * size * 9, size * 3, size * 0.8,
                        temperature=6000)
        return r
    if name == 'dramatico':
        world_color('#050506', 0.2)
        r = three_point(t, ratio=10, warm=4200, cool=8000, softness=0.5, **kw)
        r['rim'].data.energy *= 1.4
        return r
    if name == 'noite':
        world_color('#0a1020', 0.4)
        return three_point(t, ratio=6, warm=3000, cool=9000, **kw)
    if name == 'por_do_sol':
        w, s = world_sky(elevation=6, rotation=kw.pop('rotation', 30), strength=0.8)
        r = three_point(t, ratio=4, warm=3200, cool=8500, key_power=None, **kw)
        r['key'].data.energy *= 0.4
        r['sun'] = s
        return r
    if name == 'neon':
        world_color('#030305', 0.1)
        r = three_point(t, ratio=8, warm=6500, cool=6500, softness=0.6, **kw)
        r['key'].data.color = rgb('#ff3fa4')[:3]
        r['rim'].data.color = rgb('#28e0ff')[:3]
        r['fill'].data.color = rgb('#6a3cff')[:3]
        return r
    raise ValueError('preset de luz desconhecido: ' + name)
