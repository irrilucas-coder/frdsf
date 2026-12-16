# 03 · Pipeline Blender: CLI, projeto e API `studio`

## Sumário
1. Como as peças se encaixam · 2. Convenções · 3. Projeto e CLI · 4. API `studio` (cena, formas, materiais, luzes,
câmera, movimento, personagem, som, render) · 5. Blender ao vivo (MCP) · 6. Erros comuns e depuração

## 1. Como as peças se encaixam

```
cena.py (você escreve)  --estudio.py build-->  Blender -b (bootstrap.py roda cena.py)  -->  cena.blend + cena_cues.json
cena.blend  --stills/preview/render-->  Blender -b cena.blend --python job.py  -->  render/... PNG
cena_cues.json  --sound-->  Chrome headless + kit SOUND  -->  WAV  --ffmpeg-->  preview.mp4 / final.mp4
```

- `cena.py` é Python puro do Blender com o pacote `studio` (em `<skill>/scripts/studio`). A CLI coloca esse pacote no
  caminho; fora da CLI, o cabeçalho dos modelos procura `ESTUDIO_SCRIPTS` ou `~/.*/skills/estudio-3d/scripts`.
- `studio` é ajuda, não gaiola: qualquer `bpy` funciona junto (`import bpy` e use à vontade).
- O script é determinístico: rodar duas vezes dá a mesma cena. Mudou algo? Edite `cena.py` e rode de novo:
  `stills`, `preview` e `render` recebendo o `.py` sempre remontam a cena (leva segundos); recebendo o `.blend`,
  usam o arquivo como está (útil se alguém ajustou a cena à mão no Blender).
- `st.finish()` é chamado sozinho no fim (salva o `.blend` e exporta as deixas de som).

## 2. Convenções (siga para os presets funcionarem)

- Metros, Z para cima. **A câmera fica em -Y olhando para +Y**; a frente dos personagens e textos é -Y.
- O chão é z = 0. `box`, `capsule`, `cylinder`, `blob` nascem com a origem na base (`on_floor=True`): `location`
  z=0 = apoiado no chão. Squash e pulo usam a origem como pivô.
- Rotação em GRAUS em `place`/formas (`rotation=(90, 0, 0)`); em chaves de animação, radianos (`st.rot(0, 0, 90)`).
- Tempo em segundos no roteiro, quadros no código: `S = st.sec; S(1.5)` = quadro de 1,5 s (cena começa no 1).
- Cores em hex sRGB (`'#ff6b4a'`); `st.rgb` converte para linear.
- Nomes em português sem acento (`'tampa'`, `'pedestal_1'`), coleções `Cenario`, `Personagem`, `Luzes`, `Camera`.

## 3. Projeto e CLI

```
meu_video/
  briefing.md  roteiro.md  cena.py
  referencias/    (imagens, vídeos, logo.svg do usuário)
  audio/          (música, voz, efeitos do usuário)
  render/         stills/ preview_frames/ frames/ preview.mp4 final.mp4 folhas de contato
  cena.blend  cena_cues.json   (gerados)
```

Comandos (todos aceitam `--blender CAMINHO`):

```
python <skill>/scripts/estudio.py new meu_video --from mascote|produto|explicativo|vazio
python <skill>/scripts/estudio.py build meu_video/cena.py
python <skill>/scripts/estudio.py stills meu_video/cena.py --seconds 0.5,2,3.5 [--samples 64 --percent 50]
python <skill>/scripts/estudio.py stills meu_video/cena.py --count 6        # espalhados pelo filme
python <skill>/scripts/estudio.py preview meu_video/cena.py [--engine eevee|workbench|cycles] [--step 2] [--range a-b] [--no-sound]
python <skill>/scripts/estudio.py estimate meu_video/cena.py
python <skill>/scripts/estudio.py render meu_video/cena.py [--samples 128] [--noise 0.01] [--range 1-120]
         [--percent 100] [--format PNG|JPEG|OPEN_EXR] [--transparent] [--overwrite] [--no-video] [--no-sound]
python <skill>/scripts/estudio.py qa meu_video/render/final.mp4
python <skill>/scripts/estudio.py voz narracao.txt --split --out meu_video/audio/vg.wav     # voz guia por frase
python <skill>/scripts/estudio.py animatic plano.json [--final --grade "..."]               # animatic / montagem
```

- `render` é retomável: quadros prontos são pulados; vários processos/máquinas podem dividir a mesma pasta.
- Se só parte dos quadros existe (um `--range` sozinho), o vídeo sai como `parcial_A-B.mp4`, nunca `final.mp4`.
- Scripts com outro nome na mesma pasta (`era_01.py`) gravam em `render/era_01/`.
- Mudou só um trecho? `render --range 90-140 --overwrite` e depois `assemble` (ou `render` de novo, que remonta).
- `--transparent` grava PNG com alfa (fundo trocável na edição; `assemble --transparent` gera ProRes 4444).
- Saída direta do Blender (para depurar): `blender -b cena.blend --python <skill>/scripts/studio/job.py -- --mode
  stills --frames 1,40 --out pasta`.

## 4. API `studio` (`import studio as st`)

### 4.1 Cena e utilidades (core)
| Função | Uso |
|---|---|
| `new_scene(fps=30, seconds=None, frames=None, resolution=(1920,1080), look='AgX - Medium High Contrast', view='AgX', exposure=0, seed=7)` | Cena vazia (apaga tudo, inclusive deixas). Vertical: `resolution=(1080,1920)` |
| `color_management(view, look, exposure)` | `'AgX'` + looks `'AgX - Punchy'`, `'AgX - Base Contrast'`, `'AgX - Medium High Contrast'`; `'Khronos PBR Neutral'` para cores de marca exatas |
| `sec(s)` · `fps()` · `frames()` | Segundos → quadro; fps; (início, fim) |
| `collection(nome)` · `link(ob, coll)` | Organização |
| `place(ob, location, rotation(graus), scale, parent, coll)` | Posicionar/aparentar |
| `empty(nome, location, size, kind, parent)` | Pivôs, alvos de olhar e de câmera, raízes de grupos |
| `bounds(ob ou lista)` → `(min, max, centro, tamanho)` | Medir para enquadrar e encostar |
| `origin_to(ob, 'BOUNDS_BOTTOM'\|'BOUNDS_TOP'\|'BOUNDS_CENTER')` | Pivô onde a física pede (pés para pular) |
| `bevel(ob, width, segments, angle)` | **Bordas arredondadas: o maior salto de "CG" para "produto"** |
| `subsurf` · `solidify(ob, esp, offset)` · `displace` · `array` · `boolean(ob, cortador, 'DIFFERENCE')` · `apply_modifiers` | Modificadores |
| `rgb(hex)` · `kelvin(k)` · `palette(*hex)` · `rng(seed)` | Cores e aleatório reproduzível |
| `save(path)` · `info()` · `finish()` | Salvar/resumo (a CLI chama `finish`) |

Grupos: crie um `empty` como pivô e faça `peca.parent = pivo` (atribuição direta: a posição da peça vira LOCAL ao
pivô, como no `cena_produto.py`). Anime o pivô.

### 4.2 Formas (shapes)
Todas aceitam `material, location, rotation, scale, coll, name`.

| Função | Para quê |
|---|---|
| `box(size=(x,y,z), radius=0.03, segments=4, on_floor=True)` | Caixas arredondadas, pedestais, telas, prédios |
| `sphere(radius, on_floor=False)` · `capsule(radius, height)` · `blob(radius, lumps, seed, squash)` | Corpos, olhos, pedras, nuvens, massinha |
| `cylinder(radius, depth, bevel_radius)` · `cone(radius, depth, top, segments)` · `torus(major, minor)` | Latas, tampas, botões, play (`cone(segments=3)`), anéis, laços |
| `lathe([(raio, z), ...], segments, close)` | **Torneado**: garrafas, frascos, copos, vasos, lâmpadas, foguetes |
| `tube([(x,y,z), ...], radius, taper, closed)` | Cabos, neon, braços, trilhas, setas curvas |
| `plane(size)` · `floor(size, color)` · `cyclorama(width, depth, height, radius, color)` | Chão e fundo infinito de estúdio |
| `text(texto, size, depth, bevel_depth, font='bold'\|'regular'\|'rounded'\|'serif'\|'mono'\|caminho.ttf, align, spacing)` | Texto 3D de pé virado para a câmera |
| `svg_logo(caminho, width, depth, bevel_depth, material=None, keep_colors=True, emissive=0)` | **Logo do usuário** (nunca desenhe um): uma malha, centrada, `width` m de largura, cores do SVG mantidas (ou `emissive=3` para acender), formas sobrepostas sem cintilar |
| `import_model(caminho, size=None, fit='max'\|'height'\|'width'\|'depth', on_floor=True, center=True, shade=None)` → empty pai | **Modelo do usuário** (GLB/GLTF, FBX, OBJ, STL, PLY, USD/USDZ, ABC, BLEND): tira câmeras/luzes do arquivo, põe tudo sob um empty, `size` = medida real em metros, no chão e centrado; `root['asset']` guarda o relatório |
| `asset_info(raiz)` | O relatório do import: tamanhos, triângulos, materiais, texturas faltando, rigs, animações, shape keys |
| `replace_materials(raiz, mat, keep=())` | Troca o material de todas as malhas (STL/CAD cru, cinza) por um material da skill |
| `shift_animation(raiz, quadro, speed=1.0)` | A animação que veio no arquivo passa a começar em `quadro` (e mais rápida/lenta) |
| `image_plane(caminho, height=1.0, width=None, emissive=False)` | Imagem do usuário em pé, na proporção dela: foto, pôster, PNG recortado (transparência respeitada), print de tela |
| `package_box(size=(l,p,a), faces={'front': img, 'back', 'left', 'right', 'top', 'bottom'}, color, radius, coat)` | **Embalagem** com a arte de cada face (frente virada para -Y); faces sem imagem ficam em `color` |

### 4.3 Materiais (`st.M`)
`plastic(cor, rough=0.32, coat)` · `matte` · `clay(cor, fingerprints=True)` · `rubber` · `metal(cor, rough, brushed)` ·
`chrome` · `gold(rough)` · `glass(cor, rough, ior)` · `liquid(cor)` · `emission(cor, força)` · `neon(cor, força)` ·
`car_paint(cor, flakes)` · `plush(cor)` · `fabric` · `skin` · `ceramic` · `paper` · `cardboard` · `concrete` ·
`wood(claro, escuro, scale)` · `gradient(top, bottom, axis, emissive)` · `image(caminho, emissive)` (rótulos, telas) ·
`label(arte, z0, z1, seam=0)` (rótulo envolvente 360° em garrafa/lata, sem UV; z0..z1 = base/topo do rótulo
no objeto, que começa em z=0) · `video(caminho, emissive=True, start=1, loop=True)` (vídeo do usuário tocando numa
tela; use num `image_plane` ou objeto com UV) · `eye_white` · `iris` · `hair(cor)` · `shadow_catcher(ob)` · `holdout()` · `principled(nome, cor, rough, metal,
rough_var, bump, **soquetes)` · `add_bump(m, força, escala, kind)` · `assign(ob, mat, slot, faces)` ·
`scanned(pasta_ou_dict, size=1.0, tint, bump, displacement, rough_mul)` (material ESCANEADO de arquivos que o
usuário deu ou aprovou baixar: acha `_diff/_rough/_nor_gl/_disp` na pasta, projeção em caixa sem UV, `size` =
metros por repetição).
Guia de uso e receitas: `05-materiais-luz.md`.

### 4.4 Luz e mundo (lights)
| Função | Uso |
|---|---|
| `light_preset('pixar'\|'produto'\|'dramatico'\|'noite'\|'por_do_sol'\|'neon', target=obj_ou_ponto, **kw)` | Um visual de luz numa linha |
| `three_point(target, distance, key_power, ratio=3.5, warm, cool, key_side=-1, height, softness)` | Principal/preenchimento/contorno que escalam com o tamanho do alvo |
| `area(nome, location, target, power, size, size_y, temperature, spread, visible)` | Softbox/régua. `spread<180` = colmeia (poça de luz) |
| `spot(nome, location, target, power, angle, blend, radius)` · `point(...)` · `sun(elevation, azimuth, strength)` | Palco, práticas, sol |
| `world_color(cor, força)` · `world_gradient(top, horizon, bottom, força, camera_color)` · `world_sky(elevation, rotation, model)` | Mundo/ambiente (o que o vidro e o metal refletem) |
| `world_hdri(caminho, strength, rotation, camera_color, blur)` | Céu FOTOGRAFADO (.hdr/.exr) como luz e reflexo; só com arquivo do usuário ou download aprovado |

### 4.5 Câmera (`st.camera` e `st.shot`)
`camera(nome, lens=50, location, target, focus=obj_ou_distância, fstop, active=True)` cria câmera mirando um alvo
(empty) que pode ser animado. `dof(cam, focus, fstop)`, `frame_objects(cam, obs, margin)`, `cut(quadro, cam)`
(vários planos num .blend), `target_of(cam)`.
Movimentos: `shot.dolly(cam, para, f0, f1, ease, by)` · `shot.push_in(cam, f0, f1, amount)` · `shot.orbit(cam, f0, f1,
degrees, center, height)` · `shot.crane(cam, f0, f1, up)` · `shot.zoom(cam, lens, f0, f1)` · `shot.dolly_zoom` ·
`shot.look(cam, ponto, f0, f1)` (pan/tilt e chicote) · `shot.rack_focus(cam, a, b, f0, f1)` · `shot.handheld(cam,
força)` · `shot.shutter(shutter=0.55)`. Mover câmera E alvo juntos = travelling lateral (veja `cena_explicativo.py`).

### 4.6 Movimento (motion: também em `st.` direto)
| Função | Uso |
|---|---|
| `key(owner, prop, quadro, valor, index, interp)` · `keys(owner, prop, [(q, v), ...])` · `hold` · `rot(*graus)` | Chaves à mão |
| `move(ob, a, b, f0, f1, ease)` · `tween(owner, prop, a, b, f0, f1, ease, index)` | Interpolação com easing (`st.E`: linear, in, out, inout, sine, smooth, expo_out, expo_inout, back_out, back_in, back_inout, elastic_out, bounce_out). `tween` aceita número ou vetor/cor: `tween(luz.data, 'color', st.kelvin(6500), st.rgb('#ffe2b8'), f0, f1)`, `tween(luz.data, 'energy', 300, 90, f0, f1)` |
| `bake(owner, prop, fn, f0, f1, index, step, by_frame)` | Qualquer função do tempo vira chaves (física, ondas, padrões) |
| `spring_to(owner, prop, a, b, f0, frames, freq, damping)` · `spring(t)` | Mola: chega, passa do ponto, volta, assenta |
| `anticipate(owner, prop, a, b, f0, f1, amount, wind)` | Preparação contrária + overshoot |
| `squash(ob, quadro, amount)` · `stretch(ob, f0, f1, amount)` | Amassa e estica com volume constante |
| `hop(ob, f0, f1, to, height, anticipation)` · `drop(ob, f0, from_z, to_z, bounces, restitution)` | Pulo e queda com gravidade real |
| `pop_in(ob, quadro, frames, overshoot)` · `pop_out` · `visible(ob, quadro, on)` | Aparecer/sumir com mola |
| `delay(origem, destino, prop, frames)` | Sobreposição/atraso (pelo, antenas, seguidores) |
| `noise(owner, prop, index, strength, scale, f0, f1, seed)` · `breathe(ob)` | Vida contínua: deriva, tremor, respiração |
| `turntable(ob, f0, f1, degrees)` · `follow_path(ob, pontos, f0, f1)` | Giro de produto, trajetos |
| `stagger(objetos, fn(o, quadro), f0, step)` | Cascatas (ícones, letras, cartões) |
| `on_twos(step=2)` | Visual stop-motion (cada pose dura 2 quadros) |
| `value_at(owner, prop, quadro, index)` | Valor ANIMADO num quadro (base para encadear) |
| `shape_key(ob, nome, quadro, valor)` | Formas de boca, morphs |

Tudo parte do valor animado no quadro inicial, então dá para encadear (`crane` e depois `push_in`; `hop` e depois
outro `hop`). Receitas de atuação em `04-animacao.md`.

### 4.7 Personagem (character)
`mascot(nome, color, height=1.0, style='vinyl'|'plush'|'clay'|'fur', eye_color, belly, location, eyes, arms, feet,
mouth, fur_length)` → `Puppet` com `root` (pivô no chão: mover/pular/virar), `body` (respira/balança), `shell`
(malha do corpo: alvo de luz), `eyes`, `lids` (pálpebras), `look` (empty que os olhos seguem), `arms` (ombros:
[esquerdo da tela, direito]), `feet`, `mouth`, `height`.
Ações: `look_at(ch, ponto, quadro)` · `eyes_then_body(ch, ponto, quadro, delay=4)` · `turn(ch, graus, quadro)` ·
`blink(ch, quadro)` · `auto_blinks(ch)` · `wave(ch, side, frame, cycles)` · `talk(ch, f0, f1)` · `idle(ch)` ·
`fur(ob, length, color, tip, density)` (pelo real; `density=1` ≈ 2 milhões de fios num mascote de 1 m).
`robot(nome, color, height=0.15, head_color, eye_color, screen_color, glow, location, wheels, antenna, arms)` →
o mesmo `Puppet` (todas as ações acima funcionam) + `head` (pivô do pescoço: inclinar/acenar com a cabeça),
`screen` (tela do peito: troque o material para mostrar ícone/"feito"), `hands` [E, D] (pais das ferramentas),
`top` (topo da cabeça), `antenna` (pivô: balance nas paradas), `wheels`. `roll(ch, de, para, f0, f1)` anda com
as rodas girando pela distância e inclina o corpo na saída e na parada. Construa cada robô em volta da sua
ferramenta (`11-formatos-comerciais.md` §2).
Personagens próprios: monte com formas + `empty` como ossos (pivôs nas articulações) e anime os pivôs; para rig com
ossos use `bpy` direto (armature) quando precisar de deformação.

### 4.8 Som (cues)
`cue(quadro, som, gain, pan, **opções)` · `bed(nome, f0, f1, gain)` · `music('pad'|'pulse'|'chip', f0, f1, bpm,
chords, gain)` · `audio(caminho, quadro, gain_db, role='music'|'voice'|'sfx', fade_in, fade_out, trim)` ·
`st.cues.tone(...)` / `st.cues.noise(...)` (sons sob medida). Catálogo e mixagem: `07-som.md`.

### 4.9 Render
`cycles(samples=128, noise=0.01, denoise=True, bounces='rapido'|'padrao'|'vidro'|'pelo', motion_blur=True,
shutter=0.55, transparent=False, caustics=False)` · `eevee(samples=32)` · `workbench()` · `gpu()` ·
`output(caminho, fmt, depth)` · `simplify()`. A CLI sobrescreve amostras/resolução nas prévias; a cena guarda o
padrão do render final.

## 5. Blender ao vivo (agentes com MCP do Blender)

Se o agente tem ferramentas que executam código num Blender aberto (ex.: `execute_blender_code`), dá para montar a
mesma cena na viewport para o usuário acompanhar:

```python
import sys; sys.path.insert(0, r'<skill>/scripts')
import importlib, studio; importlib.reload(studio)
exec(open(r'<projeto>/cena.py', encoding='utf-8').read())
```

Cuidado: `new_scene()` apaga a cena aberta — pergunte antes de rodar num arquivo do usuário (use um arquivo novo).
Renders finais continuam pela CLI (em segundo plano, retomáveis, sem travar a interface).

## 6. Erros comuns e depuração

- A CLI mostra `ESTUDIO_ERRO` com o traceback do `cena.py`: leia a linha indicada.
- **Objeto some ou aparece no lugar errado depois de aparentar**: use `filho.parent = pivo` com a posição do filho já
  em coordenadas locais (ou `place(..., parent=pivo)`).
- **Movimento "pula" no início de um trecho**: chaves antigas na mesma propriedade. Cada função começa do valor
  animado (`value_at`); se você escreveu chaves à mão, confira com `st.value_at(ob, 'location', q)`.
- **Mola atravessando o chão**: troque `spring_to` por `drop`/`hop`, ou use `anticipate` (overshoot pequeno).
- **Faixa escura em diagonal no chão**: borda do plano de uma luz de área (só ilumina na frente dela). Afaste a luz,
  aumente-a ou ponha-a do lado da câmera (o preset de preenchimento já faz isso).
- **Texto ilegível/pequeno**: no vídeo vertical, texto ≥ 6 % da altura do quadro; menos DOF onde há texto.
- **Branco estourado**: menos potência na principal, `exposure=-0.5` no `new_scene`, ou look 'AgX - Base Contrast'.
- **Cores da marca lavadas pelo AgX**: `look='AgX - Punchy'` ou `view='Khronos PBR Neutral'` (ver `05`).
- **Render lento**: `estimate` primeiro; menos amostras + denoise, `bounces='rapido'`, `--percent 75`, `simplify`,
  pelo com menos `children`, desligue cáusticas.
- **Sem GPU**: Cycles roda na CPU (lento). Use EEVEE para prévias e considere a nuvem para o final (com OK).
