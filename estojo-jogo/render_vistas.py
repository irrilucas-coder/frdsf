"""Imagens de apresentação do estojo (rodar: blender -b --python render_vistas.py)."""
import bpy, math, os
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(AQUI, 'stl')
OUT = os.path.join(AQUI, 'imagens')
os.makedirs(OUT, exist_ok=True)
H = 7.0

def limpar():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def mat(nome, cor, rough=0.35, alpha=1.0, trans=0.0):
    m = bpy.data.materials.new(nome); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*cor, 1)
    b.inputs['Roughness'].default_value = rough
    if trans:
        b.inputs['Transmission Weight'].default_value = trans
    return m

def importar(nome, material):
    bpy.ops.wm.stl_import(filepath=os.path.join(STL, nome + '.stl'))
    o = bpy.context.selected_objects[0]
    o.scale = (0.01, 0.01, 0.01)          # mm -> cena em "cm" para a luz ficar simples
    o.data.materials.append(material)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
    return o

def disco(cx, cy, z):
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=0.60, depth=0.012, location=(cx * .01, cy * .01, z * .01))
    d = bpy.context.object
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.075, depth=0.05, location=d.location)
    furo = bpy.context.object
    mod = d.modifiers.new('f', 'BOOLEAN'); mod.object = furo; mod.operation = 'DIFFERENCE'
    bpy.context.view_layer.objects.active = d; bpy.ops.object.modifier_apply(modifier='f')
    bpy.data.objects.remove(furo)
    m = mat('disco', (0.85, 0.86, 0.9), rough=0.08); m.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 1
    d.data.materials.append(m)
    return d

def placa(nome, x, y, z, w, h, e, cor):
    bpy.ops.mesh.primitive_cube_add(location=(x * .01, y * .01, z * .01))
    o = bpy.context.object; o.scale = (w * .005, h * .005, e * .005)
    o.data.materials.append(mat(nome, cor, rough=0.6))
    return o

def cena_base():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.9, 0.9, 0.92, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.001))
    bpy.context.object.data.materials.append(mat('chao', (0.75, 0.76, 0.78), rough=0.5))
    for loc, en, sz in [((-3, -3, 5), 900, 4), ((4, 2, 4), 350, 3), ((0, 5, 2), 200, 2)]:
        bpy.ops.object.light_add(type='AREA', location=loc)
        l = bpy.context.object; l.data.energy = en; l.data.size = sz
        l.rotation_euler = (Vector((0.67, 0.85, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

def camera(loc, alvo, lente=50):
    bpy.ops.object.camera_add(location=loc)
    c = bpy.context.object; c.data.lens = lente
    c.rotation_euler = (Vector(alvo) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = c

def render(nome):
    bpy.context.scene.render.filepath = os.path.join(OUT, nome)
    bpy.ops.render.render(write_still=True)

PLAST = (0.04, 0.045, 0.05)   # preto fosco (cor escolhida pelo cliente)

# 1) aberto, com disco, manual e chaveiro
limpar(); cena_base()
m = mat('plast', PLAST, rough=0.45)
importar('estojo_base', m); importar('estojo_tampa', m)
disco(0.45 + 67.5, 88.5, 1.6 + 1.2 + 0.6)
placa('manual', -0.45 - 67.5, 85.5, 1.6 + 1.0, 118, 160, 2.0, (0.92, 0.9, 0.85))
ch = importar('chaveiro', mat('chav', (0.85, 0.15, 0.35), rough=0.4))
ch.rotation_euler = (0, 0, math.radians(90))
ch.location = ((0.45 + 67.5 + 15.6) * .01, 4.6 * .01, 1.7 * .01)
camera((0.2, -2.6, 2.7), (0.0, 0.85, 0.0), 45)
render('01_aberto.png')

# 2) fechado
limpar(); cena_base()
m = mat('plast', PLAST, rough=0.45)
b = importar('estojo_base', m); t = importar('estojo_tampa', m)
bpy.context.scene.cursor.location = (0, 0, H * .01)
t.select_set(True); bpy.context.view_layer.objects.active = t
bpy.ops.object.select_all(action='DESELECT'); t.select_set(True)
bpy.context.scene.tool_settings.transform_pivot_point = 'CURSOR'
t.rotation_euler = (0, math.radians(180), 0); t.location = (0, 0, 2 * H * .01)
placa('capa', 0.45 + 67.5, 85.5, 14.05, 128, 160, 0.1, (0.95, 0.35, 0.55))
camera((2.6, -1.9, 1.5), (0.68, 0.85, 0.05), 50)
render('02_fechado.png')

# 3) detalhe do encaixe do disco e da trava
limpar(); cena_base()
m = mat('plast', PLAST, rough=0.45)
importar('estojo_base', m)
camera((0.68, 0.15, 0.95), (0.68, 0.75, 0.0), 50)
render('03_detalhe_base.png')
