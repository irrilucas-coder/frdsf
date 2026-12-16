"""Look at a 3D file the user sent, inside Blender (estudio.py inspect runs this).

    blender -b --factory-startup --python inspect_asset.py -- --file modelo.glb --out pasta [--samples 24]

Imports it at its own scale, prints ESTUDIO_ASSET {json report}, and renders 4 views (front, 3/4, side, top) on a
neutral studio so the agent SEES what it got: scale, orientation, materials, missing textures, rigs, animations.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import studio as st  # noqa: E402
from mathutils import Vector  # noqa: E402

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
A = dict(zip([a.lstrip('-') for a in argv[0::2]], argv[1::2]))
path = os.path.abspath(A['file'])
out = os.path.abspath(A.get('out', '.'))
os.makedirs(out, exist_ok=True)

st.new_scene(fps=30, frames=1, resolution=(720, 720), look='AgX - Base Contrast')
root = st.import_model(path, size=None, on_floor=True, center=True)
rep = st.asset_info(root)
lo, hi = st.shapes._geo_bounds(root)
d = hi - lo
rep['eixo_mais_longo'] = 'XYZ'[max(range(3), key=lambda i: d[i])]
rep['dica_escala'] = ('parece estar em centímetros/milímetros (enorme): use size= com a medida real'
                      if max(d) > 20 else 'muito pequeno: use size= com a medida real' if max(d) < 0.01 else 'ok')
print('ESTUDIO_ASSET ' + json.dumps(rep, ensure_ascii=False), flush=True)

# neutral studio sized to the object
s = max(max(d), 1e-3)
fl = st.floor(size=s * 40, color='#bdb8b0')
st.world_gradient('#c9d4e2', '#efece6', '#6f6a63', 0.7)
c = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, (lo.z + hi.z) / 2))
geo = [o for o in root.children_recursive if o.type in st.shapes.GEO_TYPES]
big = max((o for o in geo if o.type == 'MESH'), key=lambda o: max(o.dimensions), default=None)
st.three_point(target=big if big else c, distance=s * 3.0)
cam = st.camera('vista', lens=50, location=(0, -s * 3, s), target=c)
cam.data.clip_start = s * 0.001
cam.data.clip_end = s * 200
st.cycles(samples=int(A.get('samples', 24)))
sc = bpy.context.scene
sc.render.image_settings.file_format = 'PNG'
views = [('frente', (0, -1, 0.15)), ('tres_quartos', (0.8, -1, 0.45)), ('lado', (1, 0, 0.15)), ('cima', (0.15, -0.3, 1))]
for nm, direction in views:
    st.frame_objects(cam, geo or [root], margin=1.2, direction=direction)
    sc.render.filepath = os.path.join(out, f'vista_{nm}.png')
    bpy.ops.render.render(write_still=True)
    print('ESTUDIO_VIEW ' + sc.render.filepath, flush=True)
with open(os.path.join(out, 'asset.json'), 'w', encoding='utf-8') as fh:
    json.dump(rep, fh, ensure_ascii=False, indent=1)
