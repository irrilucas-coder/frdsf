"""materials: physically based presets that look right under Cycles with no image textures.

Every preset returns a bpy Material. assign(obj, mat) puts it on an object. Colours are sRGB hex.
Rules of thumb that make CG read as real:
  * roughness is never 0 or 1 on real things (0.05..0.9); add a little variation (rough_var) on big surfaces
  * metals: metallic 1, colour = the metal's reflectance (steel #cfd3d6, gold #f5c46b, copper #e8a07a)
  * plastics/paints/ceramics: metallic 0 + a coat when they are glossy
  * soft things (plush, fabric, felt): sheen; organic (skin, clay, wax, fruit): a little subsurface
"""
import json
import math
import os
import bpy
from .core import rgb


# ------------------------------------------------------------------------------------------ node helpers
def _new(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    return m


def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def _out(m):
    return next(n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')


def node(m, kind, loc=(0, 0), **props):
    n = m.node_tree.nodes.new(kind)
    n.location = loc
    for k, v in props.items():
        if k in n.inputs and not hasattr(n, k):
            n.inputs[k].default_value = v
        else:
            setattr(n, k, v)
    return n


def wire(m, a, a_socket, b, b_socket):
    m.node_tree.links.new(a.outputs[a_socket], b.inputs[b_socket])


SOCK = {  # friendly names -> Principled BSDF inputs (Blender 4.0+)
    'color': 'Base Color', 'metal': 'Metallic', 'rough': 'Roughness', 'ior': 'IOR', 'alpha': 'Alpha',
    'sss': 'Subsurface Weight', 'sss_radius': 'Subsurface Radius', 'sss_scale': 'Subsurface Scale',
    'spec': 'Specular IOR Level', 'spec_tint': 'Specular Tint', 'aniso': 'Anisotropic', 'aniso_rot': 'Anisotropic Rotation',
    'transmission': 'Transmission Weight', 'dispersion': 'Transmission Dispersion Scale',
    'coat': 'Coat Weight', 'coat_rough': 'Coat Roughness', 'coat_ior': 'Coat IOR', 'coat_tint': 'Coat Tint',
    'sheen': 'Sheen Weight', 'sheen_rough': 'Sheen Roughness', 'sheen_tint': 'Sheen Tint',
    'emission': 'Emission Color', 'emission_strength': 'Emission Strength',
    'thin_film': 'Thin Film Thickness', 'thin_film_ior': 'Thin Film IOR', 'diffuse_rough': 'Diffuse Roughness',
}


def principled(name, color='#cccccc', rough=0.5, metal=0.0, rough_var=0.0, bump=0.0, bump_scale=40.0, **kw):
    """Generic Principled BSDF. kw: any key of SOCK (sss=0.1, coat=1, sheen=1, transmission=1, emission='#fff',
    emission_strength=5, ...). rough_var adds +-variation to roughness (fingerprints/wear), bump adds fine noise."""
    m = _new(name)
    b = _bsdf(m)
    b.inputs['Base Color'].default_value = rgb(color)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    for k, v in kw.items():
        s = SOCK.get(k, k)
        if s not in b.inputs:
            raise KeyError(f'principled: entrada desconhecida {k!r}')
        if isinstance(v, str) or (isinstance(v, (tuple, list)) and s in ('Base Color', 'Emission Color', 'Sheen Tint', 'Coat Tint', 'Specular Tint')):
            v = rgb(v)
        b.inputs[s].default_value = v
    if 'alpha' in kw and kw['alpha'] < 1:
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
    if rough_var:
        add_roughness_variation(m, rough, rough_var)
    if bump:
        add_bump(m, bump, bump_scale)
    return m


def video(path, emissive=True, strength=1.0, start=1, loop=True, name=None, rough=0.3):
    """A video file the user sent (screen recording, footage) playing on a surface from frame `start`: phone or TV
    screens, a billboard. Uses the object's UVs (image_plane() and screens made as planes have them)."""
    img = bpy.data.images.load(os.path.abspath(path), check_existing=True)
    m = emission('#ffffff', strength, name or 'video') if emissive else principled(name or 'video', '#ffffff', rough)
    t = node(m, 'ShaderNodeTexImage', (-600, 300))
    t.image = img
    iu = t.image_user
    iu.frame_duration = max(1, img.frame_duration)
    iu.frame_start = start
    iu.use_auto_refresh = True
    iu.use_cyclic = loop
    if emissive:
        wire(m, t, 'Color', next(n for n in m.node_tree.nodes if n.type == 'EMISSION'), 'Color')
    else:
        wire(m, t, 'Color', _bsdf(m), 'Base Color')
    return m


def label(path, z0, z1, seam=0.0, rough=0.35, coat=0.0, name=None):
    """Wrap-around label from the user's flat artwork (the full 360 degrees, left edge to right edge) on a round
    object: a band made with lathe(..., close=False) or a cylinder. z0..z1 = label bottom/top in the object's own
    coordinates (metres; cylinder() and lathe() start at z=0 on the object's base, so a 0.4 m can fully wrapped is
    0, 0.4); seam = degrees to turn the join away from camera. No UVs needed."""
    m = principled(name or 'rotulo', '#ffffff', rough, coat=coat)
    tc = node(m, 'ShaderNodeTexCoord', (-1100, 300))
    mp = node(m, 'ShaderNodeMapping', (-900, 300))
    h = max(1e-6, z1 - z0)
    # TUBE projection expects 0..1 coordinates (it remaps them to -1..1 itself): centre XY on 0.5 so the angle
    # around the axis drives U, and map z0..z1 to V = 0..1. (Feeding -1..1 here collapses U to one column.)
    mp.inputs['Scale'].default_value = (1.0, 1.0, 1.0 / h)
    mp.inputs['Location'].default_value = (0.5, 0.5, -z0 / h)
    mp.inputs['Rotation'].default_value = (0.0, 0.0, math.radians(seam))
    wire(m, tc, 'Object', mp, 'Vector')
    t = node(m, 'ShaderNodeTexImage', (-600, 300))
    t.image = bpy.data.images.load(os.path.abspath(path), check_existing=True)
    t.projection = 'TUBE'
    t.interpolation = 'Cubic'
    t.extension = 'EXTEND'
    wire(m, mp, 'Vector', t, 'Vector')
    wire(m, t, 'Color', _bsdf(m), 'Base Color')
    return m


def add_bump(m, strength=0.1, scale=40.0, detail=6.0, kind='noise', distance=0.002):
    """Fine surface relief from procedural noise (no textures). kind: noise | voronoi (hammered) | wave (brushed)."""
    b = _bsdf(m)
    tc = node(m, 'ShaderNodeTexCoord', (-1100, -400))
    if kind == 'voronoi':
        t = node(m, 'ShaderNodeTexVoronoi', (-850, -400))
        t.inputs['Scale'].default_value = scale
        out = 'Distance'
    elif kind == 'wave':
        t = node(m, 'ShaderNodeTexWave', (-850, -400))
        t.inputs['Scale'].default_value = scale
        t.inputs['Distortion'].default_value = 2
        out = 'Fac'
    else:
        t = node(m, 'ShaderNodeTexNoise', (-850, -400))
        t.inputs['Scale'].default_value = scale
        t.inputs['Detail'].default_value = detail
        out = 'Fac'
    wire(m, tc, 'Object', t, 'Vector')
    bp = node(m, 'ShaderNodeBump', (-500, -400))
    bp.inputs['Strength'].default_value = strength
    bp.inputs['Distance'].default_value = distance
    wire(m, t, out, bp, 'Height')
    wire(m, bp, 'Normal', b, 'Normal')
    return bp


def add_roughness_variation(m, base=0.4, amount=0.15, scale=6.0):
    b = _bsdf(m)
    tc = node(m, 'ShaderNodeTexCoord', (-1100, 200))
    n = node(m, 'ShaderNodeTexNoise', (-850, 200))
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = 4
    wire(m, tc, 'Object', n, 'Vector')
    mr = node(m, 'ShaderNodeMapRange', (-600, 200))
    mr.inputs['To Min'].default_value = max(0.0, base - amount)
    mr.inputs['To Max'].default_value = min(1.0, base + amount)
    wire(m, n, 'Fac', mr, 'Value')
    wire(m, mr, 'Result', b, 'Roughness')


# ------------------------------------------------------------------------------------------ presets
def plastic(color='#ff6b4a', rough=0.32, coat=0.0, name=None):
    """Injection-moulded plastic / vinyl toy. coat=1 for a glossy toy finish."""
    return principled(name or 'plastico', color, rough, coat=coat, coat_rough=0.08, rough_var=0.06, spec=0.5)


def matte(color='#d9d4cc', rough=0.85, name=None):
    return principled(name or 'fosco', color, rough)


def clay(color='#e07a5f', rough=0.62, name=None, fingerprints=True):
    """Soft clay / plasticine (stop-motion look): subsurface glow + tiny fingerprint bumps."""
    m = principled(name or 'massinha', color, rough, sss=0.18, sss_radius=(1.0, 0.45, 0.3), sss_scale=0.05, spec=0.35)
    if fingerprints:
        add_bump(m, 0.08, 18.0, detail=8)
    return m


def rubber(color='#2b2b2b', name=None):
    return principled(name or 'borracha', color, 0.7, spec=0.3, bump=0.04, bump_scale=120)


def metal(color='#cfd3d6', rough=0.22, brushed=False, name=None):
    """Steel default. Gold '#f5c46b', copper '#e8a07a', aluminium '#e3e5e8', brass '#d9b46a'."""
    m = principled(name or 'metal', color, rough, metal=1.0, rough_var=0.05)
    if brushed:
        b = _bsdf(m)
        b.inputs['Anisotropic'].default_value = 0.8
        add_bump(m, 0.03, 300.0, kind='wave')
    return m


def chrome(name=None):
    return principled(name or 'cromado', '#f2f4f5', 0.04, metal=1.0)


def gold(rough=0.18, name=None):
    return metal('#f5c46b', rough, name=name or 'ouro')


def glass(color='#ffffff', rough=0.0, ior=1.45, name=None):
    """Clear glass. Tinted: color='#9fe3d0'. Frosted: rough=0.3. Make thin glass from solidified meshes."""
    return principled(name or 'vidro', color, rough, ior=ior, transmission=1.0, spec=0.5)


def liquid(color='#ffb347', name=None):
    return principled(name or 'liquido', color, 0.02, ior=1.33, transmission=1.0)


def emission(color='#ffffff', strength=8.0, name=None):
    """Pure light emitter (screens, LEDs, neon cores, glowing signs). Lights the scene in Cycles."""
    m = _new(name or 'emissao')
    nt = m.node_tree
    b = _bsdf(m)
    e = node(m, 'ShaderNodeEmission', (b.location.x, b.location.y))
    e.inputs['Color'].default_value = rgb(color)
    e.inputs['Strength'].default_value = strength
    nt.nodes.remove(b)
    wire(m, e, 'Emission', _out(m), 'Surface')
    return m


def neon(color='#ff3fa4', strength=25.0, name=None):
    """Neon tube: emissive core seen through a thin glass skin (use on a tube/curve)."""
    return principled(name or 'neon', '#ffffff', 0.15, emission=color, emission_strength=strength, coat=1.0)


def car_paint(color='#c8102e', flakes=True, name=None):
    """Metallic paint: coloured metallic base with sparkle flakes under a clear coat."""
    m = principled(name or 'pintura', color, 0.35, metal=0.6, coat=1.0, coat_rough=0.03)
    if flakes:
        add_bump(m, 0.15, 900.0, kind='voronoi', distance=0.0005)
    return m


def plush(color='#c98b5b', name=None):
    """Felt / plush / fleece without real fur: velvety rim from sheen. For real fur use character.fur()."""
    m = principled(name or 'pelucia', color, 0.9, sheen=1.0, sheen_rough=0.35, sheen_tint='#ffffff', spec=0.2)
    add_bump(m, 0.25, 220.0, detail=3)
    return m


def fabric(color='#3d5a80', name=None):
    m = principled(name or 'tecido', color, 0.85, sheen=0.6, sheen_rough=0.5)
    add_bump(m, 0.15, 400.0, kind='wave')
    return m


def skin(color='#e8b394', name=None):
    """Stylised skin: warm subsurface (red scatters furthest)."""
    return principled(name or 'pele', color, 0.45, sss=0.3, sss_radius=(1.0, 0.35, 0.2), sss_scale=0.04, spec=0.4)


def ceramic(color='#f4efe6', name=None):
    return principled(name or 'ceramica', color, 0.25, coat=0.6, coat_rough=0.05)


def paper(color='#f3ede1', name=None):
    """Paper / card: matte, a hint of light passing through, fibre bump."""
    m = principled(name or 'papel', color, 0.8, sss=0.05, sss_radius=(1, 1, 1), sss_scale=0.01, spec=0.25)
    add_bump(m, 0.05, 300.0)
    return m


def cardboard(color='#b98a5a', name=None):
    m = principled(name or 'papelao', color, 0.88, spec=0.2)
    add_bump(m, 0.08, 150.0)
    return m


def concrete(color='#9a9a96', name=None):
    return principled(name or 'concreto', color, 0.85, rough_var=0.1, bump=0.2, bump_scale=60)


def wood(light='#c8955c', dark='#8a5a32', scale=3.0, name=None):
    """Procedural wood grain (rings + noise), lacquered."""
    m = principled(name or 'madeira', light, 0.45, coat=0.4, coat_rough=0.15)
    b = _bsdf(m)
    tc = node(m, 'ShaderNodeTexCoord', (-1200, 300))
    mp = node(m, 'ShaderNodeMapping', (-1000, 300))
    mp.inputs['Scale'].default_value = (1.0, 1.0, 8.0)
    wire(m, tc, 'Object', mp, 'Vector')
    w = node(m, 'ShaderNodeTexWave', (-800, 300))
    w.wave_type = 'RINGS'
    w.inputs['Scale'].default_value = scale
    w.inputs['Distortion'].default_value = 6
    w.inputs['Detail'].default_value = 3
    wire(m, mp, 'Vector', w, 'Vector')
    cr = node(m, 'ShaderNodeValToRGB', (-550, 300))
    cr.color_ramp.elements[0].color = rgb(dark)
    cr.color_ramp.elements[1].color = rgb(light)
    wire(m, w, 'Fac', cr, 'Fac')
    wire(m, cr, 'Color', b, 'Base Color')
    add_bump(m, 0.05, 200.0)
    return m


def gradient(top='#ffffff', bottom='#000000', axis='Z', name=None, emissive=False, strength=1.0):
    """Two-colour gradient over the object's bounds (backdrops, sky cards). emissive=True ignores lighting."""
    m = principled(name or 'degrade', top, 0.8) if not emissive else emission(top, strength, name or 'degrade')
    nt = m.node_tree
    tgt = _bsdf(m) if not emissive else next(n for n in nt.nodes if n.type == 'EMISSION')
    tc = node(m, 'ShaderNodeTexCoord', (-1000, 300))
    sep = node(m, 'ShaderNodeSeparateXYZ', (-800, 300))
    wire(m, tc, 'Generated', sep, 'Vector')
    cr = node(m, 'ShaderNodeValToRGB', (-550, 300))
    cr.color_ramp.elements[0].color = rgb(bottom)
    cr.color_ramp.elements[1].color = rgb(top)
    wire(m, sep, axis, cr, 'Fac')
    wire(m, cr, 'Color', tgt, 'Base Color' if not emissive else 'Color')
    return m


def image(path, rough=0.5, emissive=False, strength=1.0, name=None, alpha=True):
    """A picture on a surface: a label, a poster, a phone/TV screen (emissive=True; make the screen with
    scripts/threejs/html_to_png.mjs). Uses the object's UVs."""
    img = bpy.data.images.load(path, check_existing=True)
    m = principled(name or 'imagem', '#ffffff', rough) if not emissive else emission('#ffffff', strength, name or 'tela')
    nt = m.node_tree
    t = node(m, 'ShaderNodeTexImage', (-600, 300))
    t.image = img
    t.interpolation = 'Cubic'
    if emissive:
        e = next(n for n in nt.nodes if n.type == 'EMISSION')
        wire(m, t, 'Color', e, 'Color')
    else:
        b = _bsdf(m)
        wire(m, t, 'Color', b, 'Base Color')
        if alpha:
            wire(m, t, 'Alpha', b, 'Alpha')
    return m


_SCAN = {  # file name hints of scanned PBR sets (Poly Haven, ambientCG, Quixel, ...)
    'color': ('_diff', 'diffuse', 'albedo', 'basecolor', 'base_color', '_color', '_col'),
    'rough': ('rough',),
    'normal': ('nor_gl', 'normalgl', '_normal', '_nrm', '_nor'),
    'disp': ('disp', 'height', '_displacement'),
    'metal': ('metal',),
}


def scanned(folder_or_files, size=1.0, name=None, bump=1.0, displacement=0.0, tint=None, rough_mul=1.0):
    """Scanned (photographed) PBR material from a folder of maps or a dict {'color':..., 'rough':..., 'normal':...,
    'disp':..., 'metal':...}. Box-projected in object space, so it needs no UVs: size = metres one tile covers.
    Only with files the user gave or allowed you to download (CC0 sites like Poly Haven / ambientCG still need OK).
    displacement > 0 uses the height map as real displacement (Cycles; subdivide the mesh); else it is bump."""
    if isinstance(folder_or_files, dict):
        files = dict(folder_or_files)
    else:
        files = {}
        names = sorted(os.listdir(folder_or_files))
        for kind, hints in _SCAN.items():
            for f in names:
                low = f.lower()
                if low.endswith(('.png', '.jpg', '.jpeg', '.exr', '.tif', '.tiff', '.webp')) and \
                        any(h in low for h in hints) and not ('nor_dx' in low or 'normaldx' in low):
                    files[kind] = os.path.join(folder_or_files, f)
                    break
    if 'color' not in files:
        raise ValueError('scanned(): no colour map found in ' + str(folder_or_files))
    m = principled(name or os.path.splitext(os.path.basename(files['color']))[0], '#ffffff', 0.5)
    b = _bsdf(m)
    tc = node(m, 'ShaderNodeTexCoord', (-1400, 0))
    mp = node(m, 'ShaderNodeMapping', (-1200, 0))
    mp.inputs['Scale'].default_value = (1.0 / size, 1.0 / size, 1.0 / size)
    wire(m, tc, 'Object', mp, 'Vector')

    def tex(kind, y, data=False):
        t = node(m, 'ShaderNodeTexImage', (-900, y))
        t.image = bpy.data.images.load(files[kind], check_existing=True)
        if data:
            t.image.colorspace_settings.name = 'Non-Color'
        t.projection = 'BOX'
        t.projection_blend = 0.25
        wire(m, mp, 'Vector', t, 'Vector')
        return t

    c = tex('color', 300)
    if tint:
        mix = node(m, 'ShaderNodeMix', (-500, 300))
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs['Factor'].default_value = 1.0
        wire(m, c, 'Color', mix, 6)
        mix.inputs[7].default_value = rgb(tint)
        m.node_tree.links.new(mix.outputs[2], b.inputs['Base Color'])
    else:
        wire(m, c, 'Color', b, 'Base Color')
    if 'rough' in files:
        r = tex('rough', 0, True)
        if rough_mul != 1.0:
            mt = node(m, 'ShaderNodeMath', (-500, 0), operation='MULTIPLY')
            mt.inputs[1].default_value = rough_mul
            wire(m, r, 'Color', mt, 0)
            wire(m, mt, 'Value', b, 'Roughness')
        else:
            wire(m, r, 'Color', b, 'Roughness')
    if 'metal' in files:
        wire(m, tex('metal', -150, True), 'Color', b, 'Metallic')
    if 'normal' in files:
        n = tex('normal', -300, True)
        nm = node(m, 'ShaderNodeNormalMap', (-500, -300))
        nm.inputs['Strength'].default_value = bump
        wire(m, n, 'Color', nm, 'Color')
        wire(m, nm, 'Normal', b, 'Normal')
    if 'disp' in files:
        d = tex('disp', -600, True)
        if displacement > 0:
            dn = node(m, 'ShaderNodeDisplacement', (-300, -600))
            dn.inputs['Scale'].default_value = displacement
            dn.inputs['Midlevel'].default_value = 0.5
            wire(m, d, 'Color', dn, 'Height')
            wire(m, dn, 'Displacement', _out(m), 'Displacement')
            try:
                m.displacement_method = 'BOTH'
            except Exception:
                pass
        elif 'normal' not in files:
            bp = node(m, 'ShaderNodeBump', (-500, -600))
            bp.inputs['Strength'].default_value = 0.4 * bump
            wire(m, d, 'Color', bp, 'Height')
            wire(m, bp, 'Normal', b, 'Normal')
    m['scanned_files'] = json.dumps(files)
    return m


def eye_white(name=None):
    return principled(name or 'olho_branco', '#f7f5f2', 0.25, sss=0.1, sss_radius=(1, 0.5, 0.4), sss_scale=0.01, coat=1.0, coat_rough=0.02)


def iris(color='#3b2a1e', pupil='#050505', name=None, ring=0.55):
    """Iris + pupil on a disc/sphere cap: radial gradient from the object's local centre, glossy."""
    m = principled(name or 'iris', color, 0.3, coat=1.0, coat_rough=0.02)
    b = _bsdf(m)
    tc = node(m, 'ShaderNodeTexCoord', (-1100, 300))
    ln = node(m, 'ShaderNodeVectorMath', (-900, 300), operation='LENGTH')
    wire(m, tc, 'Object', ln, 0)
    cr = node(m, 'ShaderNodeValToRGB', (-650, 300))
    cr.color_ramp.interpolation = 'EASE'
    cr.color_ramp.elements[0].position = 0.0
    cr.color_ramp.elements[0].color = rgb(pupil)
    cr.color_ramp.elements[1].position = 1.0
    cr.color_ramp.elements[1].color = rgb(color)
    e = cr.color_ramp.elements.new(ring * 0.6)
    e.color = rgb(pupil)
    e2 = cr.color_ramp.elements.new(ring * 0.68)
    e2.color = rgb(color)
    wire(m, ln, 'Value', cr, 'Fac')
    wire(m, cr, 'Color', b, 'Base Color')
    return m


def hair(color='#8a5a3b', rough=0.35, radial=0.35, coat=0.0, name=None, random_color=0.12):
    """Principled Hair BSDF for fur/hair curves and particle hair (direct colour parametrisation)."""
    m = _new(name or 'pelo')
    nt = m.node_tree
    b = _bsdf(m)
    h = node(m, 'ShaderNodeBsdfHairPrincipled', (b.location.x, b.location.y))
    try:
        h.parametrization = 'COLOR'
    except Exception:
        pass
    h.inputs['Color'].default_value = rgb(color)
    h.inputs['Roughness'].default_value = rough
    if 'Radial Roughness' in h.inputs:
        h.inputs['Radial Roughness'].default_value = radial
    if 'Coat' in h.inputs:
        h.inputs['Coat'].default_value = coat
    if 'Random Color' in h.inputs:
        h.inputs['Random Color'].default_value = random_color
    if 'Random Roughness' in h.inputs:
        h.inputs['Random Roughness'].default_value = 0.2
    nt.nodes.remove(b)
    wire(m, h, 0, _out(m), 'Surface')
    return m


def shadow_catcher(ob):
    """Object only shows the shadows cast on it (product shots over a transparent/plain background)."""
    ob.is_shadow_catcher = True
    return ob


def holdout(name='holdout'):
    m = _new(name)
    nt = m.node_tree
    b = _bsdf(m)
    h = node(m, 'ShaderNodeHoldout', (b.location.x, b.location.y))
    nt.nodes.remove(b)
    wire(m, h, 'Holdout', _out(m), 'Surface')
    return m


def assign(ob, mat, slot=None, faces=None):
    """Put a material on an object (replaces slot 0, or appends with slot='add'). faces: list of polygon indices
    that should use this material (multi-material meshes)."""
    if ob.type not in {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META', 'CURVES'}:
        for ch in ob.children:
            assign(ch, mat)
        return mat
    mats = ob.data.materials
    if slot == 'add' or faces is not None:
        mats.append(mat)
        idx = len(mats) - 1
        if faces is not None:
            for i in faces:
                ob.data.polygons[i].material_index = idx
    elif len(mats):
        mats[0] = mat
    else:
        mats.append(mat)
    return mat


def palette(*hexes):
    """Keep a film's colours in one place: P = palette('#1d3557', '#e63946', '#f1faee'); P[1]."""
    return list(hexes)
