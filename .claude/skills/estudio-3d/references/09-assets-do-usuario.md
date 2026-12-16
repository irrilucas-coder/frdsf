# 09 · Arquivos do usuário (assets)

A skill trabalha de dois jeitos, e os dois são normais:

- **Do zero (padrão):** tudo modelado em código (`box`, `lathe`, `mascot`, `robot`...). Nada baixado.
- **Com os arquivos do usuário:** ele manda o modelo 3D do produto, a arte da embalagem, o logo, fotos, uma
  gravação de tela, a fonte da marca, a locução. Você usa **o que ele mandou, fielmente**, e constrói o resto
  (cenário, luz, câmera, animação, som) em código.

Misturar é o caso mais comum: o tênis dele (GLB) num palco feito por você, com a caixa dele (PNGs) ao lado.

## 1. Onde cada coisa fica

| Pasta do projeto | O que vai lá | Como você trata |
|---|---|---|
| `assets/` | Coisas para **USAR** no filme: modelos, artes, logo, fontes, vídeos para telas, HDRI, texturas | Entram na cena exatamente como vieram |
| `referencias/` | Coisas só para **OLHAR**: estilo, cor, composição, movimento, um comercial que ele gostou, fotos do produto que não existe em 3D | Analise e descreva; nunca copie quadro a quadro |
| `audio/` | Locução, trilha, efeitos que ele forneceu | `mix --voice`, `mix --music`, `st.audio` |

Arquivo jogado solto na conversa? Copie para a pasta certa e diga onde pôs. Na dúvida entre usar e olhar,
pergunte ("essa foto é para eu recriar a garrafa ou só a luz?").

## 2. Sempre comece com `inspect`

```
python <skill>/scripts/estudio.py inspect NOME/assets              # a pasta toda (subpastas incluídas)
python <skill>/scripts/estudio.py inspect produto.glb caixa.png     # arquivos soltos
```

Para cada arquivo ele diz o tipo, os números que importam e a função para usar:

- **Modelo 3D**: abre no Blender, informa tamanho no arquivo (X Y Z), eixo mais longo, se a escala parece errada
  (cm/mm), triângulos, materiais, **texturas faltando**, rigs, animações e shape keys, e renderiza **4 vistas**
  (frente, 3/4, lado, cima) num estúdio neutro → `_inspecao/<nome>/vistas_folha.jpg`. **Abra e olhe.**
- **Imagem**: resolução, se tem transparência, se é pequena demais para tela cheia.
- **Vídeo**: resolução, fps, duração e uma folha de contato.
- **Áudio**: duração e volume (LUFS).
- **SVG, fonte, HDRI, pasta de texturas PBR, PDF/AI**: o caminho certo para cada um.

Depois disso, **diga ao usuário o que recebeu e como vai usar cada arquivo**, e peça o que falta, antes do roteiro.

## 3. Tipo de arquivo → o que fazer

| Ele mandou | Use | Observações |
|---|---|---|
| Modelo 3D (GLB/GLTF, FBX, OBJ, STL, PLY, USD/USDZ, ABC, BLEND) | `raiz = st.import_model(arq, size=0.28, fit='depth')` | Prefira GLB (texturas embutidas). Anime a `raiz` |
| Modelo sem material (STL, CAD, cinza) | `st.replace_materials(raiz, M.plastic('#hex'))` | `keep=('vidro',)` preserva peças pelo nome |
| Modelo animado / com rig | `st.shift_animation(raiz, S(1.2), speed=1)` | A animação dele começa quando você quiser |
| Arte da embalagem, uma imagem por face | `st.package_box((l, p, a), faces={'front': ..., 'right': ...})` | Medidas reais em metros; frente olha para -Y (câmera) |
| Arte planificada (dieline inteira) | Peça as faces exportadas separadas, ou recorte com ffmpeg `crop` nas medidas da faca | Cada imagem é esticada na sua face: exporte na proporção da face |
| Rótulo de garrafa/lata/pote (arte 360°) | `material=M.label(arte, z0, z1, seam=180)` num `cylinder` ou `lathe` | z0..z1 = base e topo do rótulo; o objeto começa em z=0. `seam` gira a emenda para trás |
| Logo | `st.svg_logo(arq.svg, width=..., depth=...)` | **Nunca redesenhe.** PDF/AI/PNG: peça o SVG ("contornado", com texto em curvas) |
| Foto, pôster, PNG recortado, print de tela | `st.image_plane(img, height=...)` | Proporção da imagem mantida; transparência respeitada; `emissive=True` para telas e luminosos |
| Imagem como textura repetida | `M.image(img)` num objeto com UV | Ou `M.scanned` se for um conjunto PBR |
| Gravação de tela, vídeo para TV/outdoor/celular | `tela.data.materials[0] = M.video(arq, start=S(1))` num `image_plane` | Começa no quadro `start`, repete se `loop=True` |
| Fonte da marca (.ttf/.otf) | `st.text('...', font=arq)` | Texto exato do usuário |
| HDRI (.hdr/.exr) | `st.world_hdri(arq, strength=1, rotation=...)` | Reflexos e luz reais do ambiente dele |
| Pasta de texturas PBR | `M.scanned(pasta, size=...)` | Acha cor, rugosidade, normal, deslocamento pelo nome |
| Locução | `mix --voice audio/vo.wav` | **A duração da locução manda no roteiro**: ajuste as cenas a ela |
| Trilha | `mix --music audio/trilha.mp3` | Corte o filme na batida; confirme que ele tem direito de uso |
| Foto do produto sem modelo 3D | Referência: recrie em código (`lathe`, `box`, `package_box`) com as medidas reais | Mostre still lado a lado com a foto para aprovação |
| Vídeo de referência | `inspect` → folha de contato; descreva câmera, ritmo, luz | Não copie quadro a quadro |

## 4. Modelos 3D: o que costuma dar errado

- **Escala.** FBX vem em centímetros, STL em milímetros, GLB de loja às vezes gigante. Sempre peça **a medida real**
  e passe `size=` (em metros) com o `fit` do eixo que você conhece: `fit='height'` (garrafa), `'depth'` (tênis,
  carro: comprimento em Y), `'width'` (X), `'max'` (o maior lado). A luz, o foco e o motion blur dependem disso.
- **Orientação.** Olhe as 4 vistas. Se a frente do produto não está virada para a câmera (-Y), gire a raiz:
  `st.import_model(..., rotation=(0, 0, 180))`. Deitado? `rotation=(90, 0, 0)`.
- **Texturas faltando** (OBJ/FBX com caminhos de outra máquina): o relatório lista os arquivos. Peça a pasta de
  texturas ou o GLB exportado com texturas embutidas. Não invente uma textura no lugar da dele.
- **Pesado demais** (milhões de triângulos, scan): funciona no Cycles, mas a prévia fica lenta. Avise; use
  `--engine eevee` nas prévias.
- **Materiais do arquivo** costumam vir sem graça. Pode melhorar a *aparência* (verniz, rugosidade, vidro de verdade)
  mantendo as **cores e a arte** dele; mostre antes/depois em still. Cor da marca é intocável.
- **Rig e animações**: o relatório mostra ossos e clipes. Use a animação dele com `shift_animation`, ou anime a raiz
  inteira (girar no pedestal, cair, pular). Para posar ossos, use `bpy` direto (`raiz.children` → armature →
  `pose.bones`).
- **Câmeras e luzes** que vieram no arquivo são descartadas: a luz e a câmera são da cena.
- `.blend` do usuário: os objetos são anexados (append) com materiais e modificadores.

## 5. Direitos, downloads e honestidade

- Arquivo do usuário = ele tem o direito de usar. Se parecer de terceiros (modelo de loja, música famosa, logo de
  outra marca), pergunte se ele tem licença antes de entregar.
- **Baixar** qualquer coisa (modelo, textura, HDRI, música) só com OK, dizendo de onde, o tamanho e a licença.
- Não "melhore" o logo, o texto da embalagem ou a forma do produto dele. Ajuste só luz, material e câmera.
- Se um arquivo não serve (resolução baixa, texturas faltando, PDF em vez de SVG), diga o que precisa e por quê, e
  ofereça a alternativa (recriar em código, usar menor na cena) em vez de seguir com algo que vai ficar ruim.

## 6. Exemplo: comercial do produto dele

```python
import os
import studio as st
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
S, M = st.sec, st.M
st.new_scene(fps=30, seconds=8, resolution=(1920, 1080))
st.cyclorama(color='#101114')
tenis = st.import_model(os.path.join(A, 'tenis.glb'), size=0.28, fit='depth', rotation=(0, 0, 90))
caixa = st.package_box((0.34, 0.22, 0.12), faces={'front': os.path.join(A, 'caixa_frente.png'),
                       'top': os.path.join(A, 'caixa_tampa.png')}, location=(0.35, 0.15, 0))   # já nasce apoiada no chão
logo = st.svg_logo(os.path.join(A, 'logo.svg'), width=0.5, depth=0.03, material=M.chrome(), location=(0, 0.4, 0.6))
cam = st.camera(lens=50, location=(0, -1.6, 0.35), target=tenis, fstop=2.8, focus=tenis)
st.light_preset('produto', target=tenis)
st.turntable(tenis, 1, S(8), degrees=180)
st.cycles(samples=128)
```

Antes de escrever isso: `inspect assets`, olhar as vistas, confirmar medidas e orientação com o usuário.
