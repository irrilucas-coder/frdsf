# 11 · Formatos de comercial: The Claw, The Launch Crew, The Next Leap

Três fórmulas prontas de comercial 3D (60–75 s) feitas no Blender. O usuário pode colar um dos pedidos abaixo
já preenchido, ou pedir "um comercial para a minha marca": aí ofereça os três em uma linha cada e deixe que ele
escolha. Os pedidos originais estão em inglês e no fim de cada seção, sem alterações: siga-os à risca.

Conteúdo: 0. Mecânica comum · 1. The Claw · 2. The Launch Crew · 3. The Next Leap · 4. Tempo de render

## 0. Mecânica comum (vale para os três)

**Regras que os três pedidos repetem** (e que esta skill já segue):
- Tudo construído por você no Blender, **sem modelos baixados**. (The Next Leap pede materiais escaneados e céus
  fotografados gratuitos: são downloads, então peça o OK antes.)
- **Peça o arquivo do logo** (SVG de preferência) em vez de desenhá-lo. Sem SVG? Peça; em último caso, um PNG com
  fundo transparente vai num plano (`st.M.image(png)`). Nunca redesenhe nem "aproxime" um logo.
- **Pergunte antes de instalar, baixar ou gastar** qualquer coisa (render na nuvem, música paga, voz paga, clipes
  de banco).
- Cada etapa termina com algo para o usuário ver, e você **espera o OK** antes da próxima.
- Fecho: logo + uma frase + o site. Use o texto exato que ele escreveu.

**Um `cena.py`, várias partes.** Filmes longos ficam num só script, com uma tabela de partes no topo: imagem e
som leem o mesmo relógio, e cada parte pode ser revista sozinha.

```python
import studio as st
FPS, BPM = 30, 100
BEAT = 60 * FPS / BPM            # quadros por batida (100 bpm a 30 fps = 18: inteiro, os cortes caem certinho)
def B(n): return 1 + round(n * BEAT)       # quadro da batida n (n = 0 é o primeiro quadro)
PARTES = {                                  # cada parte começa numa batida (um compasso = 4 batidas)
    'problema': (B(0), B(40)),              # 0–24 s
    'virada':   (B(40), B(56)),             # 24–33,6 s
    'solucao':  (B(56), B(84)),             # 33,6–50,4 s
    'fecho':    (B(84), B(100)),            # 50,4–60 s
}
st.new_scene(fps=FPS, frames=PARTES['fecho'][1] - 1, resolution=(1920, 1080), look='AgX - Base Contrast')
# ... cenário e personagens ...
def parte_problema(f0, f1): ...             # uma função por parte: câmeras (st.cut), ações e deixas de som
for nome, (f0, f1) in PARTES.items():
    globals()['parte_' + nome](f0, f1)
st.finish()
```

BPM com batida inteira de quadros: a 30 fps, 75 (24 q), 90 (20 q), 100 (18 q), 112,5 (16 q), 120 (15 q);
a 24 fps, 80 (18 q), 96 (15 q), 120 (12 q). Corte na batida = `st.cut(B(n), cam)`; impacto forte = no primeiro
tempo do compasso (`B(4k)`).

**Prévia pequena e muda de cada parte** (é o "small silent preview" dos pedidos):
```
python <skill>/scripts/estudio.py preview marca/cena.py --range 1-721 --no-sound --percent 35 --samples 8
```
Sai `render/preview_1-721.mp4` + `render/folha_preview_1-721.jpg`. Olhe a folha antes de mandar. Parte aprovada
não muda mais sem pedido; a próxima parte começa onde ela termina.

**Som depois da imagem aprovada**: `st.music('pulse', bpm=BPM, ...)` com o MESMO `BPM`, ou a faixa do usuário
alinhada pelo primeiro tempo (`07-som.md` §4). Efeitos em `st.cue(quadro, ...)` no quadro do evento.

**Textos que vivem nas coisas** (telas, placas, letreiros): texto 3D emissivo colado na superfície e com o objeto
como pai, ou uma interface HTML virando imagem (`scripts/threejs/html_to_png.mjs`) aplicada com
`st.M.image(png, emissive=True)`:
```python
tela = st.box((0.7, 0.02, 0.22), 0.01, material=st.M.emission('#0d2a1c', 1.0), location=(0, -0.46, 1.86))
txt = st.text('2.000 FERRAMENTAS', size=0.07, depth=0.004, bevel_depth=0, location=(0, -0.475, 1.97),
              material=st.M.emission('#ffffff', 6))
```

**Mudar a luz quando o produto chega** (testado): as luzes "da vida real" baixam e esfriam, a luz de acento da
marca nasce, e as telas trocam de cor, tudo no mesmo quadro `CHEGA`:
```python
tubo = st.area('tubo', (0, -0.6, 3.15), (0, -0.6, 0), 300, 1.6, size_y=0.1, temperature=6500)
st.noise(tubo.data, 'energy', strength=60, scale=2, seed=4, f0=1, f1=CHEGA - 1)   # fluorescente zumbindo/piscando
acento = st.spot('acento', (0.8, -1.6, 2.4), (0, 0, 1.2), 0, angle=28, color=ACENTO)  # só na máquina, não na sala
st.tween(tubo.data, 'energy', 300, 90, CHEGA, CHEGA + 10)
st.tween(tubo.data, 'color', st.kelvin(6500), st.rgb('#ffe2b8'), CHEGA, CHEGA + 14)
st.tween(acento.data, 'energy', 0, 400, CHEGA, CHEGA + 14, 'expo_out')
cor = tela.active_material.node_tree.nodes['Emission'].inputs['Color']
st.tween(cor, 'default_value', st.rgb('#0d2a1c'), st.rgb(ACENTO), CHEGA, CHEGA + 8)
st.cue(CHEGA, 'success')
```
Cuidado: uma luz de área grande na cor da marca pinta a sala inteira; prefira spot estreito ou área pequena e
perto do objeto. Antes e depois têm que ser claramente diferentes, mas o lugar continua real.

**Logo no fecho**: `st.svg_logo('referencias/logo.svg', width=..., material=...)` (cores do SVG preservadas por
padrão; receita de logo de vidro em `05-materiais-luz.md`). Linha e site: `st.text(...)` com a fonte mais próxima
da marca que existir no sistema (pergunte a fonte se importar).

## 1. The Claw (60 s, sem pessoas, sem narração)

**A ideia**: uma máquina conhecida, num lugar real e vazio, encena o problema do cliente; o produto conserta.
Funciona porque é uma metáfora física que todo mundo entende sem palavras, e porque a virada é visível (a luz muda).

**Como executar**
1. *Seis linhas + um still de teste.* As seis linhas: (1) o lugar e a hora; (2) a máquina e o que há nela;
   (3) o problema encenado; (4) o fundo do poço (a tentativa que falha feio); (5) o produto chega e a luz muda;
   (6) o fim na placa da máquina com logo, frase e site. O still: só a máquina no lugar, com a luz final, em
   qualidade de verdade (`stills --frames 1 --samples 128 --percent 50`), para julgar se "parece foto".
2. *Lista de planos com segundos* (`assets/templates/projeto/roteiro.md`), alinhada às batidas. Exemplo a 100 bpm:

   | # | Tempo | Plano | Ação | Na tela/placa | Som |
   |---|---|---|---|---|---|
   | 1 | 0–4,8 | geral pela vitrine, chuva lá fora | lavanderia vazia, só a máquina acesa | letreiro "ABERTO 24H" | chuva, zumbido |
   | 2 | 4,8–9,6 | push-in lento | chega até a máquina | tela: "2.000 FERRAMENTAS. ESCOLHA UMA." | motor ligando |
   | 3 | 9,6–14,4 | de cima, pela garra | prêmios com rótulos de ferramentas | — | servo |
   | 4 | 14,4–19,2 | lateral, baixo | garra desce, pega, escorrega | "TENTE DE NOVO" | clique, queda |
   | 5 | 19,2–24 | detalhe na tela | contador de tentativas sobe | "TENTATIVA 47" | erro |
   | 6 | 24–28,8 | geral | o produto chega: luz muda | tela na cor da marca | sucesso, pad entra |
   | 7 | 28,8–33,6 | detalhe | três perguntas na tela, respondidas | "1/3 · 2/3 · 3/3" | bipes |
   | 8 | 33,6–50,4 | 3 planos curtos | garra pega 4 prêmios certos, um por um | nome de cada ferramenta | 4 acertos no tempo |
   | 9 | 50,4–60 | push-in na placa | placa acende | logo + frase + site | acorde final na batida |
3. *Construa parte por parte* (problema → virada → solução → fecho), com prévia pequena e muda de cada uma.
4. *Música e efeitos com os cortes na batida.* Antes da virada: `bed('hum')` + `bed('rain')` + pad menor e
   esparso; na virada: `music('pulse', ...)` entra no quadro `CHEGA`. Efeitos: servo da garra `buzz`
   (dur curta, f grave), pegar `click`, cair `thud`, falhar `error`, ficha `coin`, acertar `ding` com notas
   subindo, letreiro `neon`.
5. *Final 1920×1080*, terminando na placa da máquina com logo, frase e site.

**"Luz de foto de lugar real"** (regra do pedido):
- Fontes práticas visíveis: tubos fluorescentes (caixa emissiva + `st.area` retangular no mesmo lugar), letreiro
  neon (`st.M.neon`), a tela da máquina. A luz da cena vem delas, não de um estúdio invisível.
- Noite lá fora: `st.world_color('#0b0f1a', 0.15)` e uma janela; dentro, branco frio 6500 K com uma ou outra
  luz quente.
- Materiais gastos: `rough_var` e `bump` em tudo que é grande, metal escovado, plástico com coat, chão com reflexo
  borrado (`st.M.principled(..., rough=0.35, rough_var=0.2)`).
- Vitrine = placas finas de vidro (caixas de 6 mm), nunca um bloco de vidro maciço (escurece e distorce o que
  está dentro).
- Câmera de fotógrafo: 35–50 mm, f/2,8–4, `st.shot.handheld(cam, 0.4)` bem leve, motion blur ligado,
  `look='AgX - Base Contrast'`.

**Palavras só nas telas e placas da máquina**: nada de letreiro flutuando. Uma cor de acento para a marca.

**Pedido original**
```text
Make me a 60-second 3D commercial for [BRAND AND WEBSITE, e.g. Futurepedia, futurepedia.io] in Blender. No people and no voiceover.

The idea: one familiar machine in an empty real place acts out my customer's problem, then my product fixes it.
- The machine and the place: [MACHINE AND PLACE, e.g. a claw machine in a laundromat at night]
- The problem it acts out: [THE PROBLEM, e.g. guessing which of 2,000 AI tools to use and losing every time]
- What my product does about it: [WHAT MY PRODUCT DOES, e.g. asks three questions and picks the four tools you need]

Work in this order and wait for my OK at each step:
1. Pitch the story in six lines and show me one test still of the machine.
2. Write a shot list with the seconds for each shot.
3. Build the film part by part and send me a small silent preview of each part.
4. Add music and sound effects, with the cuts on the beat.
5. Render the final film at 1920 x 1080, ending on the machine's sign with my logo, one line and my website.

Rules: build everything yourself in Blender, with no downloaded models. Light it like a photograph of a real place. Put every word on the machine's own screens and signs. Keep one accent colour for my brand and change the light when my product arrives. Ask me for my logo file instead of drawing it. Ask before you install anything, download anything or spend money.
```

## 2. The Launch Crew (75 s, música e efeitos, sem narração)

**A ideia**: uma equipe de robozinhos fofos sai da tela do computador e termina um trabalho inteiro antes do
amanhecer. Cada robô tem uma tarefa e é construído em volta da ferramenta que usa.

**Os robôs** (`st.robot`, testado): 15 cm de altura, rodas, olhos que seguem um alvo, pálpebras, braços, tela no
peito, antena luminosa. Todas as funções de atuação valem para eles (`idle`, `look_at`, `eyes_then_body`, `blink`,
`wave`, `talk`, `turn`), mais `st.roll` (anda girando as rodas, inclina na saída e na parada).
```python
pena = st.robot('Pena', '#ff8a5b', 0.15, eye_color='#2b6cb0', location=(-0.24, 0, 0))
st.idle(pena)
lapis = st.capsule(0.012, 0.16, st.M.plastic('#f2c14e', 0.35), on_floor=False, name='lapis')
lapis.parent = pena.hands[1]                     # a ferramenta na mão (ou em pena.top, no lugar da antena)
st.roll(pena, (-0.24, 0, 0), (0.1, -0.2, 0), S(2), S(3.5))
st.M.assign(pena.screen, st.M.emission('#2fd27a', 2.5))     # o "feito" no peito
```
Construa cada robô EM VOLTA da ferramenta: a ferramenta é a silhueta (braço-caneta para texto, cabeça-câmera
para vídeo, corpo-envelope para e-mail, megafone para social, lupa para SEO, alvo para anúncios, gráfico para
análise, paleta/pincel para design). Cores diferentes, alturas levemente diferentes, um detalhe próprio cada.

**Como executar**
1. *Still de teste de três robôs, depois o elenco inteiro com nomes.* Um still de três (luz final, câmera na
   altura deles) e depois uma "foto de elenco": todos lado a lado numa prateleira, com uma plaquinha de nome
   (`st.text`) na frente de cada um. Mostre também uma tabela: nome · tarefa · ferramenta · cor · som.
2. *Lista de planos em quatro partes*: o problema · a equipe chega · cada robô faz seu trabalho · trabalho feito.
   Exemplo a 120 bpm (15 quadros por batida, compasso de 2 s):

   | Parte | Tempo | O que acontece |
   |---|---|---|
   | O problema | 0–12 s | escritório escuro, tela com a lista de tarefas enorme, relógio 23:58, xícara fria |
   | A equipe chega | 12–24 s | a tela brilha, os robôs pulam para fora um a um (`hop`), se alinham, olham o relógio |
   | Cada robô | 24–64 s | oito trechos de 4 ou 6 s alternados (2 ou 3 compassos), cada um com encenação diferente |
   | Feito | 64–75 s | amanhecer na janela, tudo pronto, robôs voltam para a tela, logo + frase + site |
3. *Uma parte por vez*, prévia pequena e muda de cada uma.
4. *Música e efeitos; cada robô com o próprio som*: uma assinatura por robô na mesma escala da música (ex.: notas
   da pentatônica de Lá: A4, C5, D5, E5, G5, A5...), mais o som do ofício: texto `typing`, design `stroke`
   (material `marker`), vídeo `shutter`, e-mail `paper` + `whoosh`, social `pop`, SEO `sparkle`, anúncios `stamp`,
   análise `count`/`tick`. Música `pulse` a 120 bpm crescendo do "problema" ao "feito".
5. *Final 1920×1080* terminando no logo, frase e site.

**Regras do pedido, na prática**
- *Muitos lugares na sala, câmera na altura deles*: robôs de 15 cm → câmera a 8–15 cm do tampo, 35–50 mm,
  f/2,8 (o desfoque raso vende o tamanho pequeno). Espalhe os trabalhos: teclado, gaveta, estante, impressora,
  janela, caneca, cabos, monitor.
- *Mostre cada trabalho literalmente, com um "feito" visível*: o e-mail sai voando da caixa e a tela diz
  "ENVIADO ✓"; o anúncio carimbado; o gráfico subindo. Use a tela do peito (`ch.screen`) ou uma tela do cenário.
- *Não repita a encenação*: um tipo de plano diferente para cada robô, por exemplo:

  | Robô | Plano | Movimento |
  |---|---|---|
  | 1 | geral baixo | travelling lateral acompanhando (`st.roll` + `shot.dolly`) |
  | 2 | de cima | câmera zenital, robô desenhando no chão de papel |
  | 3 | sobre o ombro | vemos a tela pelo ponto de vista do robô |
  | 4 | detalhe → geral | `shot.push_in` invertido (afasta e revela) |
  | 5 | órbita | `shot.orbit` 60° ao redor do robô trabalhando |
  | 6 | foco | `shot.rack_focus` do robô para o resultado |
  | 7 | seguindo | câmera atrás do robô que corre (`follow_path`) |
  | 8 | grupo | dois robôs juntos, um ajuda o outro |
- *Amanhecer*: `st.world_sky(elevation=2)` → 8–10° ao longo do filme é o mais simples (o sol nasce no fecho):
  anime a força e a cor da lâmpada `sol` e a força do mundo com `st.tween`.

**Pedido original**
```text
Make me a 75-second 3D animated commercial for [BRAND AND WEBSITE, e.g. Futurepedia, futurepedia.io] in Blender, with music and sound effects and no voiceover.

The idea: a crew of small, cute robots climbs out of a computer screen and finishes a whole job before morning. Each robot has one task and is built around the tool it uses.
- The job they finish: [THE JOB, e.g. launching a new coffee brand by Friday]
- The crew and their tasks: [THE CREW, e.g. eight robots: copy, design, video, email, social, SEO, ads, analytics]
- Where it happens: [THE PLACE, e.g. a home office at dawn]

Work in this order and wait for my OK at each step:
1. Show me a test still of three of the robots, then the full cast with a name for each.
2. Write a shot list in four parts: the problem, the crew arrives, each robot does its job, the job is done.
3. Build one part at a time and send me a small silent preview of each.
4. Add music and sound effects. Give every robot its own sound.
5. Render the final film at 1920 x 1080 and end on my logo, one line and my website.

Rules: build everything yourself in Blender, with no downloaded models. Many places in the room, with the camera at the robots' height. Show each job literally, with a visible "done" at the end. Do not repeat the same staging for every robot. Ask me for my logo file instead of drawing it. Ask before you install anything, download anything or spend money.
```

## 3. The Next Leap (60 s, narrado, com cara de filmagem real)

**A ideia**: uma história curta contada em eras. Cada era tem uma frase com o mesmo formato ("a coisa, e o que
ela mudou") e dois planos: a coisa, depois o que ela mudou. Sem pessoas e sem mãos.

**Como executar**
1. *Narração primeiro*, em palavras simples. Uma frase por era, curtas (5–9 palavras), mesmo formato:
   "A ferrovia encurtou o país." · "A lâmpada esticou o dia." ... e a frase final do usuário. Meça o tempo com a
   voz guia do sistema (grátis, local, não é a voz final):
   ```
   python <skill>/scripts/estudio.py voz narracao.txt --split --out audio/vg.wav
   ```
   Uma linha = um arquivo (`vg_01.wav`...) + `vg_tempos.json` com segundos e quadros de cada frase. Em 60 s cabem
   ~7 eras de ~7 s (frase + respiro + 2 planos) e um fecho de ~9 s.
2. *Storyboard em vídeo antes de construir.* O pedido diz "cortado de clipes gratuitos de banco": isso é download.
   Pergunte primeiro, dizendo a fonte (ex.: Pexels ou Pixabay, licenças gratuitas), quantos clipes e o tamanho
   aproximado. Alternativa sem baixar nada: storyboard feito de stills do bloqueio no Blender (Workbench/EEVEE).
   Os dois viram um animatic com a voz guia e música, com o rótulo de cada plano na tela:
   ```
   python <skill>/scripts/estudio.py animatic storyboard.json --out storyboard.mp4
   ```
   ```json
   {"fps": 30, "size": [1280, 720],
    "music": {"name": "pad", "bpm": 72, "chords": [["A2","E3","A3","C#4"], ["F2","C3","F3","A3"]], "gain": 0.5},
    "shots": [
      {"src": "clipes/trem.mp4", "start": 1.5, "voice": "audio/vg_01.wav", "text": "1a · ferrovia: a coisa"},
      {"src": "clipes/mapa.mp4", "seconds": 3.0, "text": "1b · o que mudou: o país encurta"},
      {"src": "stills/lampada.png", "voice": "audio/vg_02.wav", "text": "2a · lâmpada", "push": 0.08}]}
   ```
   Sem `seconds`, o plano dura a voz + 0,35 s. Imagem parada ganha um push-in lento; clipe curto segura o último
   quadro; plano sem `src` vira cartela escura com o rótulo. O storyboard é só para os olhos do usuário: nunca
   entregue nem publique, e não use os clipes no filme.
3. *Construa os planos aprovados no Blender, um por vez, na ordem do filme*, com prévia pequena de cada um. Aqui
   faz sentido um script por era (`era_01_ferrovia.py`...), cada um com seus dois planos, porque cada era é um
   cenário diferente. Renderize cada era (`render era_01_ferrovia.py --no-sound`) e monte o filme com o mesmo
   `animatic` no modo final (sem rótulos, qualidade de entrega):
   ```
   python <skill>/scripts/estudio.py animatic montagem.json --final --out render/final.mp4
   ```
4. *Grave a voz, depois música e efeitos.* A voz final é do usuário (sala silenciosa, celular a ~20 cm, um arquivo
   por frase em `audio/vo_01.wav`...) ou de um serviço pago com OK dele. A voz guia do sistema só vira final se ele
   pedir explicitamente. Música crescendo até a frase final; efeitos por era (trem `noise` grave filtrado e
   `impact` ritmado, lâmpada `buzz` + `ding`, fábrica `stamp`, computador `boot` + `key`, internet `blip`
   subindo, celular `click` + `ding`, IA `sparkle` + `riser`).
5. *Final 1920×1080*, terminando em logo, frase e site.

**"Parecer filmagem real, não render"**
- Câmera baixa e perto: 0,3–1,2 m do chão, 24–35 mm, bem perto do assunto, f/2,8–4.
- Operador: `st.shot.handheld(cam, 0.8–1.2)` + pequenas correções de enquadramento (`shot.look` curto).
  Drone: movimento longo, suave e constante (`st.follow_path(cam, pontos, f0, f1, 'sine')` com alvo), leve deriva,
  nunca parado.
- Mude o tipo de plano e de movimento de era para era (travelling rente aos trilhos; macro do filamento; drone
  sobre telhados; dolly lento num monitor CRT; órbita num roteador; detalhe de uma tela de celular; drone subindo
  sobre uma cidade à noite).
- Materiais escaneados e céus fotografados (gratuitos, CC0, ex.: Poly Haven, ambientCG): download, então peça.
  Com os arquivos na pasta do projeto:
  ```python
  st.world_hdri('referencias/ceu_entardecer.hdr', strength=1.0, rotation=40)   # luz e reflexos do céu real
  st.M.assign(chao, st.M.scanned('referencias/cascalho', size=1.5))           # pasta com _diff/_rough/_nor_gl
  ```
  Sem o OK: `st.world_sky(...)` (céu físico procedural) e os materiais procedurais com `rough_var` e `bump`.
- Imperfeições de câmera: motion blur, profundidade de campo, pequena respiração de foco, e no fim um tratamento
  de filme (testado):
  `--grade "eq=contrast=1.04:saturation=0.94,rgbashift=rh=1:bh=-1,noise=alls=5:allf=t,vignette=angle=PI/5"`
  (vale para `assemble` e `animatic --final`).
- Sem pessoas e sem mãos: o "que mudou" aparece no mundo (janelas acesas numa cidade, esteira andando sozinha,
  mapa com rotas acendendo).
- Cada imagem mostra LITERALMENTE o que a frase diz.

**Pedido original**
```text
Make me a 60-second narrated film for [BRAND AND WEBSITE, e.g. Futurepedia, futurepedia.io] in Blender. It should look like real footage, not like a 3D render.

The idea: a short history told in eras. Each era gets one line of narration with the same shape, "the thing, and what it changed", and two shots: the thing, then what it changed.
- The eras, in order: [THE ERAS, e.g. railroad, light bulb, factory, computer, internet, mobile phone, AI]
- What is happening now: [THE LAST ERA, e.g. AI working at your side]
- The closing line: [CLOSING LINE, e.g. The leap of our lifetime. Don't watch it go by.]

Work in this order and wait for my OK at each step:
1. Write the narration first, in plain words, and show it to me.
2. Make a video storyboard before you build anything: the whole film cut from free stock clips, with a guide voice and music, so I can approve every shot. The storyboard is for my eyes only.
3. Build the approved shots in Blender one at a time, in film order, and send me a small preview of each.
4. Record the voice, then add music and sound effects.
5. Render the final film at 1920 x 1080 and end on my logo, one line and my website.

Rules: every picture must show literally what its line says. Use free scanned materials and photographed skies, keep the camera low and close, and make every camera move feel like a real operator or a drone. No people and no hands. Change the kind of shot and camera move from era to era. Ask me for my logo file instead of drawing it. Ask before you install anything, download anything or spend money.
```

## 4. Tempo de render (diga antes de começar)

60 s a 30 fps = 1.800 quadros; 75 s = 2.250. Rode `estimate` numa cena de cada parte e multiplique:

| s/quadro (1080p, Cycles) | 1.800 quadros | 2.250 quadros |
|---|---|---|
| 10 s | 5 h | 6,3 h |
| 30 s | 15 h | 19 h |
| 60 s | 30 h | 38 h |

Para encurtar: menos amostras com redução de ruído (64–128), `--percent` não (entregue 1080p), simplificar vidro
e pelo onde não aparece, render por partes em paralelo em mais de uma máquina na mesma pasta (o `render` pula e
trava quadros prontos), ou nuvem (`12-nuvem.md`, custa dinheiro: só com OK). O usuário decide; você informa o
tempo estimado e a opção mais barata.
