"""Render job, run inside Blender on a built .blend (estudio.py stills / preview / render / estimate do this).

    blender -b cena.blend --python job.py -- --mode stills --frames 1,40,80 --out render/stills
            [--engine cycles|eevee|workbench] [--samples 64] [--percent 50] [--noise 0.02]
            [--range 1-120] [--step 2] [--format PNG|JPEG|OPEN_EXR] [--transparent 0|1] [--simplify]
            [--motion-blur 0|1] [--gpu 0|1]

Modes: stills (listed frames), anim (a range, resumable: frames already on disk are skipped, so several machines
or processes can share one folder), estimate (render one frame at final settings and report time).
Prints ESTUDIO_FRAME <frame> <seconds> after each frame for progress bars.
"""
import os
import sys
import time
import json

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import studio  # noqa: E402

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
A = {}
i = 0
while i < len(argv):
    k = argv[i].lstrip('-')
    if i + 1 < len(argv) and not argv[i + 1].startswith('--'):
        A[k] = argv[i + 1]
        i += 2
    else:
        A[k] = '1'
        i += 1

sc = bpy.context.scene
mode = A.get('mode', 'stills')
out = os.path.abspath(A.get('out', '//render'))
os.makedirs(out, exist_ok=True)
engine = A.get('engine', 'cycles')
transparent = A.get('transparent')

# ---------------------------------------------------------------- engine overrides (the .blend keeps its own look)
if engine == 'eevee':
    studio.eevee(samples=int(A.get('samples', 32)), motion_blur=sc.render.use_motion_blur,
                 shutter=sc.render.motion_blur_shutter, transparent=sc.render.film_transparent)
elif engine == 'workbench':
    studio.workbench()
else:
    if sc.render.engine != 'CYCLES':
        studio.cycles()
    if A.get('gpu', '1') == '1':
        kind = studio.gpu()
        print('ESTUDIO_GPU', kind or 'CPU')
    if 'samples' in A:
        sc.cycles.samples = int(A['samples'])
    if 'noise' in A:
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.adaptive_threshold = float(A['noise'])
if 'percent' in A:
    sc.render.resolution_percentage = int(A['percent'])
if transparent is not None:
    sc.render.film_transparent = transparent == '1'
if 'motion-blur' in A:
    sc.render.use_motion_blur = A['motion-blur'] == '1'
if 'simplify' in A:
    studio.simplify(True)
fmt = A.get('format', 'PNG').upper()
studio.output(fmt=fmt, depth='16' if fmt == 'PNG' and mode != 'preview' else '8')
if fmt == 'PNG' and A.get('depth'):
    sc.render.image_settings.color_depth = A['depth']

stats = {'frames': [], 'engine': sc.render.engine, 'samples': sc.cycles.samples if sc.render.engine == 'CYCLES' else None,
         'resolution': [sc.render.resolution_x * sc.render.resolution_percentage // 100,
                        sc.render.resolution_y * sc.render.resolution_percentage // 100]}
ext = {'PNG': 'png', 'JPEG': 'jpg', 'OPEN_EXR': 'exr'}[fmt]


def render_frame(f, path):
    sc.frame_set(f)
    sc.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    stats['frames'].append([f, round(dt, 2)])
    print(f'ESTUDIO_FRAME {f} {dt:.2f}', flush=True)
    return dt


if mode == 'stills':
    frames = [int(x) for x in A.get('frames', str(sc.frame_start)).split(',') if x.strip()]
    for f in frames:
        render_frame(f, os.path.join(out, f'still_{f:05d}.{ext}'))
elif mode == 'estimate':
    f = int(A.get('frames', (sc.frame_start + sc.frame_end) // 2))
    render_frame(f, os.path.join(out, f'estimate_{f:05d}.{ext}'))   # first frame includes BVH/kernel warm-up
    dt = render_frame(f, os.path.join(out, f'estimate_{f:05d}.{ext}'))
    n = sc.frame_end - sc.frame_start + 1
    stats['estimate'] = {'seconds_per_frame': round(dt, 2), 'frames': n, 'total_minutes': round(dt * n / 60, 1)}
else:  # anim: a range, resumable
    r = A.get('range')
    f0, f1 = (int(x) for x in r.split('-')) if r else (sc.frame_start, sc.frame_end)
    step = int(A.get('step', 1))
    for f in range(f0, f1 + 1, step):
        p = os.path.join(out, f'frame_{f:05d}.{ext}')
        if os.path.exists(p) and os.path.getsize(p) > 0 and A.get('overwrite') != '1':
            print(f'ESTUDIO_SKIP {f}', flush=True)
            continue
        lock = p + '.lock'
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)   # another worker owns this frame
            os.close(fd)
        except FileExistsError:
            if time.time() - os.path.getmtime(lock) < 3600:
                continue
        try:
            render_frame(f, p)
        finally:
            try:
                os.remove(lock)
            except OSError:
                pass

with open(os.path.join(out, f'job_{mode}.json'), 'w', encoding='utf-8') as fh:
    json.dump(stats, fh, indent=1)
print('ESTUDIO_DONE ' + json.dumps(stats.get('estimate', {'frames': len(stats['frames'])})), flush=True)
