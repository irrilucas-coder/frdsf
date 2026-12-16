#!/usr/bin/env python3
"""estudio.py - one command line for the whole film pipeline (Python 3.8+, standard library only).

  python estudio.py doctor [--blender CAMINHO] [--save]     check Blender/GPU/ffmpeg/Node/Chrome (run first)
  python estudio.py new meu_video [--from mascote|produto|explicativo|vazio]   project folder from a template
  python estudio.py inspect arquivo_ou_pasta [...] [--out pasta]   look at the USER'S assets (3D model, image,
                                                             SVG, video, audio, font, PBR folder): report + views
  python estudio.py build cena.py                            run the scene script -> cena.blend + cena_cues.json
  python estudio.py stills cena.py --seconds 0.5,2,3.5       Cycles stills for approval (+ contact sheet)
  python estudio.py preview cena.py [--engine cycles|eevee|workbench] [--percent 50] [--samples 16] [--range 1-300]
                                                             whole film, fast, with sound -> render/preview.mp4
  python estudio.py estimate cena.py                         seconds per final frame and total render time
  python estudio.py render cena.py [--samples 128] [--range 1-120] [--percent 100]
                                                             final frames (resumable) + sound + render/final.mp4
  python estudio.py sound cena.py|cena_cues.json             synthesize the effects track (SOUND kit, no files)
  python estudio.py mix --cues cena_cues.json [--sfx sfx.wav] [--music m.mp3 --music-db -10] [--voice vo.wav]
                                                             mix + duck + loudness (-14 LUFS) -> mix.wav
  python estudio.py assemble --frames render/frames --audio mix.wav --out final.mp4 [--overlay titulo.mov@1.5]
  python estudio.py qa render/final.mp4                      checks + contact sheet (look at it!)
  python estudio.py sheet pasta_ou_video                     contact sheet only
  python estudio.py voz roteiro.txt --split --out audio/vg.wav   guide voice per line (OS synthesizer, offline)
  python estudio.py animatic plano.json [--out animatic.mp4]  draft film: stills/clips + guide voice + music, labelled
  python estudio.py three --style estilo.js --out video.mp4  three.js engine (passes args to render_threejs.mjs)

Conventions: run from anywhere; paths are relative to where you run. A project folder holds cena.py, audio/,
render/ (stills, preview_frames, frames, *.mp4). Nothing is downloaded or paid for by this tool.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
STUDIO = os.path.join(HERE, 'studio')
CONFIG = os.path.join(os.path.expanduser('~'), '.config', 'estudio-3d', 'config.json')
IS_WIN = sys.platform.startswith('win')
TTY = sys.stdout.isatty()


# ============================================================================================== utilities
def say(*a):
    print(*a, flush=True)


def die(msg, code=1):
    print('ERRO: ' + msg, file=sys.stderr, flush=True)
    sys.exit(code)


def load_config():
    try:
        with open(CONFIG, encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:
        return {}


def save_config(cfg):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, 'w', encoding='utf-8') as fh:
        json.dump(cfg, fh, indent=1)


def fmt_t(s):
    s = int(round(s))
    return f'{s // 3600}h{(s % 3600) // 60:02d}m' if s >= 3600 else (f'{s // 60}m{s % 60:02d}s' if s >= 60 else f'{s}s')


def version_key(path):
    m = re.findall(r'(\d+)\.(\d+)', path)
    return tuple(int(x) for x in m[-1]) if m else (0, 0)


def find_blender(explicit=None):
    cands = [explicit, os.environ.get('BLENDER_BIN'), os.environ.get('BLENDER'), load_config().get('blender'),
             shutil.which('blender')]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    home = os.path.expanduser('~')
    pats = []
    if IS_WIN:
        for base in [os.environ.get('PROGRAMFILES', 'C:/Program Files'), os.environ.get('PROGRAMFILES(X86)', ''),
                     os.environ.get('LOCALAPPDATA', '')]:
            if base:
                pats += [os.path.join(base, 'Blender Foundation', '*', 'blender.exe'), os.path.join(base, 'Blender*', 'blender.exe'),
                         os.path.join(base, 'Steam', 'steamapps', 'common', 'Blender', 'blender.exe')]
        pats += [os.path.join(home, '*', 'blender*', 'blender.exe'), os.path.join(home, 'Documents', '*', 'Blender*', 'blender.exe'),
                 os.path.join(home, 'Documents', '*', '*', 'blender.exe'), os.path.join(home, 'Desktop', '*', 'blender.exe'),
                 os.path.join(home, 'Downloads', 'blender*', 'blender.exe')]
        pats += [f'{d}:/*/blender.exe' for d in 'CDE'] + [f'{d}:/*/*/blender.exe' for d in 'CDE']
    elif sys.platform == 'darwin':
        pats += ['/Applications/Blender*.app/Contents/MacOS/Blender', os.path.join(home, 'Applications', 'Blender*.app', 'Contents', 'MacOS', 'Blender')]
    else:
        pats += ['/usr/bin/blender', '/usr/local/bin/blender', '/snap/bin/blender', '/opt/blender*/blender',
                 os.path.join(home, 'blender*', 'blender'), os.path.join(home, 'Downloads', 'blender*', 'blender')]
    found = []
    for p in pats:
        found += [f for f in glob.glob(p) if os.path.isfile(f)]
    if found:
        return sorted(set(found), key=version_key, reverse=True)[0]
    return None


def need(tool):
    p = shutil.which(tool)
    if not p:
        die(f'{tool} não encontrado no PATH. Rode: python estudio.py doctor')
    return p


def blender_or_die(args):
    b = find_blender(getattr(args, 'blender', None))
    if not b:
        die('Blender não encontrado. Instale o Blender 4.2+ (blender.org) e rode: python estudio.py doctor --blender CAMINHO --save')
    return b


NOISE = re.compile(r'^(\d\d:\d\d:\d\d \| INFO|Read |\d\d:\d\d\.\d+ +(reports|blend|cycles|gpu|render|bke|wm|lib)\b|Blender \d|Blender quit|Info: Saved|Fra:\d|'
                   r'Saved: |Time: |Writing: |Append |Reading |Warning: |.*HIPEW|.*Remaining|.*Sample \d|.*Updating|.*Loading render kernels|.*Synchroniz|.*Rendering|.*Finished|.*Denois)')


def run_blender(args_list, blender, on_line=None, show=True, env=None):
    """Run Blender, stream its output; hide the chatty lines, keep errors, prints and ESTUDIO_* markers."""
    cmd = [blender] + args_list
    e = dict(os.environ)
    if env:
        e.update(env)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8',
                         errors='replace', env=e)
    tail = []
    for line in p.stdout:
        line = line.rstrip('\n')
        tail.append(line)
        tail = tail[-80:]
        if on_line and on_line(line):
            continue
        if show and line.strip() and not NOISE.match(line) and not line.startswith('ESTUDIO_'):
            say('  | ' + line)
    p.wait()
    if p.returncode != 0:
        say('\n'.join('  ! ' + x for x in tail[-30:]))
        die(f'Blender saiu com código {p.returncode}')
    return p.returncode


def project_dir(target):
    return os.path.dirname(os.path.abspath(target))


def render_dir(blend):
    """Where a scene's outputs go: <projeto>/render for cena.py, <projeto>/render/<nome> for any other script
    (several scripts in one folder, e.g. one per era, never overwrite each other's frames)."""
    stem = os.path.splitext(os.path.basename(blend))[0]
    base = os.path.join(project_dir(blend), 'render')
    return base if stem == 'cena' else os.path.join(base, stem)


def scene_info(blend):
    p = os.path.splitext(blend)[0] + '_info.json'
    if os.path.isfile(p):
        with open(p, encoding='utf-8') as fh:
            return json.load(fh)
    return {}


# ============================================================================================== doctor / new
def cmd_doctor(args):
    ok = True
    say(f'Python {sys.version.split()[0]}  ({sys.executable})')
    b = find_blender(args.blender)
    if b:
        out = subprocess.run([b, '-b', '--factory-startup', '--python-expr',
                              'import bpy,json\n'
                              'p=bpy.context.preferences.addons["cycles"].preferences\nr={}\n'
                              'for t in ["OPTIX","CUDA","HIP","METAL","ONEAPI"]:\n'
                              '  try:\n    p.compute_device_type=t; p.get_devices(); r[t]=[d.name for d in p.devices if d.type==t]\n'
                              '  except Exception: pass\n'
                              'print("DOCTOR"+json.dumps({"v":bpy.app.version_string,"gpu":r}))'],
                             capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
        m = re.search(r'DOCTOR(\{.*\})', out.stdout)
        if m:
            d = json.loads(m.group(1))
            gpus = {k: v for k, v in d['gpu'].items() if v}
            say(f'Blender {d["v"]}  ({b})')
            say('  GPU Cycles: ' + (', '.join(f'{k}: {", ".join(v)}' for k, v in gpus.items()) or 'NENHUMA (render na CPU: lento; considere a nuvem)'))
            if tuple(int(x) for x in d['v'].split('.')[:2]) < (4, 2):
                say('  AVISO: use Blender 4.2 ou mais novo (a skill usa a API 4.2+/5.x)')
                ok = False
        else:
            say(f'Blender em {b} não respondeu:\n{out.stdout[-800:]}{out.stderr[-800:]}')
            ok = False
        if args.save:
            cfg = load_config()
            cfg['blender'] = b
            save_config(cfg)
            say(f'  caminho salvo em {CONFIG}')
    else:
        say('Blender: NÃO ENCONTRADO -> instale (blender.org, gratuito) ou rode doctor --blender CAMINHO --save')
        ok = False
    for tool in ('ffmpeg', 'ffprobe', 'node'):
        p = shutil.which(tool)
        if p:
            v = subprocess.run([tool, '-version' if tool != 'node' else '--version'], capture_output=True, text=True).stdout.splitlines()[0]
            say(f'{tool}: {v[:70]}')
        else:
            say(f'{tool}: NÃO ENCONTRADO' + (' (obrigatório para montar o vídeo)' if tool != 'node' else ' (opcional: som sintetizado e motor three.js; Node 22+)'))
            ok = ok and tool == 'node'
    chrome = None
    for c in [os.environ.get('CHROME_PATH'),
              os.path.join(os.environ.get('PROGRAMFILES', ''), 'Google/Chrome/Application/chrome.exe'),
              os.path.join(os.environ.get('PROGRAMFILES(X86)', ''), 'Microsoft/Edge/Application/msedge.exe'),
              os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Google/Chrome/Application/chrome.exe'),
              '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium',
              '/usr/bin/chromium-browser']:
        if c and os.path.isfile(c):
            chrome = c
            break
    say(f'Chrome/Edge: {chrome or "não encontrado (opcional: som sintetizado e motor three.js)"}')
    try:
        import PIL  # noqa
        say('Pillow: ok (folhas de contato com rótulos)')
    except ImportError:
        say('Pillow: ausente (opcional: pip install pillow; sem ele as folhas de contato saem sem rótulos)')
    say('\nTUDO PRONTO' if ok else '\nFALTA ALGO (veja acima)')
    return 0 if ok else 1


def cmd_new(args):
    src = os.path.join(SKILL, 'assets', 'templates', 'projeto')
    dst = os.path.abspath(args.name)
    if os.path.exists(dst) and os.listdir(dst):
        die(f'{dst} já existe e não está vazia')
    shutil.copytree(src, dst, dirs_exist_ok=True)
    scene_src = os.path.join(SKILL, 'assets', 'templates', f'cena_{args.template}.py')
    if not os.path.isfile(scene_src):
        die('modelo desconhecido: ' + args.template + ' (mascote | produto | explicativo | vazio)')
    shutil.copy(scene_src, os.path.join(dst, 'cena.py'))
    for d in ('audio', 'render', 'referencias', 'assets'):
        os.makedirs(os.path.join(dst, d), exist_ok=True)
    say(f'projeto criado em {dst}\n'
        f'  0. arquivos do usuário: assets/ (para USAR no filme), referencias/ (só para olhar), audio/ (som);\n'
        f'     se houver algum: python "{os.path.abspath(__file__)}" inspect {os.path.join(args.name, "assets")}\n'
        f'  1. preencha briefing.md e roteiro.md\n  2. edite cena.py\n  3. python "{os.path.abspath(__file__)}" stills {os.path.join(args.name, "cena.py")} --count 6')


# ============================================================================================== build & renders
def build(target, blender, quiet=False):
    """.py -> build (always, it takes seconds) -> .blend. A .blend passes through."""
    if target.lower().endswith('.blend'):
        return os.path.abspath(target)
    script = os.path.abspath(target)
    if not os.path.isfile(script):
        die('não encontrei ' + script)
    blend = os.path.splitext(script)[0] + '.blend'
    info = {}

    def grab(line):
        if line.startswith('ESTUDIO_INFO '):
            info.update(json.loads(line[len('ESTUDIO_INFO '):]))
            return True
        return False
    t = time.time()
    run_blender(['-b', '--factory-startup', '--python-exit-code', '3', '--python', os.path.join(STUDIO, 'bootstrap.py'),
                 '--', script, '--blend', blend], blender, grab)
    if info:
        with open(os.path.splitext(blend)[0] + '_info.json', 'w', encoding='utf-8') as fh:
            json.dump(info, fh, indent=1, ensure_ascii=False)
    if not quiet:
        say(f'cena montada em {time.time() - t:.1f}s -> {blend}')
        if info:
            say(f'  {info["seconds"]:.2f}s · {info["fps"]:g} fps · quadros {info["frames"][0]}-{info["frames"][1]} · '
                f'{info["resolution"][0]}x{info["resolution"][1]} · câmera {info["camera"]} · luzes {len(info["lights"])} · '
                f'motor {info["engine"]} {info.get("samples") or ""}')
            if info.get('no_material'):
                say('  AVISO: objetos sem material: ' + ', '.join(info['no_material']))
            if not info.get('camera'):
                say('  AVISO: cena sem câmera ativa')
    return blend


def job(blend, blender, mode, out, extra, label='quadro', total=None):
    """Run studio/job.py on a .blend with a live progress line."""
    done = {'n': 0, 'secs': [], 'gpu': None, 'est': None}
    t0 = time.time()

    def on(line):
        if line.startswith('ESTUDIO_FRAME'):
            _, f, s = line.split()
            done['n'] += 1
            done['secs'].append(float(s))
            if total:
                avg = sum(done['secs'][-10:]) / len(done['secs'][-10:])
                left = (total - done['n']) * avg
                msg = f'  {label} {done["n"]}/{total} (f{f})  {float(s):.1f}s/quadro  falta ~{fmt_t(left)}'
                if TTY:
                    sys.stdout.write('\r' + msg + '     ')
                    sys.stdout.flush()
                else:   # agents read a pipe: ~10 lines per job, not one per frame
                    step = max(1, total // 10)
                    if done['n'] == 1 or done['n'] % step == 0 or done['n'] == total:
                        say(msg)
            else:
                say(f'  {label} f{f}  {float(s):.1f}s')
            return True
        if line.startswith('ESTUDIO_GPU'):
            done['gpu'] = line.split()[1]
            say(f'  GPU: {done["gpu"]}')
            return True
        if line.startswith('ESTUDIO_DONE'):
            done['est'] = json.loads(line[len('ESTUDIO_DONE '):])
            return True
        if line.startswith('ESTUDIO_SKIP'):
            done['n'] += 1
            return True
        return False
    run_blender(['-b', blend, '--python-exit-code', '3', '--python', os.path.join(STUDIO, 'job.py'), '--',
                 '--mode', mode, '--out', out] + extra, blender, on)
    if total and TTY:
        sys.stdout.write('\n')
    done['wall'] = time.time() - t0
    return done


def frames_from(args, info):
    f0, f1 = info.get('frames', [1, 1])
    fps = info.get('fps', 30)
    if args.frames:
        return [int(x) for x in args.frames.split(',') if x.strip()]
    if args.seconds:
        return [f0 + int(round(float(x) * fps)) for x in args.seconds.split(',') if x.strip()]
    n = args.count or 6
    return [int(round(f0 + (i + 0.5) * (f1 - f0 + 1) / n)) for i in range(n)]


def cmd_build(args):
    build(args.target, blender_or_die(args))


def cmd_stills(args):
    b = blender_or_die(args)
    blend = build(args.target, b)
    info = scene_info(blend)
    frames = frames_from(args, info)
    out = os.path.abspath(args.out or os.path.join(render_dir(blend), 'stills'))
    os.makedirs(out, exist_ok=True)
    extra = ['--frames', ','.join(map(str, frames)), '--engine', args.engine, '--percent', str(args.percent)]
    if args.samples:
        extra += ['--samples', str(args.samples)]
    elif args.engine == 'cycles':
        extra += ['--samples', '64']
    say(f'stills {frames} · {args.engine} · {args.percent}%')
    job(blend, b, 'stills', out, extra, 'still')
    files = [os.path.join(out, f'still_{f:05d}.png') for f in frames]
    sheet = os.path.join(out, 'folha_stills.jpg')
    contact_sheet([f for f in files if os.path.isfile(f)], sheet, cols=min(4, len(files)), fps=info.get('fps', 30),
                  title=f'{os.path.basename(blend)} · stills')
    say(f'stills em {out}\nfolha de contato: {sheet}   <- OLHE esta imagem antes de seguir')


def cmd_estimate(args):
    b = blender_or_die(args)
    blend = build(args.target, b)
    out = os.path.join(render_dir(blend), 'estimate')
    extra = []
    if args.samples:
        extra += ['--samples', str(args.samples)]
    if args.percent:
        extra += ['--percent', str(args.percent)]
    r = job(blend, b, 'estimate', out, extra, 'teste')
    e = r.get('est') or {}
    if e:
        say(f'\n{e["seconds_per_frame"]:.1f} s/quadro x {e["frames"]} quadros = ~{fmt_t(e["seconds_per_frame"] * e["frames"])} nesta máquina')
        if e['seconds_per_frame'] * e['frames'] > 4 * 3600:
            say('  Longo. Opções: menos samples (+ denoise), --percent 75, simplificar pelos/vidro, ou render na nuvem '
                '(assets/templates/modal_render.py; custa dinheiro: PERGUNTE ao usuário antes).')


def cmd_preview(args):
    b = blender_or_die(args)
    blend = build(args.target, b)
    info = scene_info(blend)
    proj = project_dir(blend)
    out = os.path.abspath(args.out or os.path.join(render_dir(blend), 'preview_frames'))
    if os.path.isdir(out):
        for f in glob.glob(os.path.join(out, 'frame_*')):
            os.remove(f)
    os.makedirs(out, exist_ok=True)
    s0, s1 = info.get('frames', [1, 1])
    f0, f1 = s0, s1
    if args.range:  # filmes longos: prévia por partes (o som acompanha o trecho)
        f0, f1 = (int(x) for x in args.range.split('-'))
        f0, f1 = max(f0, s0), min(f1, s1)
    total = len(range(f0, f1 + 1, args.step))
    extra = ['--engine', args.engine, '--percent', str(args.percent), '--format', 'JPEG', '--step', str(args.step),
             '--range', f'{f0}-{f1}']
    if args.engine == 'cycles':
        extra += ['--samples', str(args.samples or 16), '--noise', '0.05', '--simplify']
    elif args.samples:
        extra += ['--samples', str(args.samples)]
    say(f'prévia: {total} quadros · {args.engine} · {args.percent}% · passo {args.step}')
    r = job(blend, b, 'anim', out, extra, 'quadro', total)
    if args.step > 1:  # hold rendered frames to keep timing
        for f in range(f0, f1 + 1):
            p = os.path.join(out, f'frame_{f:05d}.jpg')
            if not os.path.isfile(p):
                src = os.path.join(out, f'frame_{f - (f - f0) % args.step:05d}.jpg')
                if os.path.isfile(src):
                    shutil.copy(src, p)
    audio = None
    if not args.no_sound:
        audio = make_audio(blend, info, proj, quiet=True)
    tag = f'_{f0}-{f1}' if args.range else ''
    mp4 = os.path.join(render_dir(blend), f'preview{tag}.mp4')
    assemble(out, info.get('fps', 30), mp4, audio, crf=23, preset='veryfast', start=s0)
    sheet = os.path.join(render_dir(blend), f'folha_preview{tag}.jpg')
    contact_sheet(sorted(glob.glob(os.path.join(out, 'frame_*.jpg'))), sheet, count=12, cols=4, fps=info.get('fps', 30),
                  title='prévia')
    say(f'prévia: {mp4}  ({fmt_t(r["wall"])})\nfolha de contato: {sheet}   <- OLHE antes do render final')


def cmd_render(args):
    b = blender_or_die(args)
    blend = build(args.target, b)
    info = scene_info(blend)
    proj = project_dir(blend)
    out = os.path.abspath(args.out or os.path.join(render_dir(blend), 'frames'))
    os.makedirs(out, exist_ok=True)
    f0, f1 = info.get('frames', [1, 1])
    if args.range:
        f0, f1 = (int(x) for x in args.range.split('-'))
    extra = ['--range', f'{f0}-{f1}', '--percent', str(args.percent), '--format', args.format]
    if args.samples:
        extra += ['--samples', str(args.samples)]
    if args.noise:
        extra += ['--noise', str(args.noise)]
    if args.transparent:
        extra += ['--transparent', '1']
    if args.overwrite:
        extra += ['--overwrite', '1']
    total = f1 - f0 + 1
    say(f'render final: quadros {f0}-{f1} · {args.percent}% · {args.format} -> {out}  (retomável: quadros prontos são pulados)')
    r = job(blend, b, 'anim', out, extra, 'quadro', total)
    say(f'render: {fmt_t(r["wall"])}')
    if args.no_video or args.format.upper() == 'OPEN_EXR':
        return
    audio = None if args.no_sound else make_audio(blend, info, proj)
    s0, s1 = info.get('frames', [1, 1])
    _, first, n, _ = detect_frames(out)
    name = 'final.mp4'
    if n < s1 - s0 + 1:   # only part of the film is on disk: never call it final
        name = f'parcial_{first}-{first + n - 1}.mp4'
        say(f'  atenção: {n} de {s1 - s0 + 1} quadros prontos; montando só o trecho ({name}). O volume (LUFS) de um '
            'trecho não é o do filme: confira o volume no filme inteiro.')
    mp4 = os.path.abspath(args.mp4 or os.path.join(render_dir(blend), name))
    assemble(out, info.get('fps', 30), mp4, audio, crf=args.crf, start=s0, transparent=args.transparent)
    say(f'vídeo: {mp4}\nAgora: python {os.path.relpath(__file__)} qa {os.path.relpath(mp4)}')


# ============================================================================================== sound & mix
def node_script(name):
    return os.path.join(HERE, 'threejs', name)


def synth(cues_json, out_wav, quiet=False):
    """Effects/beds/music from a cue sheet via the SOUND kit (Node + headless Chrome)."""
    if not shutil.which('node'):
        say('  som sintetizado pulado: Node não encontrado (instale Node 22+)')
        return None
    with open(cues_json, encoding='utf-8') as fh:
        data = json.load(fh)
    if not data.get('cues'):
        return None
    r = subprocess.run(['node', node_script('render_sound.mjs'), cues_json, '--out', out_wav], capture_output=True,
                       text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        say('  AVISO: som sintetizado falhou:\n' + (r.stderr or r.stdout)[-1500:])
        return None
    if not quiet:
        say('  ' + r.stdout.strip())
    return out_wav


def synth_stems(data, folder, quiet=False):
    """Synthesize the cue sheet as two stems: effects, and music + ambience beds (so the music bus can duck under a
    voice). Returns (sfx_wav or None, music_wav or None)."""
    cues = data.get('cues') or []
    is_bed = [('music' in c) or ('bed' in c) for c in cues]
    voice = any(f.get('role') == 'voice' for f in data.get('files', []))
    groups = ([('sfx', [c for c, m in zip(cues, is_bed) if not m]), ('musica', [c for c, m in zip(cues, is_bed) if m])]
              if voice and any(is_bed) else [('sfx', cues)])
    out = {}
    for name, sub in groups:
        if not sub:
            continue
        cj = os.path.join(folder, f'_{name}_cues.json')
        with open(cj, 'w', encoding='utf-8') as fh:
            json.dump(dict(data, cues=sub), fh, ensure_ascii=False)
        out[name] = synth(cj, os.path.join(folder, f'{name}.wav'), quiet)
        try:
            os.remove(cj)
        except OSError:
            pass
    return out.get('sfx'), out.get('musica')


def make_audio(blend, info, proj, quiet=False):
    cues_json = os.path.splitext(blend)[0] + '_cues.json'
    if not os.path.isfile(cues_json):
        return None
    with open(cues_json, encoding='utf-8') as fh:
        data = json.load(fh)
    if not data.get('cues') and not data.get('files'):
        return None
    sfx, mus = synth_stems(data, render_dir(blend), quiet) if data.get('cues') else (None, None)
    out = os.path.join(render_dir(blend), 'mix.wav')
    mix(data, sfx, out, base=os.path.dirname(blend), music_stem=mus, quiet=quiet)
    return out


def ffmpeg(args_list, quiet=True):
    r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-y'] + args_list, capture_output=True, text=True, encoding='utf-8',
                       errors='replace')
    if r.returncode != 0:
        die('ffmpeg falhou:\n' + r.stderr[-2500:])
    return r.stderr


def mix(data, sfx, out, base='.', music=None, music_db=-10.0, music_at=0.0, voice=None, voice_at=0.0, voice_db=0.0,
        lufs=-14.0, duck=True, quiet=False, music_stem=None):
    """Mix sfx + audio files (music/voice/sfx at their times) + optional music/voice; duck music under voice;
    two-pass loudness normalisation to `lufs` (-14 LUFS = YouTube/Instagram/TikTok), true peak -1.5 dB."""
    need('ffmpeg')
    dur = float(data.get('duration', 0)) if data else 0.0
    inputs, chains, buses = [], [], {'music': [], 'voice': [], 'sfx': []}

    def add(path, t, gain_db, role, fade_in=0.0, fade_out=0.0, trim=0.0):
        i = len(inputs) // 2   # each input is two list items ('-i', path)
        inputs.extend(['-i', path])
        ch = f'[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo'
        if trim:
            ch += f',atrim=start={trim},asetpts=PTS-STARTPTS'
        if fade_in:
            ch += f',afade=t=in:d={fade_in}'
        if fade_out and dur:
            ch += f',afade=t=out:st={max(0, dur - t - fade_out)}:d={fade_out}'
        ch += f',volume={gain_db}dB'
        if t > 0:
            ms = int(round(t * 1000))
            ch += f',adelay={ms}|{ms}'
        lab = f'a{i}'
        chains.append(ch + f'[{lab}]')
        buses[role if role in buses else 'sfx'].append(lab)
    if sfx and os.path.isfile(sfx):
        add(sfx, 0.0, 0.0, 'sfx')
    if music_stem and os.path.isfile(music_stem):   # synthesized music + beds: on the music bus, so they duck
        add(music_stem, 0.0, 0.0, 'music')
    for f in (data or {}).get('files', []):
        p = f['file'] if os.path.isabs(f['file']) else os.path.join(base, f['file'])
        if not os.path.isfile(p):
            say(f'  AVISO: áudio não encontrado: {p}')
            continue
        add(p, float(f.get('t', 0)), float(f.get('gain_db', 0)), f.get('role', 'sfx'), float(f.get('fade_in', 0)),
            float(f.get('fade_out', 0)), float(f.get('trim', 0)))
    if music:
        add(music, music_at, music_db, 'music', 0.0, 1.5)
    if voice:
        add(voice, voice_at, voice_db, 'voice')
    if not inputs:
        return None
    fc = list(chains)
    out_lab = {}
    for role in ('music', 'voice', 'sfx'):
        labs = buses[role]
        if not labs:
            continue
        if len(labs) == 1:
            fc.append(f'[{labs[0]}]anull[bus_{role}]')
        else:
            fc.append(''.join(f'[{x}]' for x in labs) + f'amix=inputs={len(labs)}:normalize=0:duration=longest[bus_{role}]')
        out_lab[role] = f'bus_{role}'
    if buses['music'] and buses['voice'] and duck:   # music ducks ~6 dB under the voice, recovers in ~0.45 s
        fc.append('[bus_voice]asplit=2[vmix][vkey]')
        fc.append('[bus_music][vkey]sidechaincompress=threshold=0.04:ratio=6:attack=30:release=450[mduck]')
        out_lab['voice'], out_lab['music'] = 'vmix', 'mduck'
    roles = [r for r in ('music', 'voice', 'sfx') if buses[r]]
    finals = ''.join(f'[{out_lab[r]}]' for r in roles)
    # pad/cut to the film length. NOT a bare 'apad' + 'atrim': with 3+ inputs ffmpeg 8 never ends that graph
    pad = f'apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}' if dur else 'anull'
    fc.append(f'{finals}amix=inputs={len(roles)}:normalize=0:duration=longest,{pad}[mixed]' if len(roles) > 1
              else f'{finals}{pad}[mixed]')
    pre = os.path.splitext(out)[0] + '_pre.wav'
    ffmpeg(inputs + ['-filter_complex', ';'.join(fc), '-map', '[mixed]', '-ar', '48000', '-ac', '2', '-c:a', 'pcm_f32le', pre])
    # two-pass loudnorm (measure, then apply linearly)
    # true peak target -2 dBTP: AAC encoding adds ~1 dB of overshoot on transients, delivery spec is <= -1 dBTP
    err = ffmpeg(['-i', pre, '-af', f'loudnorm=I={lufs}:TP=-2:LRA=11:print_format=json', '-f', 'null', '-'])
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', err, re.S)
    if m:
        j = json.loads(m.group(0))
        if float(j['input_i']) < -60:
            say('  AVISO: mix praticamente mudo; normalização pulada')
            shutil.move(pre, out)
            return out
        af = (f'loudnorm=I={lufs}:TP=-2:LRA=11:measured_I={j["input_i"]}:measured_TP={j["input_tp"]}:'
              f'measured_LRA={j["input_lra"]}:measured_thresh={j["input_thresh"]}:offset={j["target_offset"]}:linear=true')
    else:
        af = f'loudnorm=I={lufs}:TP=-2:LRA=11'
    # AAC adds up to ~2-3 dB of true-peak overshoot on sharp transients (clicks, paper, ticks): encode a trial AAC,
    # measure, and lower the limiter ceiling until the delivered file stays <= -1 dBTP (loudness barely moves)
    lim, tp = 0.75, None
    for _ in range(4):
        ffmpeg(['-i', pre, '-af', f'{af},alimiter=limit={lim:.4f}:level=false', '-ar', '48000', '-ac', '2',
                '-c:a', 'pcm_s24le', out])
        tp = true_peak_after_aac(out)
        if tp <= -1.0 or lim <= 0.2:
            break
        lim = max(0.2, lim * 10 ** (-(tp + 1.2) / 20))
    os.remove(pre)
    if not quiet:
        say(f'mix: {out}  ({lufs} LUFS, pico {tp:.1f} dBTP depois do AAC)')
    return out


def true_peak_after_aac(wav, bitrate='192k'):
    """True peak (dBTP) the file will have once encoded to AAC, as delivered in the MP4."""
    import tempfile
    fd, tmp = tempfile.mkstemp(suffix='.m4a')
    os.close(fd)
    try:
        ffmpeg(['-i', wav, '-c:a', 'aac', '-b:a', bitrate, tmp])
        r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-i', tmp, '-af',
                            'ebur128=peak=true:framelog=quiet', '-f', 'null', '-'], capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        m = re.findall(r'Peak:\s+(-?[\d.]+|-inf) dBFS', r.stderr)
        return float(m[-1]) if m and m[-1] != '-inf' else -99.0
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def cmd_sound(args):
    t = args.target
    if t.endswith('.py') or t.endswith('.blend'):
        b = blender_or_die(args)
        blend = build(t, b, quiet=True)
        cues_json = os.path.splitext(blend)[0] + '_cues.json'
    else:
        cues_json = os.path.abspath(t)
    out = os.path.abspath(args.out or os.path.splitext(cues_json)[0].replace('_cues', '') + '_sfx.wav')
    r = synth(cues_json, out)
    say(f'som: {r}' if r else 'nenhuma deixa sintetizada no cue sheet')


def cmd_mix(args):
    data = {}
    base = '.'
    if args.cues:
        with open(args.cues, encoding='utf-8') as fh:
            data = json.load(fh)
        base = os.path.dirname(os.path.abspath(args.cues))
    if args.duration:
        data['duration'] = args.duration
    mix(data, args.sfx, os.path.abspath(args.out), base, args.music, args.music_db, args.music_at, args.voice,
        args.voice_at, args.voice_db, args.lufs, not args.no_duck)


# ============================================================================================== assemble
def detect_frames(folder):
    files = sorted(glob.glob(os.path.join(folder, 'frame_*.*')))
    files = [f for f in files if re.search(r'frame_\d+\.(png|jpg|jpeg|exr|tif)$', f, re.I)]
    if not files:
        die('nenhum frame_NNNNN.png em ' + folder)
    ext = os.path.splitext(files[0])[1]
    nums = sorted(int(re.search(r'frame_(\d+)', f).group(1)) for f in files)
    missing = sorted(set(range(nums[0], nums[-1] + 1)) - set(nums))
    if missing:
        die(f'faltam {len(missing)} quadros (ex.: {missing[:8]}). Rode o render de novo (ele retoma).')
    width = len(re.search(r'frame_(\d+)', files[0]).group(1))
    return ext, nums[0], len(nums), width


def assemble(frames_dir, fps, out, audio=None, crf=16, preset='slow', start=None, overlays=(), fade_in=0.0,
             fade_out=0.0, grade=None, transparent=False, quiet=False):
    need('ffmpeg')
    ext, first, n, width = detect_frames(frames_dir)
    dur = n / fps
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    inp = ['-framerate', str(fps), '-start_number', str(first), '-i', os.path.join(frames_dir, f'frame_%0{width}d{ext}')]
    if audio:
        if start is not None and first > start:  # vídeo começa depois do quadro 1 da cena: o som acompanha
            inp += ['-ss', f'{(first - start) / fps:.3f}']
        inp += ['-i', audio]
    fc = []
    v = '[0:v]'
    k = 2 if audio else 1
    for ov in overlays:  # 'file.mov@2.0' or 'file.png@1.0-3.5' (optional ':x,y')
        m = re.match(r'(.+?)@([\d.]+)(?:-([\d.]+))?(?::(-?\d+),(-?\d+))?$', ov)
        if not m:
            die('overlay inválido: ' + ov + ' (use arquivo@inicio[-fim][:x,y])')
        path, t0, t1, x, y = m.group(1), float(m.group(2)), m.group(3), m.group(4) or '0', m.group(5) or '0'
        if re.search(r'\.(png|jpg|jpeg)$', path, re.I):
            inp += ['-loop', '1', '-t', f'{dur:.3f}', '-i', path]
        else:
            inp += ['-i', path]
        fc.append(f'[{k}:v]format=rgba,setpts=PTS-STARTPTS+{t0}/TB[o{k}]')
        en = f":enable='between(t,{t0},{t1})'" if t1 else ''
        fc.append(f'{v}[o{k}]overlay={x}:{y}:eof_action=pass{en}[v{k}]')
        v = f'[v{k}]'
        k += 1
    post = []
    if grade:
        post.append(grade)
    if fade_in:
        post.append(f'fade=t=in:st=0:d={fade_in}')
    if fade_out:
        post.append(f'fade=t=out:st={max(0, dur - fade_out):.3f}:d={fade_out}')
    if transparent and out.lower().endswith('.mov'):
        post.append('format=yuva444p10le')
        venc = ['-c:v', 'prores_ks', '-profile:v', '4444']
    else:
        post.append('scale=out_color_matrix=bt709:out_range=tv:flags=lanczos,format=yuv420p')
        venc = ['-c:v', 'libx264', '-preset', preset, '-crf', str(crf), '-profile:v', 'high', '-colorspace', 'bt709',
                '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart']
    fc.append(f'{v}{",".join(post)}[vout]')
    args = inp + ['-filter_complex', ';'.join(fc), '-map', '[vout]']
    if audio:
        a = '1:a'
        if fade_in or fade_out:
            af = []
            if fade_in:
                af.append(f'afade=t=in:st=0:d={fade_in}')
            if fade_out:
                af.append(f'afade=t=out:st={max(0, dur - fade_out):.3f}:d={fade_out}')
            args += ['-af', ','.join(af)]
        args += ['-map', a, '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', f'{dur:.3f}']
    args += venc + ['-r', str(fps), out]
    ffmpeg(args)
    if not quiet:
        say(f'montado: {out}  ({n} quadros, {dur:.2f}s{", com som" if audio else ", mudo"})')
    return out


def cmd_assemble(args):
    fps = args.fps
    assemble(os.path.abspath(args.frames), fps, os.path.abspath(args.out), args.audio, args.crf, 'slow', None,
             args.overlay or [], args.fade_in, args.fade_out, args.grade, args.transparent)


# ============================================================================================== QA
def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                          'format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,sample_rate,channels',
                          '-of', 'json', path], capture_output=True, text=True).stdout
    return json.loads(out)


def cmd_qa(args):
    need('ffprobe')
    v = os.path.abspath(args.video)
    p = probe(v)
    vs = [s for s in p['streams'] if s['codec_type'] == 'video']
    au = [s for s in p['streams'] if s['codec_type'] == 'audio']
    dur = float(p['format']['duration'])
    rep = {'arquivo': v, 'duracao': round(dur, 3), 'tamanho_mb': round(int(p['format']['size']) / 1e6, 2), 'avisos': []}
    W = rep['avisos'].append
    if vs:
        s = vs[0]
        num, den = (int(x) for x in s['r_frame_rate'].split('/'))
        rep['video'] = {'codec': s['codec_name'], 'res': f'{s["width"]}x{s["height"]}', 'fps': round(num / den, 3), 'pix_fmt': s.get('pix_fmt')}
        if s['width'] % 2 or s['height'] % 2:
            W('resolução ímpar (players recusam)')
        if s.get('pix_fmt') not in ('yuv420p', 'yuvj420p') and s['codec_name'] == 'h264':
            W(f'pix_fmt {s.get("pix_fmt")}: use yuv420p para tocar em todo lugar')
    else:
        W('sem vídeo!')
    if args.expect and abs(dur - args.expect) > 0.1:
        W(f'duração {dur:.2f}s diferente do esperado {args.expect}s')
    err = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', v, '-vf', 'blackdetect=d=0.15:pix_th=0.06,freezedetect=n=0.002:d=1.2',
                          '-af', 'ebur128=peak=true', '-f', 'null', '-'] if au else
                         ['ffmpeg', '-nostdin', '-hide_banner', '-i', v, '-vf', 'blackdetect=d=0.15:pix_th=0.06,freezedetect=n=0.002:d=1.2',
                          '-f', 'null', '-'], capture_output=True, text=True, encoding='utf-8', errors='replace').stderr
    blacks = [(float(a), float(b)) for a, b in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', err)]
    freezes = re.findall(r'freeze_start: ([\d.]+)', err)
    fends = re.findall(r'freeze_end: ([\d.]+)', err)
    rep['trechos_pretos'] = blacks
    rep['congelamentos'] = [(float(a), float(fends[i]) if i < len(fends) else dur) for i, a in enumerate(freezes)]
    for a, b in blacks:
        if a > 0.6 and b < dur - 0.6:
            W(f'tela preta {a:.2f}-{b:.2f}s (quadro faltando? câmera errada? luz apagada?)')
    for a, b in rep['congelamentos']:
        W(f'imagem parada {a:.2f}-{b:.2f}s (ok se for uma pausa de propósito; senão, animação faltando)')
    if au:
        m = re.search(r'Integrated loudness:\s+I:\s+(-?[\d.]+) LUFS', err)
        tp = re.search(r'True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS', err)
        rep['audio'] = {'lufs': float(m.group(1)) if m else None, 'true_peak_db': float(tp.group(1)) if tp and tp.group(1) != '-inf' else None,
                        'sample_rate': au[0].get('sample_rate'), 'canais': au[0].get('channels')}
        if m and abs(float(m.group(1)) - args.lufs) > 1.5:
            W(f'volume {m.group(1)} LUFS (alvo {args.lufs}): rode o mix de novo')
        if tp and tp.group(1) != '-inf' and float(tp.group(1)) > -0.9:
            W(f'pico {tp.group(1)} dBTP: risco de distorção')
    else:
        W('vídeo sem som (de propósito?)')
    sheet = os.path.splitext(v)[0] + '_folha.jpg'
    contact_sheet([v], sheet, count=args.count, cols=4, fps=rep.get('video', {}).get('fps', 30), title=os.path.basename(v))
    rep['folha'] = sheet
    with open(os.path.splitext(v)[0] + '_qa.json', 'w', encoding='utf-8') as fh:
        json.dump(rep, fh, indent=1, ensure_ascii=False)
    say(json.dumps({k: rep[k] for k in rep if k != 'avisos'}, ensure_ascii=False, indent=1))
    say('AVISOS:\n  - ' + '\n  - '.join(rep['avisos']) if rep['avisos'] else 'sem avisos técnicos')
    say(f'\nAgora OLHE a folha de contato ({sheet}) e assista ao vídeo; confira o roteiro quadro a quadro '
        '(references/08-revisao-qa.md).')


# ============================================================================================== misc
def contact_sheet(inputs, out, count=0, cols=4, fps=30, title=None):
    cmd = [sys.executable, os.path.join(HERE, 'contact_sheet.py')] + list(inputs) + ['--out', out, '--cols', str(cols),
                                                                                   '--fps', str(fps)]
    if count:
        cmd += ['--count', str(count)]
    if title:
        cmd += ['--title', title]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        say('  (folha de contato falhou: ' + (r.stderr or r.stdout)[-300:] + ')')
    return out


def cmd_sheet(args):
    contact_sheet(args.inputs, args.out or (os.path.splitext(args.inputs[0].rstrip('/\\'))[0] + '_folha.jpg'), args.count,
                  args.cols, args.fps)
    say(args.out or (os.path.splitext(args.inputs[0].rstrip('/\\'))[0] + '_folha.jpg'))


# ============================================================================================== user assets
MODEL_EXT = ('.glb', '.gltf', '.fbx', '.obj', '.stl', '.ply', '.usd', '.usda', '.usdc', '.usdz', '.abc', '.blend', '.dae', '.3ds')
IMAGE_EXT = ('.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff', '.bmp', '.tga', '.exr', '.hdr', '.psd')
VIDEO_EXT = ('.mp4', '.mov', '.m4v', '.webm', '.mkv', '.avi', '.gif')
AUDIO_EXT = ('.wav', '.mp3', '.m4a', '.aac', '.flac', '.ogg', '.opus')
FONT_EXT = ('.ttf', '.otf')
PBR_WORDS = {'color': ('basecolor', 'base_color', 'albedo', 'diffuse', 'color', 'col'), 'normal': ('normal', 'nrm', 'nor'),
             'roughness': ('roughness', 'rough', 'rgh'), 'metallic': ('metallic', 'metalness', 'metal'),
             'displacement': ('displacement', 'height', 'disp'), 'ao': ('ambientocclusion', 'ao', 'occlusion')}


def _pbr_set(folder):
    """A folder of texture maps (…_basecolor.png, …_normal.png…) -> {role: file} or None."""
    found = {}
    for f in sorted(os.listdir(folder)):
        if not f.lower().endswith(IMAGE_EXT):
            continue
        toks = re.split(r'[^a-z]+', os.path.splitext(f.lower())[0])
        for role, words in PBR_WORDS.items():
            if role not in found and any(w in toks for w in words):
                found[role] = f
    return found if 'color' in found and len(found) >= 2 else None


def _inspect_model(path, out, blender, samples):
    vdir = os.path.join(out, re.sub(r'[^\w.-]+', '_', os.path.splitext(os.path.basename(path))[0]))
    rep = {}

    def grab(line):
        if line.startswith('ESTUDIO_ASSET '):
            rep.update(json.loads(line[len('ESTUDIO_ASSET '):]))
            return True
        return line.startswith('ESTUDIO_VIEW ')
    run_blender(['-b', '--factory-startup', '--python', os.path.join(STUDIO, 'inspect_asset.py'), '--',
                 '--file', path, '--out', vdir, '--samples', str(samples)], blender, on_line=grab)
    views = sorted(glob.glob(os.path.join(vdir, 'vista_*.png')))
    if views:
        rep['folha'] = contact_sheet(views, os.path.join(vdir, 'vistas_folha.jpg'), cols=2, title=os.path.basename(path))
    t = rep.get('tamanho_original_m') or [0, 0, 0]
    tri = f'{rep.get("triangulos", 0):,}'.replace(',', '.')
    say(f'  modelo 3D · {rep.get("objetos", "?")} objetos · {tri} triângulos · '
        f'tamanho no arquivo {t[0]:.3g} x {t[1]:.3g} x {t[2]:.3g} (X Y Z, unidades de Blender = metros)')
    say(f'  escala: {rep.get("dica_escala")} · eixo mais longo: {rep.get("eixo_mais_longo")}')
    if rep.get('materiais'):
        say('  materiais: ' + ', '.join(rep['materiais'][:12]) + (' …' if len(rep['materiais']) > 12 else ''))
    if rep.get('texturas_faltando'):
        say('  ⚠ texturas faltando: ' + ', '.join(rep['texturas_faltando'][:8]) +
            '  → peça os arquivos ao usuário (ou o .glb com texturas embutidas)')
    if rep.get('rigs'):
        say('  rig(s): ' + ', '.join(f'{r["nome"]} ({r["ossos"]} ossos)' for r in rep['rigs']))
    if rep.get('animacoes'):
        say('  animações no arquivo: ' + ', '.join(f'{a["nome"]} (quadros {a["quadros"][0]}-{a["quadros"][1]})'
                                                  for a in rep['animacoes']) + '  → st.shift_animation(raiz, quadro)')
    if rep.get('shape_keys'):
        say('  shape keys: ' + ', '.join(rep['shape_keys'][:10]))
    say(f'  uso: raiz = st.import_model(r"{path}", size=MEDIDA_REAL_EM_METROS)  · olhe {rep.get("folha", vdir)}')
    return dict(rep, tipo='modelo')


def _inspect_media(path):
    p = probe(path)
    vs = [s for s in p.get('streams', []) if s['codec_type'] == 'video']
    au = [s for s in p.get('streams', []) if s['codec_type'] == 'audio']
    return p, vs, au


def _inspect_one(path, out, blender, samples):
    ext = os.path.splitext(path)[1].lower()
    name = os.path.basename(path)
    say(f'\n■ {name}')
    if os.path.isdir(path):
        pbr = _pbr_set(path)
        if pbr:
            say('  pasta de texturas PBR: ' + ', '.join(f'{k}={v}' for k, v in pbr.items()))
            say(f'  uso: M.scanned(r"{path}", scale=…)  (material com todos os mapas)')
            return {'arquivo': path, 'tipo': 'pbr', 'mapas': pbr}
        say('  pasta sem conjunto PBR reconhecido')
        return {'arquivo': path, 'tipo': 'pasta'}
    if ext in MODEL_EXT:
        if not blender:
            say('  modelo 3D, mas o Blender não foi encontrado (rode doctor)')
            return {'arquivo': path, 'tipo': 'modelo'}
        return dict(_inspect_model(path, out, blender, samples), arquivo=path)
    if ext == '.svg':
        say('  vetor SVG: se for logo/ícone, vira 3D com st.svg_logo(r"%s", depth=…, size=…, mat=…)' % path)
        say('  (nunca redesenhe o logo; se o SVG tiver texto não convertido em curvas, peça a versão "contornada")')
        return {'arquivo': path, 'tipo': 'svg'}
    if ext in FONT_EXT:
        say(f'  fonte: st.text("…", font=r"{path}")  (texto 3D com a fonte da marca)')
        return {'arquivo': path, 'tipo': 'fonte'}
    if ext in ('.pdf', '.ai', '.eps', '.cdr'):
        say('  arquivo de design: peça ao usuário um SVG (logo/arte vetorial) ou PNG em alta (arte da embalagem/rótulo)')
        return {'arquivo': path, 'tipo': 'design'}
    if ext in IMAGE_EXT and ext not in ('.gif',):
        if ext in ('.hdr', '.exr'):
            say(f'  imagem HDR: ambiente/iluminação real → st.world_hdri(r"{path}", strength=1)')
            return {'arquivo': path, 'tipo': 'hdri'}
        if not shutil.which('ffprobe'):
            say('  imagem (ffprobe ausente: sem detalhes)')
            return {'arquivo': path, 'tipo': 'imagem'}
        _, vs, _ = _inspect_media(path)
        s = vs[0] if vs else {}
        w, h = s.get('width', 0), s.get('height', 0)
        alpha = any(k in (s.get('pix_fmt') or '') for k in ('rgba', 'bgra', 'ya', 'argb', 'abgr', 'gbrap'))
        say(f'  imagem {w}x{h}' + (' com transparência' if alpha else '') +
            (' · BAIXA resolução para tela cheia (peça maior ou use pequena na cena)' if max(w, h) < 1000 else ''))
        say('  usos: rótulo de garrafa/lata → M.label(img, z0, z1) · face de caixa → st.package_box(faces={"front": img})\n'
            '        quadro/tela/pôster → st.image_plane(img, height=…)' + (' (o recorte transparente é respeitado)' if alpha else '') +
            ' · textura repetida → M.image(img)\n'
            '        se for referência (estilo, cor, composição, produto a recriar), coloque em referencias/ e só OLHE')
        return {'arquivo': path, 'tipo': 'imagem', 'res': [w, h], 'alpha': alpha}
    if ext in VIDEO_EXT:
        p, vs, au = _inspect_media(path)
        dur = float(p.get('format', {}).get('duration', 0) or 0)
        s = vs[0] if vs else {}
        fps = 0
        if s.get('r_frame_rate'):
            a, b = (int(x) for x in s['r_frame_rate'].split('/'))
            fps = round(a / b, 3) if b else 0
        say(f'  vídeo {s.get("width")}x{s.get("height")} · {fps} fps · {dur:.2f}s' + (' · com som' if au else ''))
        sheet = os.path.join(out, os.path.splitext(name)[0] + '_folha.jpg')
        contact_sheet([path], sheet, count=8, cols=4, fps=fps or 30, title=name)
        say(f'  usos: na tela de um celular/TV/outdoor 3D → material M.video(r"{path}") num plano ou na tela do modelo\n'
            f'        referência de movimento/ritmo → só olhe a folha: {sheet}')
        return {'arquivo': path, 'tipo': 'video', 'duracao': dur, 'fps': fps, 'folha': sheet}
    if ext in AUDIO_EXT:
        dur = _duration(path)
        err = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                             capture_output=True, text=True, encoding='utf-8', errors='replace').stderr
        m = re.search(r'Integrated loudness:\s+I:\s+(-?[\d.]+) LUFS', err)
        say(f'  áudio {dur:.2f}s' + (f' · {m.group(1)} LUFS' if m else ''))
        say('  usos: trilha → mix --music · locução → mix --voice · efeito pontual → st.audio(arquivo, quadro, role=…)\n'
            '        a duração da locução manda no roteiro: corte as cenas para caber nela')
        return {'arquivo': path, 'tipo': 'audio', 'duracao': dur}
    say('  tipo não reconhecido: pergunte ao usuário para que serve')
    return {'arquivo': path, 'tipo': 'desconhecido'}


def cmd_inspect(args):
    files = []
    for f in args.files:
        f = os.path.abspath(f)
        if os.path.isdir(f) and not _pbr_set(f):
            for root, dirs, names in os.walk(f):
                dirs[:] = [d for d in dirs if not d.startswith(('.', '_inspecao'))]
                if root != f and _pbr_set(root):
                    files.append(root)
                    dirs[:] = []
                    continue
                if any(n.lower().endswith(MODEL_EXT) for n in names) and root != f:
                    # a model's own folder: its images are its textures, not separate assets
                    files += [os.path.join(root, n) for n in sorted(names) if n.lower().endswith(MODEL_EXT)]
                    dirs[:] = []
                    continue
                files += [os.path.join(root, n) for n in sorted(names) if not n.startswith('.') and
                          not n.lower().endswith(('.json', '.md', '.txt', '.blend1', '.mtl', '.bin'))]
        elif os.path.exists(f):
            files.append(f)
        else:
            say(f'não existe: {f}')
    if not files:
        die('nada para inspecionar')
    out = os.path.abspath(args.out or os.path.join(os.path.dirname(files[0]) if not os.path.isdir(files[0]) else files[0], '_inspecao'))
    os.makedirs(out, exist_ok=True)
    blender = find_blender(getattr(args, 'blender', None)) if any(x.lower().endswith(MODEL_EXT) for x in files) else None
    reps = [_inspect_one(x, out, blender, args.samples) for x in files]
    with open(os.path.join(out, 'inspecao.json'), 'w', encoding='utf-8') as fh:
        json.dump(reps, fh, ensure_ascii=False, indent=1)
    say(f'\nrelatório: {os.path.join(out, "inspecao.json")}\nOLHE as vistas/folhas antes de planejar. Diga ao usuário o que '
        'recebeu e como vai usar cada arquivo (references/09-assets-do-usuario.md).')


def cmd_three(rest):
    need('node')
    sys.exit(subprocess.call(['node', node_script('render_threejs.mjs')] + rest))


# ============================================================================================== animatic
def _label_font():
    cands = []
    if IS_WIN:
        win = os.environ.get('WINDIR', 'C:/Windows')
        cands = [os.path.join(win, 'Fonts', f) for f in ('segoeuib.ttf', 'arialbd.ttf', 'segoeui.ttf', 'arial.ttf')]
    elif sys.platform == 'darwin':
        cands = ['/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/Library/Fonts/Arial.ttf',
                 '/System/Library/Fonts/Supplemental/Arial.ttf']
    cands += glob.glob('/usr/share/fonts/**/DejaVuSans-Bold.ttf', recursive=True)
    cands += glob.glob('/usr/share/fonts/**/*.ttf', recursive=True)[:1]
    return next((c for c in cands if os.path.isfile(c)), None)


def cmd_animatic(args):
    """Draft film from stills/clips + guide voice + music, every shot labelled. For approval only (never delivered)."""
    need('ffmpeg')
    import tempfile
    plan_path = os.path.abspath(args.plan)
    base = os.path.dirname(plan_path)
    with open(plan_path, encoding='utf-8') as fh:
        plan = json.load(fh)
    final = bool(getattr(args, 'final', False))      # --final: the real edit (no labels, delivery quality)
    fps = float(plan.get('fps', 30))
    W, H = plan.get('size', [1920, 1080] if final else [1280, 720])
    gap = float(plan.get('gap', 0.35))
    labels = plan.get('labels', not final)
    grade = getattr(args, 'grade', None) or plan.get('grade')
    crf, preset = (16, 'slow') if final else (23, 'veryfast')

    def P(x):
        return x if os.path.isabs(x) else os.path.join(base, x)
    tmp = tempfile.mkdtemp(prefix='estudio_animatic_')
    font = _label_font() if labels else None
    if font:
        shutil.copy(font, os.path.join(tmp, 'font.ttf'))
    t = 0.0
    files, segs = [], []
    for i, sh in enumerate(plan['shots'], 1):
        voice = sh.get('voice')
        vdur = _duration(P(voice)) if voice else 0.0
        dur = float(sh.get('seconds') or (vdur + gap if voice else 2.5))
        n = max(1, int(round(dur * fps)))
        dur = n / fps
        src = P(sh['src']) if sh.get('src') else None
        vf = []
        if src and re.search(r'\.(png|jpe?g|webp|bmp|tif+)$', src, re.I):
            inp = ['-i', src]
            vf.append(f'scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2}')
            push = float(sh.get('push', 0.0 if final else 0.06))   # slow push-in so a still still breathes
            vf.append(f"zoompan=z='1+{push}*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={fps}")
        elif src:
            inp = ['-ss', str(sh.get('start', 0)), '-i', src]
            vf.append(f'scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={fps}')
            vf.append(f'tpad=stop_mode=clone:stop_duration={dur:.3f}')
        else:   # no picture yet: a slate
            inp = ['-f', 'lavfi', '-i', f'color=c=0x1d1f24:s={W}x{H}:r={fps}']
        label = sh.get('text') or f'{i:02d}'
        if font:
            with open(os.path.join(tmp, f'l{i}.txt'), 'w', encoding='utf-8') as fh:
                fh.write(f'{label}   [{t:.1f}s-{t + dur:.1f}s]')
            fs = max(16, H // 30)
            vf.append(f'drawtext=fontfile=font.ttf:textfile=l{i}.txt:fontsize={fs}:fontcolor=white:x=(w-tw)/2:'
                      f'y=h-th-{fs}:box=1:boxcolor=black@0.55:boxborderw={fs // 2}')
        if grade:
            vf.append(grade)
        if final:
            vf.append('scale=out_color_matrix=bt709:out_range=tv:flags=lanczos')
        vf.append('format=yuv420p')
        seg = f'seg_{i:03d}.mp4'
        tags = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709'] if final else []
        r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-y'] + inp + ['-vf', ','.join(vf), '-frames:v', str(n), '-r', str(fps),
                            '-c:v', 'libx264', '-preset', preset, '-crf', str(crf)] + tags + ['-an', seg], cwd=tmp,
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode != 0:
            die(f'animatic: plano {i} falhou:\n' + r.stderr[-1500:])
        segs.append(seg)
        if voice:
            files.append({'file': P(voice), 't': t + float(sh.get('voice_at', 0.15)), 'gain_db': float(plan.get('voice_db', 0)),
                          'role': 'voice'})
        say(f'  {i:02d}  {t:6.2f}s  {dur:5.2f}s  {os.path.basename(src) if src else "(sem imagem)"}  {label[:50]}')
        t += dur
    with open(os.path.join(tmp, 'lista.txt'), 'w', encoding='utf-8') as fh:
        fh.writelines(f"file '{x}'\n" for x in segs)
    video = os.path.join(tmp, 'video.mp4')
    r = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-y', '-f', 'concat', '-safe', '0', '-i', 'lista.txt', '-c', 'copy',
                        'video.mp4'], cwd=tmp, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        die('animatic: concat falhou:\n' + r.stderr[-1500:])
    cues = list(plan.get('cues', []))
    mus = plan.get('music')
    if isinstance(mus, dict):
        cues.append({'music': mus.get('name', 'pad'), 'from': 0, 'to': t, 'bpm': mus.get('bpm', 80),
                     'gain': mus.get('gain', 0.6), **({'chords': mus['chords']} if mus.get('chords') else {})})
    elif isinstance(mus, str):
        files.append({'file': P(mus), 't': 0, 'gain_db': float(plan.get('music_db', -10)), 'role': 'music', 'fade_out': 1.5})
    data = {'duration': t, 'fps': fps, 'cues': cues, 'files': files}
    out = os.path.abspath(args.out or os.path.splitext(plan_path)[0] + '.mp4')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    audio = None
    if cues or files:
        cj = os.path.join(tmp, 'cues.json')
        with open(cj, 'w', encoding='utf-8') as fh:
            json.dump(data, fh, ensure_ascii=False)
        sfx, mus = synth_stems(data, tmp, quiet=True) if cues else (None, None)
        audio = mix(data, sfx, os.path.join(tmp, 'mix.wav'), base, lufs=getattr(args, 'lufs', -14.0), music_stem=mus,
                    quiet=True)
    if audio:
        ffmpeg(['-i', video, '-i', audio, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                '-ar', '48000', '-movflags', '+faststart',
                '-t', f'{t:.3f}', out])
    else:
        shutil.copy(video, out)
    shutil.rmtree(tmp, ignore_errors=True)
    sheet = os.path.splitext(out)[0] + '_folha.jpg'
    contact_sheet([out], sheet, count=min(16, max(4, len(segs))), cols=4, fps=fps, title='animatic')
    say(f'{"montagem" if final else "animatic"}: {out}  ({t:.1f}s, {len(segs)} planos{", com som" if audio else ", mudo"})')
    say(f'folha: {sheet}')
    if final:
        say(f'Agora: python {os.path.relpath(__file__)} qa {os.path.relpath(out)}')
    else:
        say('É rascunho para aprovação: não entregue nem publique (clipes de banco só com OK de download).')


# ============================================================================================== guide voice
_PS_VOICE = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$vs = $s.GetInstalledVoices() | Where-Object { $_.Enabled } | ForEach-Object { $_.VoiceInfo }
if ($args[0] -eq '--list') { $vs | ForEach-Object { "$($_.Name)`t$($_.Culture.Name)" }; exit 0 }
$txt = [IO.File]::ReadAllText($args[0], [Text.Encoding]::UTF8)
$want = $args[2]; $lang = $args[3]; $v = $null
if ($want) { $v = $vs | Where-Object { $_.Name -like "*$want*" } | Select-Object -First 1 }
if (-not $v -and $lang) { $v = $vs | Where-Object { $_.Culture.Name -like "$lang*" } | Select-Object -First 1 }
if ($v) { $s.SelectVoice($v.Name) }
$s.Rate = [int]$args[4]
"VOZ " + $s.Voice.Name + " " + $s.Voice.Culture.Name
$s.SetOutputToWaveFile($args[1])
$s.Speak($txt)
$s.Dispose()
"""


def _speak(text, wav, voice=None, lang='pt', rate=0):
    """One line of guide voice with the OS synthesizer (Windows SAPI, macOS say, Linux espeak). Returns the voice name."""
    import tempfile
    tmpdir = tempfile.mkdtemp(prefix='estudio_voz_')
    raw = os.path.join(tmpdir, 'raw.wav')
    try:
        if IS_WIN:
            ps1 = os.path.join(tmpdir, 'voz.ps1')
            txt = os.path.join(tmpdir, 'texto.txt')
            with open(ps1, 'w', encoding='utf-8-sig') as fh:
                fh.write(_PS_VOICE)
            with open(txt, 'w', encoding='utf-8') as fh:
                fh.write(text)
            r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ps1, txt, raw,
                                voice or '', lang or '', str(rate)], capture_output=True, text=True)
            name = next((ln[4:] for ln in r.stdout.splitlines() if ln.startswith('VOZ ')), '?')
        elif sys.platform == 'darwin':
            cmd = ['say', '-o', os.path.join(tmpdir, 'raw.aiff'), '-r', str(175 + 15 * rate)]
            if voice:
                cmd += ['-v', voice]
            r = subprocess.run(cmd + [text], capture_output=True, text=True)
            raw, name = os.path.join(tmpdir, 'raw.aiff'), voice or 'padrão'
        else:
            exe = shutil.which('espeak-ng') or shutil.which('espeak')
            if not exe:
                die('nenhum sintetizador de voz local (espeak-ng). Instalar exige o OK do usuário; ou grave a voz guia.')
            r = subprocess.run([exe, '-v', voice or {'pt': 'pt-br'}.get(lang, lang or 'en'), '-s', str(160 + 12 * rate),
                                '-w', raw, text], capture_output=True, text=True)
            name = voice or lang
        if not os.path.isfile(raw) or os.path.getsize(raw) < 1000:
            die('a síntese de voz falhou: ' + (r.stderr or r.stdout or '')[-400:])
        ffmpeg(['-i', raw, '-af', 'loudnorm=I=-16:TP=-2', '-ar', '48000', '-ac', '1', wav])
        return name
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def _duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def cmd_voice(args):
    """Guide voice (scratch narration for storyboards and timing). Free and offline; NOT the final voice."""
    need('ffmpeg')
    if args.list:
        if IS_WIN:
            import tempfile
            ps1 = os.path.join(tempfile.mkdtemp(prefix='estudio_voz_'), 'voz.ps1')
            with open(ps1, 'w', encoding='utf-8-sig') as fh:
                fh.write(_PS_VOICE)
            subprocess.call(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ps1, '--list'])
        elif sys.platform == 'darwin':
            subprocess.call(['say', '-v', '?'])
        else:
            exe = shutil.which('espeak-ng') or shutil.which('espeak')
            subprocess.call([exe, '--voices']) if exe else say('sem espeak-ng')
        return
    if not args.text:
        die('passe o texto (ou um arquivo .txt) ou --list')
    text = args.text
    if os.path.isfile(text):
        with open(text, encoding='utf-8') as fh:
            text = fh.read()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()] if args.split else [' '.join(text.split())]
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    stem, ext = os.path.splitext(out)
    fps = args.fps
    t = 0.0
    rows = []
    for i, line in enumerate(lines, 1):
        wav = f'{stem}_{i:02d}{ext or ".wav"}' if args.split else out
        name = _speak(line, wav, args.voice, args.lang, args.rate)
        d = _duration(wav)
        rows.append({'n': i, 'arquivo': wav, 'texto': line, 'segundos': round(d, 2), 'quadros': int(round(d * fps)),
                     'voz': name})
        say(f'{i:02d}  {d:5.2f}s  {int(round(d * fps)):4d} quadros  {os.path.relpath(wav)}  "{line[:60]}"')
        t += d
    say(f'total falado: {t:.2f}s (voz: {rows[0]["voz"] if rows else "?"}) · é uma VOZ GUIA: a final é gravada pelo '
        'usuário ou por um serviço pago com OK dele')
    if args.split:
        with open(stem + '_tempos.json', 'w', encoding='utf-8') as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=1)
        say('tempos: ' + os.path.relpath(stem + '_tempos.json'))


# ============================================================================================== main
def main():
    for stream in (sys.stdout, sys.stderr):   # agents read pipes as UTF-8 (Windows defaults to cp1252)
        try:
            if not stream.isatty():
                stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass
    if len(sys.argv) > 1 and sys.argv[1] == 'three':
        return cmd_three(sys.argv[2:])
    ap = argparse.ArgumentParser(prog='estudio.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--blender', help='caminho do executável do Blender')
    sub = ap.add_subparsers(dest='cmd', required=True)

    s = sub.add_parser('doctor')
    s.add_argument('--save', action='store_true')
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser('new')
    s.add_argument('name')
    s.add_argument('--from', dest='template', default='mascote')
    s.set_defaults(fn=cmd_new)

    s = sub.add_parser('inspect')
    s.add_argument('files', nargs='+')
    s.add_argument('--out')
    s.add_argument('--samples', type=int, default=24)
    s.set_defaults(fn=cmd_inspect)

    s = sub.add_parser('build')
    s.add_argument('target')
    s.set_defaults(fn=cmd_build)

    s = sub.add_parser('stills')
    s.add_argument('target')
    s.add_argument('--frames')
    s.add_argument('--seconds')
    s.add_argument('--count', type=int)
    s.add_argument('--samples', type=int)
    s.add_argument('--percent', type=int, default=50)
    s.add_argument('--engine', default='cycles', choices=['cycles', 'eevee', 'workbench'])
    s.add_argument('--out')
    s.set_defaults(fn=cmd_stills)

    s = sub.add_parser('preview')
    s.add_argument('target')
    s.add_argument('--engine', default='cycles', choices=['cycles', 'eevee', 'workbench'])
    s.add_argument('--percent', type=int, default=50)
    s.add_argument('--samples', type=int)
    s.add_argument('--step', type=int, default=1)
    s.add_argument('--range')
    s.add_argument('--out')
    s.add_argument('--no-sound', action='store_true')
    s.set_defaults(fn=cmd_preview)

    s = sub.add_parser('estimate')
    s.add_argument('target')
    s.add_argument('--samples', type=int)
    s.add_argument('--percent', type=int)
    s.set_defaults(fn=cmd_estimate)

    s = sub.add_parser('render')
    s.add_argument('target')
    s.add_argument('--samples', type=int)
    s.add_argument('--noise', type=float)
    s.add_argument('--percent', type=int, default=100)
    s.add_argument('--range')
    s.add_argument('--format', default='PNG', choices=['PNG', 'JPEG', 'OPEN_EXR'])
    s.add_argument('--transparent', action='store_true')
    s.add_argument('--overwrite', action='store_true')
    s.add_argument('--out')
    s.add_argument('--mp4')
    s.add_argument('--crf', type=int, default=16)
    s.add_argument('--no-video', action='store_true')
    s.add_argument('--no-sound', action='store_true')
    s.set_defaults(fn=cmd_render)

    s = sub.add_parser('sound')
    s.add_argument('target')
    s.add_argument('--out')
    s.set_defaults(fn=cmd_sound)

    s = sub.add_parser('mix')
    s.add_argument('--cues')
    s.add_argument('--sfx')
    s.add_argument('--music')
    s.add_argument('--music-db', type=float, default=-10.0)
    s.add_argument('--music-at', type=float, default=0.0)
    s.add_argument('--voice')
    s.add_argument('--voice-at', type=float, default=0.0)
    s.add_argument('--voice-db', type=float, default=0.0)
    s.add_argument('--duration', type=float)
    s.add_argument('--lufs', type=float, default=-14.0)
    s.add_argument('--no-duck', action='store_true')
    s.add_argument('--out', default='mix.wav')
    s.set_defaults(fn=cmd_mix)

    s = sub.add_parser('assemble')
    s.add_argument('--frames', required=True)
    s.add_argument('--fps', type=float, default=30)
    s.add_argument('--audio')
    s.add_argument('--out', default='final.mp4')
    s.add_argument('--overlay', action='append')
    s.add_argument('--fade-in', type=float, default=0.0)
    s.add_argument('--fade-out', type=float, default=0.0)
    s.add_argument('--grade')
    s.add_argument('--crf', type=int, default=16)
    s.add_argument('--transparent', action='store_true')
    s.set_defaults(fn=cmd_assemble)

    s = sub.add_parser('qa')
    s.add_argument('video')
    s.add_argument('--expect', type=float)
    s.add_argument('--lufs', type=float, default=-14.0)
    s.add_argument('--count', type=int, default=12)
    s.set_defaults(fn=cmd_qa)

    s = sub.add_parser('animatic')
    s.add_argument('plan')
    s.add_argument('--out')
    s.add_argument('--final', action='store_true', help='montagem de entrega: sem rótulos, 1080p, crf 16')
    s.add_argument('--grade', help='filtro ffmpeg de tratamento, ex.: "eq=contrast=1.04:saturation=0.94"')
    s.add_argument('--lufs', type=float, default=-14.0)
    s.set_defaults(fn=cmd_animatic)

    s = sub.add_parser('voz')
    s.add_argument('text', nargs='?')
    s.add_argument('--out', default='audio/voz_guia.wav')
    s.add_argument('--split', action='store_true', help='uma linha = um arquivo _01, _02... + _tempos.json')
    s.add_argument('--voice')
    s.add_argument('--lang', default='pt')
    s.add_argument('--rate', type=int, default=0)
    s.add_argument('--fps', type=float, default=30)
    s.add_argument('--list', action='store_true')
    s.set_defaults(fn=cmd_voice)

    s = sub.add_parser('sheet')
    s.add_argument('inputs', nargs='+')
    s.add_argument('--out')
    s.add_argument('--count', type=int, default=0)
    s.add_argument('--cols', type=int, default=4)
    s.add_argument('--fps', type=float, default=30)
    s.set_defaults(fn=cmd_sheet)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == '__main__':
    sys.exit(main() or 0)
