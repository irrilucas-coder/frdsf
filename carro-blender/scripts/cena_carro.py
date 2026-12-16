"""
Cena de teste: carro esportivo simples em estudio escuro.
Uso:
  blender -b --python scripts/cena_carro.py -f 1      # 1 frame
  blender -b --python scripts/cena_carro.py -a        # animacao completa
  blender -b --python scripts/cena_carro.py -a -- --preview
      # previa 960x540, menos samples, saida em frames/preview/
Saida: frames/frame_####.png
"""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PREVIEW = "--preview" in ARGS
FRAMES_DIR = os.path.join(ROOT, "frames", "preview" if PREVIEW else "")

FPS = 30
DURACAO_S = 10
ORBITA_GRAUS = 180  # quanto a camera gira em 10 s (orbita lenta)


# ---------------------------------------------------------------- limpeza
def limpar_cena():
    bpy.ops.wm.read_factory_settings(use_empty=True)


# ---------------------------------------------------------------- materiais
def mat_principled(nome, cor, metal=0.0, rough=0.5, coat=0.0, emissao=None):
    m = bpy.data.materials.new(nome)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*cor, 1.0)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat
    if emissao:
        b.inputs["Emission Color"].default_value = (*emissao, 1.0)
        b.inputs["Emission Strength"].default_value = 8.0
    return m


# ---------------------------------------------------------------- objetos
def caixa(nome, loc, escala, mat, bevel=0.08, segs=4):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.active_object
    o.name = nome
    o.scale = escala
    bpy.ops.object.transform_apply(scale=True)
    mod = o.modifiers.new("Bevel", "BEVEL")
    mod.width = bevel
    mod.segments = segs
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return o


def roda(nome, loc, mat_pneu, mat_aro):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=48, radius=0.36, depth=0.26, location=loc,
        rotation=(math.radians(90), 0, 0))
    p = bpy.context.active_object
    p.name = nome
    p.data.materials.append(mat_pneu)
    bev = p.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.05
    bev.segments = 3
    bpy.ops.object.shade_smooth()
    # aro
    lado = 1 if loc[1] > 0 else -1
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=48, radius=0.24, depth=0.04,
        location=(loc[0], loc[1] + lado * 0.12, loc[2]),
        rotation=(math.radians(90), 0, 0))
    a = bpy.context.active_object
    a.name = nome + "_aro"
    a.data.materials.append(mat_aro)
    bpy.ops.object.shade_smooth()


def criar_carro():
    pintura = mat_principled("Pintura", (0.6, 0.02, 0.02), metal=0.6, rough=0.25, coat=1.0)
    vidro = mat_principled("Vidro", (0.01, 0.01, 0.015), metal=0.0, rough=0.05)
    pneu = mat_principled("Pneu", (0.015, 0.015, 0.015), rough=0.8)
    aro = mat_principled("Aro", (0.8, 0.8, 0.82), metal=1.0, rough=0.2)
    farol = mat_principled("Farol", (1, 1, 1), emissao=(1.0, 0.95, 0.85))
    lanterna = mat_principled("Lanterna", (1, 0, 0), emissao=(1.0, 0.02, 0.02))

    # carroceria baixa e larga (eixo X = comprimento)
    caixa("Carroceria", (0, 0, 0.55), (2.2, 0.95, 0.25), pintura, bevel=0.2, segs=6)
    # capo inclinado / frente
    frente = caixa("Frente", (1.65, 0, 0.42), (0.6, 0.93, 0.14), pintura, bevel=0.12)
    frente.rotation_euler.y = math.radians(-6)
    # cabine (vidro) mais estreita e recuada
    cab = caixa("Cabine", (-0.25, 0, 0.98), (1.0, 0.75, 0.22), vidro, bevel=0.18, segs=6)
    cab.rotation_euler.y = math.radians(2)
    # aerofolio
    caixa("Aerofolio", (-2.05, 0, 1.08), (0.18, 0.9, 0.03), pintura, bevel=0.02)
    for y in (-0.6, 0.6):
        caixa(f"Suporte_{y}", (-2.0, y, 0.92), (0.05, 0.03, 0.14), pintura, bevel=0.01)
    # farois e lanternas
    for y in (-0.62, 0.62):
        caixa(f"Farol_{y}", (2.18, y, 0.55), (0.04, 0.2, 0.05), farol, bevel=0.02)
        caixa(f"Lanterna_{y}", (-2.2, y, 0.62), (0.03, 0.25, 0.04), lanterna, bevel=0.02)
    # rodas
    for x in (1.35, -1.35):
        for y in (0.88, -0.88):
            roda(f"Roda_{x}_{y}", (x, y, 0.36), pneu, aro)


def criar_chao():
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    chao = bpy.context.active_object
    chao.name = "Chao"
    chao.data.materials.append(
        mat_principled("ChaoPreto", (0.005, 0.005, 0.005), rough=0.06))


# ---------------------------------------------------------------- luzes
def luz_area(nome, loc, alvo, energia, tamanho, cor=(1, 1, 1), especular=1.0):
    d = bpy.data.lights.new(nome, "AREA")
    d.energy = energia
    d.specular_factor = especular
    d.size = tamanho
    d.color = cor
    o = bpy.data.objects.new(nome, d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    direcao = Vector(alvo) - Vector(loc)
    o.rotation_euler = direcao.to_track_quat("-Z", "Y").to_euler()
    return o


def criar_luzes():
    # 1) key: softbox grande, mais baixa e de lado; brilho especular
    #    reduzido para nao estourar o teto da cabine
    luz_area("Key", (4, -5, 5), (0, 0, 0.5), 900, 6, especular=0.35)
    # 2) rim: contorno por tras, levemente azulada
    #    especular baixo: era ela que estourava o teto da cabine
    luz_area("Rim", (-6, 4, 3), (0, 0, 0.6), 1200, 3, cor=(0.7, 0.8, 1.0), especular=0.25)
    # 3) fill: suave do lado oposto
    luz_area("Fill", (-2, -6, 2), (0, 0, 0.5), 300, 5, cor=(1.0, 0.9, 0.8))


# ---------------------------------------------------------------- camera
def criar_camera():
    total = FPS * DURACAO_S
    pivo = bpy.data.objects.new("Pivo", None)
    bpy.context.collection.objects.link(pivo)
    pivo.location = (0, 0, 0)

    alvo = bpy.data.objects.new("AlvoCamera", None)
    bpy.context.collection.objects.link(alvo)
    alvo.location = (0, 0, 0.6)

    cam_d = bpy.data.cameras.new("Camera")
    cam_d.lens = 45
    cam = bpy.data.objects.new("Camera", cam_d)
    bpy.context.collection.objects.link(cam)
    cam.parent = pivo
    cam.location = (7.5, -7.5, 2.2)
    c = cam.constraints.new("TRACK_TO")
    c.target = alvo
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    bpy.context.scene.camera = cam

    # orbita: gira o pivo em Z, interpolacao linear
    pivo.rotation_euler.z = 0
    pivo.keyframe_insert("rotation_euler", index=2, frame=1)
    pivo.rotation_euler.z = math.radians(ORBITA_GRAUS)
    pivo.keyframe_insert("rotation_euler", index=2, frame=total)
    for fc in pivo.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


# ---------------------------------------------------------------- render
def configurar_render():
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x = 1920
    s.render.resolution_y = 1080
    s.render.resolution_percentage = 100
    s.render.fps = FPS
    s.frame_start = 1
    s.frame_end = FPS * DURACAO_S
    s.render.image_settings.file_format = "PNG"
    s.render.filepath = os.path.join(FRAMES_DIR, "frame_####")

    e = s.eevee
    e.taa_render_samples = 64
    if PREVIEW:
        s.render.resolution_percentage = 50   # 960x540
        e.taa_render_samples = 16
    e.use_ssr = True              # reflexo no chao
    e.use_ssr_refraction = False
    e.ssr_quality = 1.0
    e.use_ssr_halfres = False     # reflexo em resolucao cheia (sem serrilhado)
    e.ssr_thickness = 0.5
    e.ssr_border_fade = 0.2
    e.ssr_firefly_fac = 5.0
    e.use_gtao = True             # oclusao de ambiente
    e.use_bloom = True            # brilho dos farois
    e.bloom_intensity = 0.03
    e.use_soft_shadows = True
    # sombras em alta resolucao: a padrao (512) deixava borda serrilhada
    # no brilho do chao
    e.shadow_cube_size = "4096"
    e.shadow_cascade_size = "4096"
    e.use_shadow_high_bitdepth = True

    # mundo quase preto
    w = bpy.data.worlds.new("Estudio")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.004, 0.004, 0.005, 1)
    s.world = w

    try:
        s.view_settings.view_transform = "AgX"
        s.view_settings.look = "AgX - Punchy"
    except TypeError:
        s.view_settings.view_transform = "Filmic"


def main():
    os.makedirs(FRAMES_DIR, exist_ok=True)
    limpar_cena()
    criar_chao()
    criar_carro()
    criar_luzes()
    criar_camera()
    configurar_render()


main()
