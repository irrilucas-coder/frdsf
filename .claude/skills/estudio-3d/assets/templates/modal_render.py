"""Render na nuvem (Modal) - quadros Cycles em várias GPUs ao mesmo tempo.

    !!! CUSTA DINHEIRO. Antes de rodar: mostre ao usuário a estimativa (estudio.py estimate) e o custo aproximado,
    e só siga com um SIM explícito. Também pergunte antes de instalar o pacote `modal` ou criar conta.

Quando vale a pena: muitos quadros pesados (pelo, vidro, 4K, 256+ amostras) e a máquina local é lenta ou sem GPU.
Para prévias e vídeos curtos, a máquina local quase sempre basta.

Preparação (uma vez, com OK do usuário):
    pip install modal
    modal setup                      # login no navegador; a conta e o cartão são do usuário

Uso (na pasta do projeto, depois de `estudio.py build`):
    modal run <skill>/assets/templates/modal_render.py --blend cena.blend --gpu L4 --chunk 10
        [--frames 1-240] [--samples 128] [--percent 100] [--out render/frames]
    python <skill>/scripts/estudio.py assemble --frames render/frames --audio render/mix.wav --out render/final.mp4

O que faz:
    1. empacota o .blend localmente (fontes, imagens e o logo vão DENTRO do arquivo; na nuvem não há o seu disco)
    2. sobe o .blend + o pacote studio/ (job.py) para uma imagem Linux com o MESMO Blender da sua máquina
    3. divide os quadros em blocos e renderiza os blocos em paralelo (um contêiner com GPU por bloco)
    4. baixa os PNG para render/frames/ (pula os que já existem: pode retomar)

Custo aproximado = (segundos por quadro na GPU da nuvem x quadros) x preço por segundo da GPU + tempo de subida.
Consulte o preço atual da GPU escolhida em modal.com/pricing antes de estimar para o usuário.
"""
import os
import subprocess
import sys
import tempfile

import modal

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.normpath(os.path.join(HERE, '..', '..', 'scripts'))

# Use a MESMA versão do Blender que montou a cena (um .blend novo pode não abrir num Blender antigo).
# Veja `blender --version` e a lista em https://download.blender.org/release/
BLENDER_VERSION = os.environ.get('ESTUDIO_BLENDER_VERSION', '5.3.0')
_major = '.'.join(BLENDER_VERSION.split('.')[:2])
BLENDER_URL = f'https://download.blender.org/release/Blender{_major}/blender-{BLENDER_VERSION}-linux-x64.tar.xz'

image = (
    modal.Image.debian_slim(python_version='3.11')
    .apt_install('wget', 'xz-utils', 'libxi6', 'libxxf86vm1', 'libxfixes3', 'libxrender1', 'libxkbcommon0',
                 'libsm6', 'libice6', 'libgl1', 'libegl1', 'libglib2.0-0', 'libx11-6', 'libxext6')
    .run_commands(f'wget -q {BLENDER_URL} -O /tmp/b.tar.xz && mkdir -p /opt/blender && '
                  'tar -xJf /tmp/b.tar.xz -C /opt/blender --strip-components=1 && rm /tmp/b.tar.xz')
    .add_local_dir(os.path.join(SCRIPTS, 'studio'), '/estudio/studio')
)

app = modal.App('estudio-3d-render', image=image)


@app.function(gpu=os.environ.get('ESTUDIO_GPU', 'L4'), timeout=60 * 60, retries=1)
def render_chunk(blend: bytes, first: int, last: int, samples: int, percent: int) -> dict:
    """Renderiza os quadros first..last e devolve {quadro: bytes do PNG}."""
    work = tempfile.mkdtemp()
    path = os.path.join(work, 'cena.blend')
    with open(path, 'wb') as fh:
        fh.write(blend)
    out = os.path.join(work, 'frames')
    cmd = ['/opt/blender/blender', '-b', path, '--python', '/estudio/studio/job.py', '--',
           '--mode', 'anim', '--range', f'{first}-{last}', '--out', out, '--gpu', '1']
    if samples:
        cmd += ['--samples', str(samples)]
    if percent:
        cmd += ['--percent', str(percent)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    log = proc.stdout[-4000:] + proc.stderr[-2000:]
    if proc.returncode != 0:
        raise RuntimeError(f'Blender falhou no bloco {first}-{last}:\n{log}')
    frames = {}
    for name in sorted(os.listdir(out)):
        if name.startswith('frame_') and name.endswith('.png'):
            with open(os.path.join(out, name), 'rb') as fh:
                frames[int(name[6:11])] = fh.read()
    return {'frames': frames, 'gpu': [l for l in log.splitlines() if l.startswith('ESTUDIO_GPU')][:1]}


def _pack(blend):
    """Empacota fontes/imagens dentro de uma cópia do .blend usando o Blender local."""
    sys.path.insert(0, SCRIPTS)
    import estudio  # noqa: E402  (mesmo localizador de Blender da CLI)
    blender = estudio.find_blender()
    if not blender:
        raise SystemExit('Blender local não encontrado (rode estudio.py doctor).')
    packed = os.path.splitext(blend)[0] + '_nuvem.blend'
    expr = ("import bpy; bpy.ops.file.pack_all(); "
            f"bpy.ops.wm.save_as_mainfile(filepath=r'{os.path.abspath(packed)}', copy=True, compress=True)")
    subprocess.run([blender, '-b', blend, '--python-expr', expr], check=True, capture_output=True)
    return packed


def _range(blend, frames):
    if frames:
        a, b = frames.split('-')
        return int(a), int(b)
    sys.path.insert(0, SCRIPTS)
    import estudio  # noqa: E402
    blender = estudio.find_blender()
    expr = "import bpy; s=bpy.context.scene; print('ESTUDIO_RANGE', s.frame_start, s.frame_end)"
    r = subprocess.run([blender, '-b', blend, '--python-expr', expr], capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.startswith('ESTUDIO_RANGE'):
            _, a, b = line.split()
            return int(a), int(b)
    raise SystemExit('não consegui ler o intervalo de quadros; passe --frames a-b')


@app.local_entrypoint()
def main(blend: str = 'cena.blend', frames: str = '', chunk: int = 10, samples: int = 0, percent: int = 100,
         out: str = 'render/frames', gpu: str = 'L4'):
    if gpu != os.environ.get('ESTUDIO_GPU', 'L4'):
        print(f'Para trocar a GPU, rode com a variável de ambiente ESTUDIO_GPU={gpu} (a GPU é fixada na função).')
    first, last = _range(blend, frames)
    os.makedirs(out, exist_ok=True)
    todo = [f for f in range(first, last + 1) if not os.path.exists(os.path.join(out, f'frame_{f:05d}.png'))]
    if not todo:
        print('todos os quadros já existem em', out)
        return
    packed = _pack(blend)
    with open(packed, 'rb') as fh:
        data = fh.read()
    blocks, cur = [], [todo[0], todo[0]]
    for f in todo[1:]:
        if f == cur[1] + 1 and f - cur[0] < chunk:
            cur[1] = f
        else:
            blocks.append(tuple(cur))
            cur = [f, f]
    blocks.append(tuple(cur))
    print(f'{len(todo)} quadros em {len(blocks)} blocos de até {chunk} -> {len(blocks)} GPUs em paralelo')
    args = [(data, a, b, samples, percent) for a, b in blocks]
    done = 0
    for res in render_chunk.starmap(args, order_outputs=False):
        for f, png in res['frames'].items():
            with open(os.path.join(out, f'frame_{f:05d}.png'), 'wb') as fh:
                fh.write(png)
            done += 1
        print(f'  {done}/{len(todo)} quadros', res.get('gpu') or '')
    print('pronto ->', out, '| agora: estudio.py assemble --frames', out)
