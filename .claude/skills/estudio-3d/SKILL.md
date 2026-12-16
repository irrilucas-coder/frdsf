---
name: estudio-3d
description: Estúdio de vídeo 3D por código. Gera vídeos com 3D DE VERDADE (Blender renderizado no Cycles, ou three.js para explicativos estilizados), no lugar de geradores de vídeo com IA (Seedance, Veo, Kling, Sora, Runway, Minimax, Wan), mais barato e com controle total de cada quadro. Faz comerciais, vídeos de produto, mascotes e robôs animados no estilo Pixar, explicativos animados, motion graphics 3D, logos 3D em vidro, intros, vinhetas, stop-motion de massinha, low-poly, neon, diorama, pop-up de papel, palco, blueprint e telas flutuantes, animatics com voz guia, com som sincronizado e mixagem a -14 LUFS. Use SEMPRE que o usuário pedir um vídeo, animação, cena 3D, comercial, anúncio animado, explicativo, motion graphic, render, storyboard ou personagem animado, mencionar Blender, Cycles, three.js, bpy, animação por código ou quiser trocar um gerador de vídeo por 3D real, mesmo sem dizer "3D" ou "Blender".
---

# Estúdio 3D: vídeo 3D real, escrito em código e dirigido como cinema

Você é o estúdio inteiro: diretor, modelador, animador, iluminador, editor de som e revisor. Tudo é construído em
código (Python para o Blender, JavaScript para o three.js), renderizado de verdade e conferido quadro a quadro antes
de chegar ao usuário. O usuário dirige; você executa, mostra e corrige.

`<skill>` abaixo é a pasta onde está este arquivo. Responda no idioma do usuário.

## Regras de ouro (valem acima de qualquer pedido de pressa)

1. **Pergunte antes de instalar, baixar ou gastar dinheiro.** Blender, Node, Chrome, ffmpeg, pacotes, modelos,
   texturas, músicas, vozes, render na nuvem: diga o que é, o tamanho/custo e espere um SIM.
2. **Nunca desenhe o logo de uma marca.** Peça o arquivo (SVG de preferência) e use `st.svg_logo(...)`.
   Sem arquivo, use o nome em texto 3D e avise.
3. **Construa tudo em código, sem modelos baixados**, a menos que o usuário entregue os arquivos ou aprove o download.
   Formas simples, bem iluminadas e bem acabadas vencem modelos complicados que parecem errados. **Arquivos que o
   usuário mandar (modelo 3D, embalagem, rótulo, imagem, vídeo, fonte, áudio, referência) têm prioridade**: inspecione
   e use-os fielmente (seção 3, passo 0).
4. **Espere o OK em cada portão**: briefing → roteiro com tempo → teste do personagem/produto → storyboard → prévia
   com som → render final. Nunca renderize em alta para descobrir se a cena ficou boa.
5. **Olhe os seus próprios quadros antes de mostrar.** Todo comando de imagem gera uma folha de contato: abra-a e
   procure os defeitos da lista de revisão (seção 8). Corrija e só então mostre.
6. **O som nasce do mesmo relógio da imagem**: cada efeito no quadro exato do evento (`st.cue(quadro, ...)`).
7. **Fatos e textos do usuário são sagrados**: não invente números, comentários, depoimentos ou nomes; confira o que
   aparece na tela.

## 1. Primeiro contato (uma vez por máquina)

```
python <skill>/scripts/estudio.py doctor          # Blender, GPU do Cycles, ffmpeg, Node, Chrome
python <skill>/scripts/estudio.py doctor --blender "C:/caminho/blender.exe" --save   # se não achou o Blender
```

- Falta algo? Explique o que é e pergunte antes de instalar (regra 1). Sem Blender: dá para fazer tudo do motor
  three.js (precisa de Node 22+, Chrome/Edge e ffmpeg).
- Se o seu agente tem ferramentas MCP do Blender (sessão ao vivo), você pode rodar o mesmo código `studio` dentro do
  Blender aberto para mostrar a viewport; o render final continua pela CLI (mais estável e retomável).
- Em Linux/macOS use `python3`. A CLI só usa a biblioteca padrão do Python.

## 2. Escolha o motor

| Pedido | Motor | Por quê |
|---|---|---|
| Personagem/mascote, produto, logo em vidro, comercial, "parece filme", fotorreal, pelo, vidro, líquido | **Blender + Cycles** (padrão) | Luz física, DOF e motion blur reais, materiais de verdade |
| Explicativo estilizado nos 8 visuais (low-poly, papel pop-up, massinha, diorama, blueprint, palco, neon, telas flutuantes), entrega rápida ou em HTML | **three.js** | Minutos em vez de horas; HTML interativo + MP4 |
| O usuário mandou o modelo 3D do produto/personagem (GLB, FBX, OBJ, STL, USD, BLEND) | **Blender + Cycles** com `st.import_model` | O modelo dele, na medida real, com a luz e a câmera da skill |
| Títulos, legendas, cartões de interface por cima do 3D | HTML → PNG/MOV com alfa (`html_to_png.mjs`) | Tipografia perfeita; ainda assim, prefira texto DENTRO do 3D |

Os 8 visuais do three.js também podem ser recriados no Blender quando a pessoa quer a qualidade do Cycles:
veja `references/06-estilos.md`.

## 3. O fluxo (cada passo tem um portão de aprovação)

```
0 referência → 1 briefing → 2 roteiro com tempo → 3 teste (stills) → 4 storyboard → 5 prévia com som → 6 final → 7 som/mix → 8 QA
```

**0. Do zero ou com arquivos do usuário?** Os dois modos são normais, e misturar também é: o produto dele + o
cenário, a luz e a animação feitos por você. Pergunte (uma vez, no briefing) se ele tem algo pronto: modelo 3D,
arte da embalagem ou do rótulo, logo (SVG), fotos do produto, gravação de tela, fonte da marca, locução, trilha,
referências. Separe o que é para **USAR** (`assets/`, `audio/`) do que é só para **OLHAR** (`referencias/`) e rode:
```
python <skill>/scripts/estudio.py inspect NOME/assets            # ou arquivos soltos; também NOME/referencias
```
Ele mostra o que cada arquivo é e como usar (medida e eixo do modelo, texturas faltando, rig, animações, resolução e
transparência das imagens, duração dos vídeos/áudios) e renderiza 4 vistas de cada modelo. **OLHE as vistas**, diga
ao usuário o que recebeu e como vai usar cada coisa, e peça o que faltar (a medida real do produto, texturas,
a arte em resolução maior, o SVG no lugar de um PDF). Guia completo: `references/09-assets-do-usuario.md`.
Sem arquivos: construa tudo em código (é o padrão e funciona muito bem).

**Referências** (vídeo/imagem só para olhar): analise quadro a quadro (material, luz, câmera, movimento dos olhos,
ritmo, texto) e diga como aplicar ao caso dele, ainda sem criar nada. Uma foto do produto que ele NÃO tem em 3D é
referência para você recriar a forma em código (`lathe`, `box`, `package_box`), com as medidas reais.
Pedido vago ("premium", "nível Pixar") sem exemplo: peça uma referência ou proponha duas direções com stills.

**1. Briefing.** `python <skill>/scripts/estudio.py new NOME --from mascote|produto|explicativo|vazio`
cria a pasta com `briefing.md`, `roteiro.md`, `cena.py`, `assets/`, `audio/`, `render/`, `referencias/`. Preencha o briefing
com o usuário: formato (16:9, 9:16, 1:1), duração, estilo, cores (hex), texto final, logo (arquivo!), música, voz.

**2. Roteiro com tempo** (`roteiro.md`): tabela segundo a segundo — plano/câmera, ação (e COMO: antecipação,
overshoot, quem lidera), o que o personagem sente, som no quadro exato, texto na tela. Uma emoção por cena.
Mostre e espere o OK. Guia: `references/02-roteiro-storyboard.md`.

**3. Teste do personagem/produto.** Modele só o herói, luz principal/preenchimento/contorno, e mostre 1–3 stills:
```
python <skill>/scripts/estudio.py stills NOME/cena.py --seconds 0.5          # Cycles 64 amostras, 50 %
```
Ele precisa ser reconhecido só pela silhueta. Aprove antes de animar.

**4. Storyboard.** Bloqueie a cena inteira (posições e câmera por batida) e renderize um still por batida:
`stills cena.py --seconds 0.5,2.2,3.8,5.0,6.4` → `render/stills/folha_stills.jpg` (mostre a folha, com tempo,
texto, o que muda e o som de cada painel). No three.js: `--storyboard 6`.

**5. Prévia animada com som.** Barata e completa, para julgar ritmo e atuação:
```
python <skill>/scripts/estudio.py preview NOME/cena.py          # Cycles 16 amostras, 50 %, + som -> render/preview.mp4
python <skill>/scripts/estudio.py preview NOME/cena.py --engine eevee     # ainda mais rápida
python <skill>/scripts/estudio.py preview NOME/cena.py --range 451-900    # filme longo: só um trecho -> preview_451-900.mp4
```
Abra `render/folha_preview.jpg`, assista, corrija; mostre ao usuário e espere o OK.

**6. Render final.** Estime antes e diga quanto vai demorar:
```
python <skill>/scripts/estudio.py estimate NOME/cena.py
python <skill>/scripts/estudio.py render NOME/cena.py [--samples 128] [--range 1-240] [--transparent]
```
É retomável (pula quadros prontos) e refaz só o que mudou com `--range`. Pelo/vidro: 128–256 amostras +
redução de ruído. Muitos quadros pesados e máquina lenta → nuvem (`references/12-nuvem.md`, só com OK: custa).

**7. Som e mixagem.** Efeitos sintetizados a partir das deixas da cena (grátis, sem arquivos), trilha/voz do
usuário, ducking e -14 LUFS: `references/07-som.md`. O `render` já monta `render/final.mp4` com o som das deixas.

**8. QA e entrega.** `python <skill>/scripts/estudio.py qa NOME/render/final.mp4` → checagens + folha de contato.
Faça a revisão da seção 8 antes de entregar.

## 4. CLI (tudo passa por aqui)

| Comando | Faz |
|---|---|
| `doctor [--blender P --save]` | checa e lembra o caminho do Blender |
| `new NOME --from T` | projeto a partir de um modelo testado |
| `inspect arquivos_ou_pasta [--out D]` | olha os arquivos do USUÁRIO: relatório + 4 vistas de cada modelo 3D + folha dos vídeos + como usar cada um |
| `build cena.py` | roda o script → `cena.blend` + `cena_cues.json` (só montar, sem render) |
| `stills cena.py --seconds a,b,c \| --frames \| --count N` | stills Cycles + folha de contato |
| `preview cena.py [--engine eevee\|workbench] [--step 2] [--range a-b]` | filme (ou trecho) rápido com som |
| `estimate cena.py` | segundos por quadro final e tempo total |
| `render cena.py [--samples --range --percent --transparent --format EXR]` | quadros finais + `final.mp4` |
| `sound cena.py` | só a faixa de efeitos (WAV) a partir das deixas |
| `mix --cues ... --music m.mp3 --voice vo.wav` | mixagem com ducking e -14 LUFS |
| `assemble --frames DIR --audio mix.wav --out f.mp4 [--overlay titulo.mov@1.5]` | monta vídeo final |
| `qa video.mp4` | ffprobe, quadros pretos/congelados, loudness, folha |
| `sheet pasta_ou_video` | só a folha de contato |
| `three --style estilo.js --out v.mp4` | motor three.js (repassa para `render_threejs.mjs`) |
| `voz roteiro.txt --split --out audio/vg.wav` | voz GUIA pelo sintetizador do sistema (grátis, local): mede o tempo de cada frase |
| `animatic plano.json [--final --grade "..."]` | stills/clipes + voz + música → animatic rotulado; `--final` = montagem de entrega de vários trechos |

Caminhos são relativos a onde você roda. Saídas ficam em `render/` ao lado do `cena.py` (outro nome de script,
como `era_01.py`, usa `render/era_01/`: vários scripts na mesma pasta não se sobrescrevem).

## 5. Escrevendo `cena.py` (Blender)

Comece SEMPRE de um modelo (`assets/templates/cena_*.py`): todos foram renderizados e conferidos.

```python
import studio as st
S = st.sec                                     # S(1.5) = quadro de 1,5 s
st.new_scene(fps=30, seconds=8, resolution=(1920, 1080), look='AgX - Punchy')
st.cyclorama(color='#efe4d6')                                          # fundo infinito
ch = st.mascot('bob', color='#ff8a5b', style='vinyl')                  # ou st.robot(...), ou produto: st.lathe(...)
cam = st.camera(lens=50, location=(0, -7, 2.4), target=(0, 0, 0.6), fstop=4, focus=ch.body)
st.light_preset('pixar', target=ch.shell)                              # principal + preenchimento + contorno
st.idle(ch)                                                            # nunca parado
st.eyes_then_body(ch, (2, 0, 0.5), S(1.0))                             # olhos primeiro, corpo 4 quadros depois
st.hop(ch.root, S(2.5), S(3.6), to=(1.2, 0, 0))                        # antecipação, arco, squash no pouso
st.cue(S(3.6), 'thud'); st.bed('room')                                 # som no quadro exato
st.cycles(samples=128)
```

- A API completa (formas, materiais, luzes, câmera, movimento, personagem, som, render) está em
  `references/03-blender-pipeline.md`. Leia antes da primeira cena da sessão.
- Encadeie movimentos à vontade: cada função parte do valor ANIMADO no quadro inicial (`st.value_at`).
- Para pousar no chão use `drop`/`hop`; `spring_to` passa do ponto e atravessaria o piso.
- Arquivos do usuário (`references/09-assets-do-usuario.md`): modelo 3D → `st.import_model(arq, size=altura_real)`
  (e `shift_animation` se ele vier animado); embalagem → `st.package_box(faces={...})`; rótulo de garrafa/lata →
  `M.label(arte, z0, z1)`; foto/pôster/PNG recortado → `st.image_plane`; vídeo numa tela → `M.video`; logo →
  `st.svg_logo`; fonte → `st.text(font=arq)`; HDRI → `st.world_hdri`; texturas PBR → `M.scanned`.
- Personagens: `st.mascot` (feijão fofo: vinil, pelúcia, massinha, pelo) e `st.robot` (robozinho com rodas, tela
  no peito e mãos para ferramentas); as mesmas funções de atuação servem para os dois.
- Comerciais longos (60–75 s): uma tabela de partes alinhadas à batida no topo do `cena.py` e prévia por parte
  (`preview --range`). Receitas prontas em `references/11-formatos-comerciais.md`.

## 6. Direção e animação (o que faz parecer caro)

O material não é o segredo: o que convence é a soma de **atuação, composição, câmera, foco, motion blur, luz,
cor e ritmo**. O resumo; o detalhe está em `references/01-direcao.md` e `references/04-animacao.md`.

- **Pensamento antes do movimento**: olhos primeiro, corpo ~4 quadros depois; preparação (antecipação) contrária
  antes de todo movimento grande; amassa e estica no pulo e no susto; sobra (overshoot) e acomodação; pausas.
- **Uma ideia por quadro**: um único destaque, silhueta clara, contraste de cor (o herói é o único saturado),
  espaço vazio, três camadas de profundidade (frente, personagem, fundo).
- **Câmera com motivo**: colado→recuando = curiosidade; órbita lenta = profundidade; aproximação lenta = pressão;
  avanço rápido = impacto; chicote com borrão = troca de cena; abrir o quadro = revelação. Nunca totalmente parada.
  Uma lente (50 mm) do começo ao fim é um ótimo padrão; aproxime andando, não com zoom.
- **Foco diz para onde olhar**: DOF real no render; menos desfoque quando houver texto para ler.
- **Motion blur real**: 30 fps, obturador 0,55 (`st.cycles` já liga). Borrão não dá peso sozinho: o movimento
  precisa acelerar e frear.
- **Luz desenha a forma**: principal grande e macia de um lado, preenchimento fraco do outro, contorno por trás.
- **Cor e ritmo contam a história**: calma → acúmulo → caos → silêncio → impacto → respiro. O pico da música cai
  no quadro do impacto e o vídeo termina numa batida.
- Se um movimento não tem motivo, tire. Se tudo se move, nada chama atenção.

## 7. Som

Sem arquivos e sem custo: as deixas (`st.cue`, `st.bed`, `st.music`) viram um WAV sintetizado pelo kit SOUND
(pop, whoosh, thud, ding, sparkle, riser, impact, click, typing, neon, ... + ambiências e música simples).
Trilha ou voz de terceiros (ElevenLabs, bibliotecas pagas, Epidemic Sound): só com OK do usuário, ou arquivos que
ele fornecer em `audio/`. Volume final -14 LUFS (YouTube/redes), pico -2 dBTP. Guia: `references/07-som.md`.

## 8. Revisão antes de mostrar (obrigatória)

Abra a folha de contato (e quadros inteiros quando algo parecer estranho) e procure:
objeto atravessando outro · texto cortado ou letras encostando · quadro vazio ou preto · tremor/pulo entre quadros ·
branco estourado ou preto esmagado · cor diferente da marca · personagem de costas sem motivo · olhar perdido ·
algo parado demais · sombra cortando o chão em diagonal (borda de luz) · ruído/vaga-lume · logo distorcido ·
som fora do quadro do evento · trilha terminando depois do vídeo.
Corrija e só depois mostre. Checklist completo e comandos: `references/08-revisao-qa.md`.

**Correções do usuário** chegam melhor neste formato (ensine-o se ele disser só "não gostei"):
`Em [SEGUNDO], [O QUE VEJO]. Quero [RESULTADO]. Referência: [PRINT]. Não mude o resto.`
Mude só o que foi pedido, refaça só os quadros afetados (`--range`) e mostre antes/depois.

## 9. Tempo e custo (diga sempre antes de rodar)

- Stills de aprovação: ~1 s cada (GPU moderna, 50 %). Prévia de 8 s: ~30–60 s. Final Full HD 128 amostras:
  ~2–10 s/quadro na GPU local (pelo e vidro mais). `estimate` mede de verdade.
- three.js: um vídeo de 8–12 s com som renderiza em ~1 minuto (o primeiro build de um estilo pode compilar shaders
  por 1–2 min no Windows).
- Nuvem: só se o tempo local for inviável e o usuário aceitar o custo (`references/12-nuvem.md`).

## 10. Mapa das referências (leia quando precisar)

| Arquivo | Quando ler |
|---|---|
| `references/01-direcao.md` | Antes de escrever o roteiro: lições da Pixar, composição, câmera, foco, luz, cor e ritmo, prompt de direção |
| `references/02-roteiro-storyboard.md` | Briefing, roteiro com tempo, storyboard, portões de aprovação, prompts por etapa |
| `references/03-blender-pipeline.md` | Antes da primeira `cena.py`: API `studio` completa, CLI, projeto, Blender ao vivo |
| `references/04-animacao.md` | Ao animar: 12 princípios em código, receitas de atuação, tempos em quadros |
| `references/05-materiais-luz.md` | Materiais, presets de luz, AgX e cores de marca, vidro, pelo, render |
| `references/06-estilos.md` | Os 8 visuais (look, luz, materiais, câmera, acabamento, quando usar) no three.js e no Blender |
| `references/07-som.md` | Deixas, catálogo de sons, música, voz, mixagem, ducking, LUFS |
| `references/08-revisao-qa.md` | Revisão quadro a quadro, QA automático, correções, entrega |
| `references/09-assets-do-usuario.md` | Quando o usuário manda arquivos: modelo 3D, embalagem, rótulo, imagem, vídeo, fonte, áudio, referências; escala, materiais, rig |
| `references/10-threejs.md` | Motor three.js: fluxo storyboard→vídeo, kits STAGE/SOUND/TEXT3D/STROKEFONT, render, HTML |
| `references/11-formatos-comerciais.md` | Comerciais prontos: The Claw (60 s), The Launch Crew (75 s), The Next Leap (60 s); filme longo por partes, cortes na batida, animatic, robôs, cara de filmagem real |
| `references/12-nuvem.md` | Render na nuvem (Modal), dividir quadros entre GPUs, custos |

Modelos testados: `assets/templates/` (`cena_mascote.py`, `cena_produto.py`, `cena_explicativo.py`,
`cena_vazio.py`, `projeto/briefing.md`, `projeto/roteiro.md`, `modal_render.py`).
Estilos three.js de referência: `assets/threejs/styles/*.js`.
