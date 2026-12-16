# 05 · Materiais, luz, cor e render

## Sumário
1. Materiais por visual · 2. Receitas (vidro, líquido, logo de vidro, rótulo, tela, neon, massinha, pelúcia e pelo,
metal, pintura de carro) · 3. Luz (presets e à mão) · 4. Mundo e reflexos · 5. Cor (AgX, marca, exposição) ·
6. Render (amostras, saltos, ruído, transparência) · 7. Velocidade

## 1. Materiais por visual (tudo procedural: sem texturas baixadas)

| Visual | Materiais `st.M.` |
|---|---|
| Brinquedo de vinil / Pixar | `plastic(cor, 0.3, coat=1)`, olhos `eye_white` + `iris` |
| Pelúcia | `plush(cor)` (sheen) ou pelo real `st.fur(...)` com `hair(cor)` |
| Massinha (stop-motion) | `clay(cor)` (subsuperfície + digitais) + `on_twos` |
| Produto premium | `glass`, `liquid`, `gold`, `metal(brushed=True)`, `ceramic`, `matte` escuro no pedestal |
| Papel / pop-up / diorama | `paper`, `cardboard`, `matte`, `wood` |
| Neon / noite | `neon(cor)` em `tube`, `concrete`, chão molhado = `principled(rough=0.08)` escuro |
| Tecnologia / interface | `emission` (telas), `glass` (placas), `matte` branco, `image(png, emissive=True)` para telas |
| Carro / objeto pintado | `car_paint(cor, flakes=True)`, `chrome`, `rubber` |

Regras: tudo real tem borda arredondada (`bevel`); varie levemente a rugosidade (`principled(..., rough_var=0.1)`);
um acento de cor por filme; neutros com um leve tom (nunca cinza puro, nunca branco 100 %).

## 2. Receitas

**Vidro com líquido** (o `cena_produto.py` faz isso):
```python
vidro = st.lathe(perfil, material=st.M.glass('#ffffff', 0.0, 1.5))
st.solidify(vidro, 0.005, -1)                        # parede de vidro, oco por dentro
liquido = st.lathe(perfil_liquido, material=st.M.liquid('#f2a65a'))   # 0,5 mm MAIOR que a cavidade
st.cycles(samples=192, bounces='vidro')
```
O líquido levemente maior que a cavidade evita a "bolha de ar" escura na borda. Vidro precisa de algo para refletir:
réguas de luz (`st.area(..., size, size_y)` finas e altas) e fundo escuro.

**Logo de vidro** (com o SVG do usuário): casca de vidro grossa + miolo aceso.
```python
casca = st.svg_logo('referencias/logo.svg', width=2.0, depth=0.25, bevel_depth=0.04, material=st.M.glass('#ffffff', 0.02, 1.5))
miolo = st.svg_logo('referencias/logo.svg', width=1.85, depth=0.12, bevel_depth=0.0, emissive=3)   # cores do SVG acesas
# ou um degradê da marca: material=st.M.gradient('#7b2ff7', '#f107a3', axis='X', emissive=True, strength=4)
st.world_color('#07070a', 0.2)                        # fundo quase preto
st.area('brilho_marca', (0, 1.5, 1), (0, 0, 1), 300, 3, temperature=None, color='#7b2ff7')  # brilho da marca atrás
```

**Rótulo / arte do usuário** numa superfície: `st.M.image('referencias/rotulo.png')` num `plane` ou num anel
`lathe(..., close=False)`. A imagem é do usuário; não invente marcas de terceiros.

**Tela de celular / TV**: `box` fino escuro + `plane` com `st.M.image('tela.png', emissive=True, strength=1.5)`
ou `st.M.emission`. Interface desenhada em HTML vira PNG com `html_to_png.mjs` (ver `10-threejs.md`).

**Neon**: `st.tube(pontos, 0.02, st.M.neon('#ff3fa4', 25))`, luz que ele joga: `st.point` ou `st.area` da mesma cor
atrás, parede `concrete`/tijolo escuro, chão molhado refletindo. Liga/desliga: anime `inputs` da emissão com `tween`
ou `noise` para o tremido.

**Massinha**: `st.M.clay(cor)` em `blob`s e `capsule`s levemente tortos (`blob(lumps=0.15, seed=...)`), luz grande e
macia de cima/esquerda, `st.on_twos(step=2)` e um pouco de `noise` na potência da luz principal (pisca de pose em pose).

**Pelúcia e pelo**: `st.mascot(style='plush')` (feltro, rápido) ou `style='fur'` / `st.fur(ob, length=0.03,
density=1.0)` (pelo real, ~2 M fios, render 3–5x mais lento; `bounces='pelo'`). Fios finos, densos e penteados na
mesma direção; pelo grosso e bagunçado vira grama. Prévia: `simplify` (a CLI já usa) mostra ~10 % dos fios.

**Metal**: `metal('#cfd3d6', 0.22, brushed=True)` (aço escovado), `gold(0.15)`, `chrome()`; metal sem nada para
refletir parece cinza: dê réguas de luz e um mundo com gradiente.

**Pintura de carro**: `car_paint('#c8102e')` + luz em réguas compridas (linhas de reflexo desenham a carroceria).

## 3. Luz

`st.light_preset(nome, target=...)`:

| Preset | Visual | Bom para |
|---|---|---|
| `pixar` | principal quente, preenchimento frio grande do lado da câmera, contorno frio forte, mundo em gradiente | mascotes, personagens |
| `produto` | dois softboxes grandes + régua de cima + contorno, mundo branco | e-commerce, fundo claro |
| `dramatico` | uma principal lateral, sombras fundas, contorno fino, mundo escuro | revelações, trailers |
| `noite` | preenchimento azul-lua, principal prática quente | cenas noturnas |
| `por_do_sol` | céu físico com sol baixo dourado | exterior, nostalgia |
| `neon` | mundo escuro, contornos saturados | neon, tecnologia, festa |

À mão: `three_point(target, ratio=3.5, softness=1.5, key_side=-1)` e `area/spot/point/sun`. Regras:
- Tamanho da luz = maciez da sombra. Distância dobrou → potência ×4.
- Razão principal:preenchimento 3:1 (suave) a 8:1 (dramático).
- Contorno ≈ potência da principal, atrás e acima, para separar do fundo.
- `spread` 30–60° numa área = poça de luz (colmeia): ótimo para produto em fundo escuro.
- Luz de área só ilumina o que está NA FRENTE dela: se uma faixa escura cortar o chão em diagonal, afaste/aumente a
  luz ou mude-a para o lado da câmera.
- Mudança de luz conta história: anime `light.data.energy` ou a cor (`st.tween(luz.data, 'energy', 0, 300, f0, f1)`).
- Práticas (lâmpadas, telas, neon) visíveis na cena valem mais que luzes invisíveis.

## 4. Mundo e reflexos

- `world_gradient(top, horizon, bottom, força)`: estúdio suave; dá horizonte para os reflexos.
- `world_gradient(..., camera_color='#101114')`: ilumina com o gradiente mas a câmera vê um fundo escuro.
- `world_sky(elevation, rotation)`: céu físico com sol (exteriores) — sem HDRI baixado.
- `world_color('#07070a', 0.2)`: fundo de logo/produto premium.
- HDRI de verdade só se o usuário fornecer o arquivo ou aprovar o download. Com o arquivo:
  `st.world_hdri('referencias/ceu.hdr', strength=1.0, rotation=40)` (gire para posicionar o sol;
  `camera_color='#101114'` ilumina com a foto mas mostra fundo liso; `blur=0.5` suaviza o céu visto pela lente).
- Materiais escaneados (fotografados), também só com arquivos aprovados: `st.M.scanned('referencias/tijolo',
  size=0.8)` lê a pasta do conjunto PBR (cor `_diff`/`albedo`, `_rough`, normal `_nor_gl`, altura `_disp`),
  projeta em caixa (não precisa de UV); `tint='#ffcc99'` tinge, `displacement=0.02` desloca de verdade (malha
  subdividida), `rough_mul` ajusta o brilho. Quando o objetivo é "parecer filmagem real" (`11-formatos-comerciais.md`
  §3), céu fotografado + materiais escaneados é o caminho mais curto.

## 5. Cor

- **AgX** (padrão do Blender, faz as altas luzes rolarem como filme) com looks: `'AgX - Base Contrast'` (neutro),
  `'AgX - Medium High Contrast'` (padrão do `new_scene`), `'AgX - Punchy'` (cores vivas, mascotes, explicativos).
- AgX dessatura cores muito saturadas perto do branco. **Cor de marca exata**: `look='AgX - Punchy'` ou
  `view='Khronos PBR Neutral'` e confira o hex no still com um conta-gotas (pixels de áreas planas e bem iluminadas).
- Exposição: `new_scene(exposure=-0.5)` se estourar; prefira corrigir a luz.
- Arco de cor no filme: claro → branco na virada → quase preto no logo (ver `01-direcao.md`).
- Grade final leve no ffmpeg: `assemble --grade "eq=saturation=1.05:contrast=1.03"`.

## 6. Render

`st.cycles(samples, noise, denoise=True, bounces, motion_blur=True, shutter=0.55, transparent=False, caustics=False)`

| Cena | Amostras | `bounces` |
|---|---|---|
| Plástico/massinha/papel | 64–128 | `padrao` |
| Vidro, líquido, metal polido | 192–256 | `vidro` |
| Pelo real | 128–256 | `pelo` |
| Prévia | 16 (a CLI faz) | `rapido` |
| Cáusticas (luz através do vidro na mesa) | 512+, `caustics=True` | `vidro` |

- `noise` (limiar adaptativo) 0.01 final, 0.05 prévia; denoise OpenImageDenoise sempre ligado.
- Vaga-lumes (pontos brancos): `clamp_indirect=10` (padrão) ou menor; evite luzes minúsculas muito fortes.
- **Fundo transparente**: `render --transparent` (PNG RGBA). Para sombras no chão com fundo transparente use
  `st.M.shadow_catcher(chao)`. Assim, trocar a cor do fundo não exige refazer o 3D.
- **EXR** (`--format OPEN_EXR`) só se houver composição posterior.
- 4K: `new_scene(resolution=(3840, 2160))`; renderize com `--percent 50` nas prévias.

## 7. Velocidade

Meça com `estimate`. Para acelerar sem perder qualidade visível: menos amostras + denoise; `noise=0.02`;
`bounces='rapido'` em cenas foscas; `--percent 75` + upscale no ffmpeg; pelo com menos filhos; esconda o que está
fora do quadro (`ob.hide_render = True`); `persistent=True` (padrão) reaproveita dados entre quadros. GPU fraca ou
ausente: EEVEE na prévia e nuvem no final (`12-nuvem.md`, só com OK).
