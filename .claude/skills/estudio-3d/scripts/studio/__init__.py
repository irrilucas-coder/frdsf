"""studio: build and animate Blender scenes from code, for Cycles renders.

    import studio as st
    st.new_scene(fps=30, seconds=6)
    st.cyclorama(color='#efe9e1')
    hero = st.box((1, 1, 1), 0.08, material=st.M.plastic('#ff6b4a'))
    cam = st.camera(lens=85, location=(0, -7, 2), target=(0, 0, 0.5), fstop=4)
    st.light_preset('produto', target=hero)
    st.mo.spring_to(hero, 'location', (0, 0, 2), (0, 0, 0), st.sec(0.5))
    st.cue(st.sec(0.9), 'thud')
    st.cycles(samples=128)
    st.finish()

Namespaces: M (materials), mo (motion), shot (camera moves), lights, character, cues, render.
Read references/03-blender-pipeline.md and 04-animacao.md in the skill for the full guide.
"""
import json
import os

from .core import *  # noqa: F401,F403  new_scene sec fps rgb kelvin collection link place empty bevel subsurf ...
from .shapes import (box, sphere, capsule, cylinder, cone, torus, blob, lathe, tube, plane, cyclorama, floor,  # noqa
                     text, svg_logo, import_model, asset_info, replace_materials, shift_animation, image_plane,
                     package_box, find_font)
from .lights import area, spot, point, sun, three_point, world_color, world_gradient, world_sky, world_hdri  # noqa
from .lights import preset as light_preset  # noqa
from .shot import camera, dof, frame_objects, cut, target_of  # noqa
from . import shot  # noqa  shot.dolly / orbit / push_in / crane / zoom / dolly_zoom / handheld / rack_focus / look
from . import materials as M  # noqa
from . import motion as mo  # noqa
from .motion import (E, key, keys, rot, hold, value_at, bake, move, tween, spring, spring_to, anticipate, squash, stretch,  # noqa
                     hop, drop, pop_in, pop_out, visible, delay, noise, breathe, turntable, follow_path, stagger,
                     on_twos, shape_key)
from . import character  # noqa
from .character import mascot, robot, roll, fur, look_at, eyes_then_body, blink, auto_blinks, wave, talk, idle, turn  # noqa
from . import render  # noqa
from .render import cycles, eevee, workbench, output, gpu, simplify  # noqa
from . import cues  # noqa
from .cues import cue, bed, music, audio  # noqa
from . import lights  # noqa

__version__ = '1.0.0'
_FINISHED = {'done': False}


def finish(blend=None, quiet=False):
    """End of every scene script: export the sound cues (cues.json), save the .blend, print a summary.
    The CLI (estudio.py build) calls it for you if the script forgets."""
    from .core import save, info
    import bpy
    path = save(blend)
    cues.export(os.path.splitext(path)[0] + '_cues.json')
    bpy.ops.wm.save_mainfile()
    _FINISHED['done'] = True
    data = info()
    data['blend'] = path
    if not quiet:
        print('ESTUDIO_INFO ' + json.dumps(data, ensure_ascii=False))
    return path
