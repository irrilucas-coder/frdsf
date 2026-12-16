"""Run a scene script inside Blender (background) with the studio package importable.

    blender -b --factory-startup --python-exit-code 3 --python bootstrap.py -- cena.py [--blend out.blend]

estudio.py build does this for you. The scene script runs with its own folder as the working directory, so
relative paths (logo.svg, audio/musica.mp3) just work. If it does not call studio.finish(), bootstrap does.
"""
import os
import runpy
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # .../scripts -> `import studio`

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if not argv:
    print('uso: blender -b --python bootstrap.py -- cena.py [--blend saida.blend]')
    sys.exit(2)
script = os.path.abspath(argv[0])
blend = None
if '--blend' in argv:
    blend = os.path.abspath(argv[argv.index('--blend') + 1])
os.environ['ESTUDIO_SCRIPT'] = script
os.environ['ESTUDIO_BLEND'] = blend or os.path.splitext(script)[0] + '.blend'
os.chdir(os.path.dirname(script))

import studio  # noqa: E402

try:
    runpy.run_path(script, run_name='__main__')
    if not studio._FINISHED['done']:
        studio.finish()
except SystemExit:
    raise
except Exception:
    traceback.print_exc()
    print('ESTUDIO_ERRO na cena: veja o traceback acima (linha do seu cena.py)')
    sys.exit(3)
