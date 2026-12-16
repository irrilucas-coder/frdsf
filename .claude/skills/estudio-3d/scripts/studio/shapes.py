"""shapes: procedural geometry built in code, plus the user's own assets (models, images, packaging).

Primitives come out with sensible topology, smooth shading and real-world size in metres. Most take
material=, location=, rotation= (degrees), coll= so a scene reads as a list of things on a set.
"""
import math
import os

import bpy
import bmesh
from mathutils import Vector, Matrix

from .core import mesh_object, place, bevel, subsurf, link, shade_smooth, bounds, apply_transform
from . import materials as M


def _finish(ob, material, location, rotation, scale, coll, parent=None):
    if material is not None:
        M.assign(ob, material)
    place(ob, location, rotation, scale, parent=parent)
    if coll:
        link(ob, coll)
    return ob


# ------------------------------------------------------------------------------------------ solids
def box(size=(1, 1, 1), radius=0.03, segments=4, material=None, location=(0, 0, 0), rotation=None, scale=None,
        coll=None, name='caixa', on_floor=True):
    """Rounded box (bevelled). on_floor: origin at the bottom face, so location z=0 stands on the floor."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z = v.co.z * sz + (sz / 2 if on_floor else 0)
    ob = mesh_object(name, bm, smooth=False)
    if radius > 0:
        bevel(ob, radius, segments)
    return _finish(ob, material, location, rotation, scale, coll)


def sphere(radius=0.5, material=None, location=(0, 0, 0), rotation=None, scale=None, coll=None, name='esfera',
           segments=64, rings=32, on_floor=False):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    if on_floor:
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, radius))
    ob = mesh_object(name, bm)
    return _finish(ob, material, location, rotation, scale, coll)


def capsule(radius=0.3, height=1.0, material=None, location=(0, 0, 0), rotation=None, scale=None, coll=None,
            name='capsula', on_floor=True, segments=48, rings=24):
    """Pill shape (height includes the round caps). Bodies, limbs, buttons, mascots."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    half = max(0.0, height / 2 - radius)
    for v in bm.verts:
        v.co.z += half if v.co.z > 1e-6 else (-half if v.co.z < -1e-6 else 0)
        if on_floor:
            v.co.z += height / 2
    ob = mesh_object(name, bm)
    return _finish(ob, material, location, rotation, scale, coll)


def cylinder(radius=0.5, depth=1.0, bevel_radius=0.02, material=None, location=(0, 0, 0), rotation=None,
             scale=None, coll=None, name='cilindro', segments=64, on_floor=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=radius,
                          depth=depth)
    if on_floor:
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, depth / 2))
    ob = mesh_object(name, bm, smooth=False)
    if bevel_radius > 0:
        bevel(ob, bevel_radius, 4, angle=40)
    else:
        shade_smooth(ob)
    return _finish(ob, material, location, rotation, scale, coll)


def cone(radius=0.5, depth=1.0, top=0.0, material=None, location=(0, 0, 0), rotation=None, scale=None, coll=None,
         name='cone', segments=64, bevel_radius=0.01):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius, radius2=top, depth=depth)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, depth / 2))
    ob = mesh_object(name, bm, smooth=False)
    if bevel_radius:
        bevel(ob, bevel_radius, 3, angle=40)
    return _finish(ob, material, location, rotation, scale, coll)


def torus(major=0.5, minor=0.15, material=None, location=(0, 0, 0), rotation=None, scale=None, coll=None,
          name='toro', major_segments=96, minor_segments=32):
    bm = bmesh.new()
    for i in range(major_segments):
        a = 2 * math.pi * i / major_segments
        for j in range(minor_segments):
            b = 2 * math.pi * j / minor_segments
            r = major + minor * math.cos(b)
            bm.verts.new((r * math.cos(a), r * math.sin(a), minor * math.sin(b)))
    bm.verts.ensure_lookup_table()
    for i in range(major_segments):
        for j in range(minor_segments):
            a = i * minor_segments + j
            b = ((i + 1) % major_segments) * minor_segments + j
            c = ((i + 1) % major_segments) * minor_segments + (j + 1) % minor_segments
            d = i * minor_segments + (j + 1) % minor_segments
            bm.faces.new((bm.verts[a], bm.verts[b], bm.verts[c], bm.verts[d]))
    ob = mesh_object(name, bm)
    return _finish(ob, material, location, rotation, scale, coll)


def blob(radius=0.5, lumps=0.12, seed=3, squash=1.0, material=None, location=(0, 0, 0), rotation=None, scale=None,
         coll=None, name='blob', on_floor=True):
    """Organic rounded lump (clay balls, rocks, clouds, mascot bodies). Smooth low-frequency noise on a sphere."""
    import random
    r = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=radius)
    k = [(Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))).normalized(), r.uniform(0.5, 1.0)) for _ in range(7)]
    for v in bm.verts:
        n = v.co.normalized()
        d = sum(w * max(0.0, n.dot(c)) ** 3 for c, w in k) / len(k)
        v.co = n * radius * (1 + lumps * (d * 3 - 0.5))
        v.co.z *= squash
    if on_floor:
        lo = min(v.co.z for v in bm.verts)
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, -lo))
    ob = mesh_object(name, bm)
    return _finish(ob, material, location, rotation, scale, coll)


def lathe(profile, segments=96, material=None, location=(0, 0, 0), rotation=None, scale=None, coll=None,
          name='torneado', close=True):
    """Revolve a 2D profile [(radius, z), ...] around Z: bottles, cups, vases, lamps, chess pieces, rocket bodies.
    Start and end the profile at radius 0 to close the top/bottom."""
    bm = bmesh.new()
    rings = []
    for i in range(segments):
        a = 2 * math.pi * i / segments
        ring = []
        for (rr, z) in profile:
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rings.append(ring)
    for i in range(segments):
        r0, r1 = rings[i], rings[(i + 1) % segments]
        for j in range(len(profile) - 1):
            vs = [r0[j], r1[j], r1[j + 1], r0[j + 1]]
            if len(set(v.co.to_tuple(6) for v in vs)) >= 3:
                try:
                    bm.faces.new(vs)
                except ValueError:
                    pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_object(name, bm)
    return _finish(ob, material, location, rotation, scale, coll)


def tube(points, radius=0.02, material=None, coll=None, name='tubo', resolution=12, closed=False, taper=None,
         smooth=True):
    """Pipe/cable/neon tube/arm along points [(x, y, z), ...] (curve with round bevel). taper: (start, end) radius
    multipliers (e.g. (1, 0.2) for tentacles/hair strands)."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = resolution // 2
    cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER' if smooth else 'POLY')
    if smooth:
        sp.bezier_points.add(len(points) - 1)
        for bp, p in zip(sp.bezier_points, points):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = 'AUTO'
        if taper:
            n = len(points) - 1 or 1
            for i, bp in enumerate(sp.bezier_points):
                bp.radius = taper[0] + (taper[1] - taper[0]) * i / n
    else:
        sp.points.add(len(points) - 1)
        for pt, p in zip(sp.points, points):
            pt.co = (*p, 1)
    sp.use_cyclic_u = closed
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    if coll:
        link(ob, coll)
    if material is not None:
        M.assign(ob, material)
    return ob


def plane(size=(2, 2), material=None, location=(0, 0, 0), rotation=None, coll=None, name='plano', subdivide=0):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1 + subdivide, y_segments=1 + subdivide, size=0.5)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
    ob = mesh_object(name, bm, smooth=False)
    return _finish(ob, material, location, rotation, None, coll)


def cyclorama(width=30, depth=20, height=12, radius=4, material=None, color='#e9e4dc', coll=None, name='ciclorama',
              location=(0, 0, 0), rotation=None):
    """Infinite studio backdrop: floor that curves up into a wall with no visible corner (product shots, mascots,
    explainers). Default faces the camera at -Y looking +Y: the wall is at +Y."""
    prof = [(-depth / 2, 0.0)]
    n = 24
    y0 = depth / 2 - radius
    prof.append((y0, 0.0))
    for i in range(1, n + 1):
        a = (math.pi / 2) * i / n
        prof.append((y0 + radius * math.sin(a), radius - radius * math.cos(a)))
    prof.append((depth / 2, height))
    bm = bmesh.new()
    left = [bm.verts.new((-width / 2, y, z)) for y, z in prof]
    right = [bm.verts.new((width / 2, y, z)) for y, z in prof]
    for i in range(len(prof) - 1):
        bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < -0.1 or f.normal.y > 0.1:
            f.normal_flip()
    ob = mesh_object(name, bm)
    mat = material if material is not None else M.matte(color, 0.9, name=name + '_mat')
    return _finish(ob, mat, location, rotation, None, coll)


def floor(size=60, material=None, color='#d8d2c8', coll=None, name='chao'):
    return plane((size, size), material if material is not None else M.matte(color, 0.85, name=name + '_mat'),
                 coll=coll, name=name)


# ------------------------------------------------------------------------------------------ text & logos
FONT_CANDIDATES = {
    'bold': ['seguibl.ttf', 'ariblk.ttf', 'segoeuib.ttf', 'arialbd.ttf', 'Montserrat-ExtraBold.ttf', 'Montserrat-Bold.ttf',
             'Arial Black.ttf', 'Arial Bold.ttf', 'DejaVuSans-Bold.ttf', 'LiberationSans-Bold.ttf', 'Helvetica.ttc'],
    'regular': ['segoeui.ttf', 'arial.ttf', 'Montserrat-Regular.ttf', 'Arial.ttf', 'DejaVuSans.ttf', 'LiberationSans-Regular.ttf'],
    'rounded': ['Nunito-Black.ttf', 'Nunito-ExtraBold.ttf', 'VarelaRound-Regular.ttf', 'seguibl.ttf', 'arialbd.ttf'],
    'serif': ['georgiab.ttf', 'georgia.ttf', 'timesbd.ttf', 'DejaVuSerif-Bold.ttf', 'Georgia.ttf'],
    'mono': ['consolab.ttf', 'consola.ttf', 'DejaVuSansMono-Bold.ttf', 'Menlo.ttc'],
}
FONT_DIRS = [os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts'),
             os.path.expanduser('~/AppData/Local/Microsoft/Windows/Fonts'), '/Library/Fonts', '/System/Library/Fonts',
             os.path.expanduser('~/Library/Fonts'), '/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/truetype',
             '/usr/share/fonts', os.path.expanduser('~/.fonts'), os.path.expanduser('~/.local/share/fonts')]


def find_font(kind_or_path='bold'):
    """Path to a font: a .ttf/.otf path, or a kind: bold | regular | rounded | serif | mono. None -> Blender default."""
    if kind_or_path and os.path.isfile(str(kind_or_path)):
        return kind_or_path
    names = FONT_CANDIDATES.get(kind_or_path, [kind_or_path])
    for d in FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.isfile(p):
                return p
    return None


def text(body, size=1.0, depth=0.08, bevel_depth=0.012, font='bold', align='CENTER', material=None,
         location=(0, 0, 0), rotation=(90, 0, 0), coll=None, name='texto', spacing=1.0, line_height=1.0,
         to_mesh=False):
    """3D text standing up facing -Y (towards a camera on -Y). size = cap height-ish in metres.
    depth = extrusion, bevel_depth rounds the edges (catch light!). to_mesh=True converts (needed for
    booleans, deform, shape animation)."""
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    path = find_font(font)
    if path:
        cu.font = bpy.data.fonts.load(path, check_existing=True)
    cu.size = size
    cu.extrude = depth / 2
    cu.bevel_depth = bevel_depth
    cu.bevel_resolution = 4
    cu.align_x = align
    cu.align_y = 'BOTTOM_BASELINE' if align != 'CENTER' else 'CENTER'
    cu.space_character = spacing
    cu.space_line = line_height
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    if to_mesh:
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        bpy.data.objects.remove(ob)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
    return _finish(ob, material, location, rotation, None, coll)


def _lin_to_srgb(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def svg_logo(path, width=2.0, depth=0.1, bevel_depth=0.01, material=None, location=(0, 0, 0), rotation=(90, 0, 0),
             coll=None, name='logo', keep_colors=True, emissive=0.0, layer_gap=0.002, rough=0.35):
    """Import the user's logo (SVG) as ONE extruded, bevelled mesh, centred, `width` metres wide, standing up facing
    -Y. NEVER draw a brand's logo yourself: ask the user for the file.
    material: one material for the whole logo. None + keep_colors: one plastic material per SVG fill colour
    (emissive > 0 makes them glow with that strength instead). Shapes drawn later in the SVG sit `layer_gap` metres
    in front of earlier ones, so overlapping shapes never flicker. depth and bevel_depth are in metres at the final
    size. Two calls with the same file and width line up exactly (centred on the flat outline)."""
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=os.path.abspath(path))
    new = [o for o in bpy.data.objects if o not in before and o.type == 'CURVE']
    if not new:
        raise RuntimeError('SVG sem curvas: exporte o logo como caminhos (paths), não texto/imagem')
    for o in new:
        o.data.dimensions = '2D'
        o.data.fill_mode = 'BOTH'
        o.data.extrude = 0.0
        o.data.bevel_depth = 0.0

    def meshes():
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        out = []
        for o in new:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            me.transform(o.matrix_world)
            out.append(me)
        return out
    # 1) flat outline: size and centre in the importer's units
    flat = meshes()
    pts = [v.co for me in flat for v in me.vertices]
    if not pts:
        raise RuntimeError('SVG sem formas preenchidas (contornos sem preenchimento não viram sólido)')
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), 0))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), 0))
    for me in flat:
        bpy.data.meshes.remove(me)
    c = (lo + hi) / 2
    s = width / max(1e-9, hi.x - lo.x)
    # 2) extrude/bevel in curve units so they come out in metres after scaling by s
    bev = min(bevel_depth, depth * 0.45)
    for o in new:
        k = max(1e-9, o.matrix_world.to_scale().x)
        o.data.extrude = max(0.0, depth / 2 - bev) / (s * k)
        o.data.bevel_depth = bev / (s * k)
        o.data.bevel_resolution = 3
    solid = meshes()
    bm = bmesh.new()
    colors = []
    for i, (o, me) in enumerate(zip(new, solid)):
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        nv, nf = len(bm.verts), len(bm.faces)
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        for v in bm.verts[nv:]:
            v.co.z += i * layer_gap / s
        src = o.data.materials[0] if len(o.data.materials) else None
        col = tuple(_lin_to_srgb(x) for x in src.diffuse_color[:3]) if src else (0.8, 0.8, 0.8)
        key = tuple(round(x, 3) for x in col)
        if key not in colors:
            colors.append(key)
        for f in bm.faces[nf:]:
            f.material_index = colors.index(key)
        bpy.data.meshes.remove(me)
    used = {m for o in new for m in o.data.materials if m}
    colls = {cl for o in new for cl in o.users_collection}
    for o in new:
        bpy.data.objects.remove(o)
    for m in used:
        if m.users == 0:
            bpy.data.materials.remove(m)
    for cl in colls:
        if cl != bpy.context.scene.collection and not cl.objects and not cl.children:
            bpy.data.collections.remove(cl)
    for v in bm.verts:
        v.co = (v.co - c) * s
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    ob = mesh_object(name, bm, smooth=False)
    if hasattr(ob.data, 'shade_smooth'):
        ob.data.shade_smooth()
    m = ob.modifiers.new('WeightedNormal', 'WEIGHTED_NORMAL')
    m.keep_sharp = True
    if material is not None:
        for p in ob.data.polygons:
            p.material_index = 0
        M.assign(ob, material)
    elif keep_colors:
        for i, col in enumerate(colors):
            mat = M.emission(col, emissive, name=f'{name}_cor{i}') if emissive > 0 else                 M.plastic(col, rough, name=f'{name}_cor{i}')
            ob.data.materials.append(mat)
    ob['svg_cores'] = len(colors)
    return _finish(ob, None, location, rotation, None, coll)


# ------------------------------------------------------------------------------------------ user assets
MODEL_EXT = ('.glb', '.gltf', '.fbx', '.obj', '.stl', '.ply', '.usd', '.usda', '.usdc', '.usdz', '.abc', '.blend')
GEO_TYPES = {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META', 'CURVES', 'POINTCLOUD', 'VOLUME'}


def _geo_bounds(root):
    """World bounds of the geometry under root (empties, armatures, cameras and lights ignored)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in [root] + list(root.children_recursive):
        if o.type in GEO_TYPES:
            e = o.evaluated_get(dg)
            pts += [e.matrix_world @ Vector(c) for c in e.bound_box]
    if not pts:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def _append_blend(path):
    """Append every object of a .blend (collections kept), skipping its cameras and lights."""
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = list(src.objects)
    new = []
    for o in dst.objects:
        if o is None or o.type in {'CAMERA', 'LIGHT'}:
            continue
        bpy.context.scene.collection.objects.link(o)
        new.append(o)
    return new


def import_model(path, size=None, fit='max', on_floor=True, center=True, location=None, rotation=None, coll=None,
                 name=None, shade=None):
    """Bring in a 3D file the USER supplied (or approved downloading): GLB/GLTF, FBX, OBJ, STL, PLY, USD/USDZ, ABC,
    BLEND. Returns a parent empty with everything under it; move/rotate/animate the empty.

    size: make it this many metres (fit='max' longest side, 'height', 'width' X, 'depth' Y). None keeps the
    file's scale (FBX in cm, STL in mm and huge GLBs are common: prefer giving the real size of the object).
    on_floor: lowest point on z=0. center: centred in X/Y on the parent. shade: 'smooth' | 'flat' | None (keep).
    The parent gets root['asset'] = a JSON report (size, triangles, materials, textures missing, rigs,
    animations): read it, or run `estudio.py inspect arquivo` before writing the scene."""
    import json as _json
    ext = os.path.splitext(path)[1].lower()
    p = os.path.abspath(path)
    if not os.path.isfile(p):
        raise FileNotFoundError(p)
    before = set(bpy.data.objects)
    if ext in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=p)
    elif ext == '.obj':
        bpy.ops.wm.obj_import(filepath=p)
    elif ext == '.stl':
        bpy.ops.wm.stl_import(filepath=p)
    elif ext == '.ply':
        bpy.ops.wm.ply_import(filepath=p)
    elif ext == '.fbx':
        bpy.ops.import_scene.fbx(filepath=p)
    elif ext in ('.usd', '.usda', '.usdc', '.usdz'):
        bpy.ops.wm.usd_import(filepath=p)
    elif ext == '.abc':
        bpy.ops.wm.alembic_import(filepath=p)
    elif ext == '.blend':
        _append_blend(p)
    else:
        raise ValueError('formato não suportado: ' + ext + ' (use ' + ', '.join(MODEL_EXT) + ')')
    new = [o for o in bpy.data.objects if o not in before]
    for o in list(new):       # imported cameras/lights would fight the scene's own
        if o.type in {'CAMERA', 'LIGHT'}:
            new.remove(o)
            bpy.data.objects.remove(o)
    root = bpy.data.objects.new(name or os.path.splitext(os.path.basename(p))[0], None)
    root.empty_display_type = 'CUBE'
    bpy.context.scene.collection.objects.link(root)
    for o in new:
        if o.parent is None or o.parent not in new:
            mw = o.matrix_world.copy()
            o.parent = root
            o.matrix_world = mw
    if coll:
        link(root, coll)
        for o in new:
            link(o, coll)
    lo, hi = _geo_bounds(root)
    dims0 = hi - lo
    if size and max(dims0) > 0:
        ref = {'max': max(dims0), 'height': dims0.z, 'width': dims0.x, 'depth': dims0.y}[fit] or max(dims0)
        k = size / ref
        for o in new:
            if o.parent is root:
                o.matrix_world = Matrix.Scale(k, 4) @ o.matrix_world
        lo, hi = _geo_bounds(root)
    shift = Vector((-(lo.x + hi.x) / 2 if center else 0, -(lo.y + hi.y) / 2 if center else 0, -lo.z if on_floor else 0))
    for o in new:
        if o.parent is root:
            o.matrix_world = Matrix.Translation(shift) @ o.matrix_world
    if shade:
        for o in new:
            if o.type == 'MESH':
                shade_smooth(o, shade == 'smooth')
    place(root, location, rotation, None)
    # report: what the agent needs to know before using it
    dg = bpy.context.evaluated_depsgraph_get()
    tris, mats, missing, rigs, actions, shapekeys = 0, set(), [], [], set(), []
    for o in new:
        if o.type == 'MESH':
            me = o.evaluated_get(dg).data
            tris += sum(len(pl.vertices) - 2 for pl in me.polygons)
            if o.data.shape_keys:
                shapekeys += [k.name for k in o.data.shape_keys.key_blocks[1:]]
        if o.type == 'ARMATURE':
            rigs.append({'nome': o.name, 'ossos': len(o.data.bones)})
        for sl in getattr(o, 'material_slots', []):
            if sl.material:
                mats.add(sl.material.name)
                if sl.material.node_tree:
                    for n in sl.material.node_tree.nodes:
                        if n.type == 'TEX_IMAGE' and n.image and not n.image.has_data and not n.image.packed_file:
                            try:
                                n.image.reload()
                            except Exception:
                                pass
                            if not n.image.has_data:
                                missing.append(n.image.filepath)
        ad = o.animation_data
        if ad and ad.action:
            actions.add(ad.action.name)
    for a in bpy.data.actions:   # glTF/FBX put extra clips in the file even when unassigned
        if a.users or a.use_fake_user:
            actions.add(a.name)
    lo, hi = _geo_bounds(root)
    rep = {'arquivo': os.path.basename(p), 'tamanho_original_m': [round(v, 4) for v in dims0],
           'tamanho_na_cena_m': [round(v, 4) for v in (hi - lo)], 'objetos': len(new), 'triangulos': tris,
           'materiais': sorted(mats), 'texturas_faltando': sorted(set(missing)), 'rigs': rigs,
           'animacoes': [{'nome': a, 'quadros': [int(x) for x in bpy.data.actions[a].frame_range]}
                         for a in sorted(actions) if a in bpy.data.actions],
           'shape_keys': sorted(set(shapekeys))}
    root['asset'] = _json.dumps(rep, ensure_ascii=False)
    if missing:
        print('ESTUDIO_AVISO texturas faltando em ' + os.path.basename(p) + ': ' + ', '.join(sorted(set(missing))[:6]))
    return root


def asset_info(root):
    """The report import_model() stored on the parent empty, as a dict."""
    import json as _json
    return _json.loads(root.get('asset', '{}'))


def replace_materials(root, mat, keep=()):
    """Put one studio material on every mesh under root (e.g. a raw CAD/STL file with no materials), except
    objects whose name contains any string in keep."""
    for o in [root] + list(root.children_recursive):
        if o.type == 'MESH' and not any(k in o.name for k in keep):
            o.data.materials.clear()
            o.data.materials.append(mat)
    return mat


def shift_animation(root, frame, speed=1.0):
    """Move the animation that came inside an imported file so it starts at `frame` (and play it faster/slower)."""
    from . import motion as _mo
    for o in [root] + list(root.children_recursive):
        for owner in (o, getattr(o, 'data', None)):
            if owner is None or not getattr(owner, 'animation_data', None):
                continue
            fcs = _mo.fcurves(owner)
            if not fcs:
                continue
            f0 = min(kp.co.x for fc in fcs for kp in fc.keyframe_points)
            for fc in fcs:
                for kp in fc.keyframe_points:
                    for attr in ('co', 'handle_left', 'handle_right'):
                        v = getattr(kp, attr)
                        v.x = frame + (v.x - f0) / speed
                fc.update()
    return root


def image_plane(path, height=1.0, width=None, emissive=False, strength=1.0, location=(0, 0, 0), rotation=(90, 0, 0),
                name=None, coll=None, rough=0.5):
    """A picture the user sent (PNG with transparency, photo, poster, packaging flat, UI screenshot) as a plane
    with the image's own proportions, standing up facing -Y. emissive=True for screens/backlit signs."""
    img = bpy.data.images.load(os.path.abspath(path), check_existing=True)
    w_px, h_px = img.size[0] or 1, img.size[1] or 1
    if width and not height:
        height = width * h_px / w_px
    w = width or height * w_px / h_px
    bm = bmesh.new()
    res = bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co.x + 0.5, lp.vert.co.y + 0.5)
    for v in bm.verts:
        v.co.x *= w
        v.co.y *= height
    ob = mesh_object(name or os.path.splitext(os.path.basename(path))[0], bm, smooth=False)
    mat = M.image(path, rough=rough, emissive=emissive, strength=strength, name=ob.name)
    try:
        mat.surface_render_method = 'DITHERED'
    except Exception:
        pass
    return _finish(ob, mat, location, rotation, None, coll)


def package_box(size=(0.2, 0.08, 0.3), faces=None, color='#ffffff', radius=0.004, rough=0.45, location=(0, 0, 0),
                rotation=None, name='embalagem', coll=None, coat=0.0):
    """Packaging box with the user's artwork on each face. faces: {'front': img, 'back', 'left', 'right', 'top',
    'bottom'} (front faces -Y, the camera side). Faces without an image get `color`. The origin is the base centre
    (it sits on the floor at location z=0). Each image is stretched to its
    face: export the artwork per face at the face's proportions (from the dieline)."""
    faces = faces or {}
    ob = box(size, radius, 3, material=None, location=location, rotation=rotation, coll=coll, name=name)
    base = M.principled(name + '_base', color, rough, coat=coat)
    ob.data.materials.append(base)
    # projection per face from Generated coords (0..1 over the box): (u, v) axes for each side
    axes = {'front': ('X', 'Z', False), 'back': ('X', 'Z', True), 'right': ('Y', 'Z', False),
            'left': ('Y', 'Z', True), 'top': ('X', 'Y', False), 'bottom': ('X', 'Y', True)}
    normals = {'front': Vector((0, -1, 0)), 'back': Vector((0, 1, 0)), 'right': Vector((1, 0, 0)),
               'left': Vector((-1, 0, 0)), 'top': Vector((0, 0, 1)), 'bottom': Vector((0, 0, -1))}
    for side, img_path in faces.items():
        if side not in axes or not img_path:
            continue
        m = M.principled(f'{name}_{side}', '#ffffff', rough, coat=coat)
        tc = M.node(m, 'ShaderNodeTexCoord', (-1100, 300))
        sep = M.node(m, 'ShaderNodeSeparateXYZ', (-900, 300))
        M.wire(m, tc, 'Generated', sep, 'Vector')
        ua, va, flip = axes[side]
        uu = M.node(m, 'ShaderNodeMath', (-700, 380), operation='SUBTRACT')
        uu.inputs[0].default_value = 1.0
        M.wire(m, sep, ua, uu, 1)
        comb = M.node(m, 'ShaderNodeCombineXYZ', (-500, 300))
        if flip:
            M.wire(m, uu, 'Value', comb, 'X')
        else:
            M.wire(m, sep, ua, comb, 'X')
        M.wire(m, sep, va, comb, 'Y')
        t = M.node(m, 'ShaderNodeTexImage', (-300, 300))
        t.image = bpy.data.images.load(os.path.abspath(img_path), check_existing=True)
        t.interpolation = 'Cubic'
        t.extension = 'EXTEND'
        M.wire(m, comb, 'Vector', t, 'Vector')
        M.wire(m, t, 'Color', M._bsdf(m), 'Base Color')
        ob.data.materials.append(m)
        idx = len(ob.data.materials) - 1
        for pl in ob.data.polygons:
            if pl.normal.dot(normals[side]) > 0.9:
                pl.material_index = idx
    return ob
