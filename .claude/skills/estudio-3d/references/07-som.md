# 07 · Som: deixas, catálogo, música, voz e mixagem

Princípio: **o som nasce do mesmo relógio da imagem.** Um som começa no quadro exato em que o evento aparece; imagem
e som leem a mesma tabela de tempos (no Blender, as deixas ficam no `cena.py` ao lado da animação; no three.js, no
mesmo objeto `T`/`CUE` que move a cena).

## 1. Deixas no `cena.py`

```python
st.bed('room', gain=0.8)                                   # ambiência sob o filme todo (silêncio absoluto soa quebrado)
st.music('pulse', bpm=100, gain=0.6, chords=[['A2','E3','A3','C4'], ['F2','C3','F3','A3']])   # um acorde por compasso
st.cue(S(1.6), 'whoosh', dur=0.5, gain=0.7, pan=-0.3)      # efeito no quadro do movimento
st.cue(pouso, 'thud')                                      # contato = som no quadro do contato
st.audio('audio/trilha.mp3', frame=1, gain_db=-8, role='music', fade_out=1.5)   # arquivo do usuário
st.audio('audio/narracao.wav', frame=S(0.5), role='voice')                      # a música abaixa sozinha sob a voz
```

`render` e `preview` sintetizam os efeitos, juntam os arquivos, abaixam a música sob a voz (sidechain ~6 dB) e
normalizam para -14 LUFS / -2 dBTP. Também à parte:

```
python <skill>/scripts/estudio.py sound cena.py                         # só a faixa de efeitos -> render/sfx.wav
python <skill>/scripts/estudio.py mix --cues cena_cues.json --music m.mp3 --music-db -10 --voice vo.wav --out mix.wav
python <skill>/scripts/estudio.py assemble --frames render/frames --audio mix.wav --out render/final.mp4
```

## 2. Catálogo do kit SOUND (sintetizado, grátis, sem arquivos)

Opções comuns: `gain` (1 = normal), `pan` (-1 esquerda … 1 direita), `minor=True` (mais baixo quando há narração).

| Grupo | Sons (opções) |
|---|---|
| Interface e movimento | `pop` (f), `tick` (f), `click` (f), `tock` (f), `blip` (f nota/Hz, type, dur), `whoosh` (dur, top), `swish` (dur), `riser` (dur), `count` (f) |
| Impacto e resultado | `thud` (f), `impact`, `stamp`, `slap`, `press`, `ding` (f), `bell` (f), `success`, `error`, `buzz` (dur, f) |
| Brilho e falha | `sparkle` (n), `glitch`, `shutter` |
| Feito à mão | `stroke` (dur, material: marker, chalk, pencil, pen, brush, sharpie), `paper` (dur), `tape` (dur), `roller` (dur), `erase` (dur) |
| Máquinas e telas | `key`, `typing` (n, rate), `typebar`, `boot`, `crtOn`, `neon` (dur) |
| 8-bit (chip) | `coin`, `jump`, `hurt`, `powerup`, `select`, `text` (n, rate) |
| Ambiências (`bed`) | `room`, `hiss`, `hum`, `rain`, `projector`, `vinyl` |
| Música (`music`) | `pad` (acordes suaves), `pulse` (pad + bumbo/baixo no tempo), `chip` (arpejo 8-bit) |

Notas aceitam nome (`'C#5'`, `'Eb3'`) ou Hz. Sons sob medida: `st.cues.tone(quadro, f=[[0, 300], [0.2, 900]],
type='triangle', dur=0.3, gain=0.1, a=0.005, verb=0.3)` e `st.cues.noise(quadro, dur=0.2, color='pink',
filter='bandpass', f=1200, q=1.5, gain=0.2)`.

Escolha pelo MATERIAL da cena: vidro → `ding`/`bell`; plástico → `pop`/`tock`/`click`; papel → `paper`/`slap`/
`stroke`; metal → `impact`/`stamp`; motores/telas → `boot`/`key`/`neon`; massinha → `thud`/`press`.

## 3. Regras de mixagem

- Um som curto para cada cartão, pulo, contato e texto que entra. Nada de som para o que não aconteceu na tela.
- Efeitos na frente; ambiência e música claramente por baixo; pequenos silêncios para os impactos grandes lerem.
- Antes do impacto principal, 6–15 quadros de quase silêncio (corte a música/ambiência com `bed(..., f0, f1)`).
- O pico da música cai no quadro da explosão; a trilha termina numa batida, junto com o último elemento da tela.
  **Não funciona**: trilha que some aos poucos depois que o vídeo já acabou.
- Volume final: -14 LUFS integrado (YouTube, Instagram, TikTok), pico verdadeiro ≤ -1 dBTP (a CLI usa -2).
  O three.js usa o mesmo alvo (-14 LUFS, mude com `--lufs`). Os dois motores conferem o pico DEPOIS de codificar em
  AAC (cliques e papel estouram ~2 dB no AAC) e baixam o teto do limitador até ficar ≤ -1 dBTP.
- Ela mede o volume, mas quem escuta é você: ouça a prévia (ou descreva ao usuário o que está onde) antes de entregar.

## 4. Música do usuário: alinhar o pico com o impacto

1. Ache o momento mais forte da música (loudness momentânea a cada 0,1 s):
   `ffmpeg -i audio/trilha.mp3 -af ebur128=framelog=verbose -f null - 2>&1 | findstr "M:"` (Linux/mac: `grep "M:"`)
   e pegue o tempo `P` (s) em que M sobe de repente (o drop), não só o máximo.
2. O impacto da cena está no quadro `Fi` (tempo `Ti = (Fi - 1) / fps`). A música deve começar em `Ti - P`:
   - se `Ti - P ≥ 0`: `st.audio('audio/trilha.mp3', frame=st.sec(Ti - P), role='music')`
   - se negativo: `st.audio(..., frame=1, trim=P - Ti, role='music')` (corta o começo da música).
3. Termine numa batida: com `bpm`, um compasso dura `240 / bpm` s; ajuste a duração da cena para acabar numa barra.
4. Música de biblioteca paga (Epidemic Sound etc.) ou gerada por serviço pago: só com OK do usuário (regra 1).

## 5. Voz (narração)

- Gravação do usuário em `audio/` ou voz sintetizada por um serviço (ElevenLabs etc.: custa e exige conta → pergunte).
- **Voz guia** (grátis, local, para medir tempo e montar animatic; não é a voz final):
  `python <skill>/scripts/estudio.py voz narracao.txt --split --out audio/vg.wav` → `vg_01.wav`, `vg_02.wav`... e
  `vg_tempos.json` (segundos e quadros de cada frase). Usa o sintetizador do sistema (Windows: vozes SAPI como
  "Maria" pt-BR; macOS: `say`; Linux: `espeak-ng` se existir). `--list` mostra as vozes, `--voice Maria`,
  `--rate -2..2`. Só vira voz final se o usuário pedir.
- Escreva a narração primeiro, em palavras simples, e mostre; uma frase por plano com o mesmo formato ajuda o ritmo.
- Cada frase vira `st.audio('audio/vo_01.wav', frame=S(t), role='voice')`; boca: `st.talk(ch, f0, f1)` nas falas.
- No three.js, `SOUND.kit(ctx, { voiceover: true })` tira ambiências e música e abaixa os sons marcados `minor`.

## 6. Efeitos de fora (opcional, com OK)

Geradores de efeito por texto (ex.: ElevenLabs Sound Effects) dão sons específicos (uma porta, um motor). Pedido em
inglês, curto e concreto, por exemplo: `single soft cute bubble pop UI notification, short, clean, dry`. Use
`st.audio(arquivo, frame=q, role='sfx')`. Custa e exige conta: pergunte antes; o kit SOUND cobre a maioria dos casos.

## 7. three.js

O estilo define `sound(k)` (ou `explainerSound(k)`) e agenda tudo com `k.play(nome, t, opções)`, `k.bed(nome, t0, t1)`,
`k.music(nome, t0, t1, {bpm, chords})`, `k.tone`, `k.noise`, `k.withMinor(fn)`. O `render_threejs.mjs` renderiza o
áudio offline com o mesmo código (determinístico) e normaliza. Planilha de deixas avulsa (sem cena):
`node <skill>/scripts/threejs/render_sound.mjs deixas.json --out efeitos.wav` (formato igual ao `cena_cues.json`:
`{duration, fps, cues: [{t, play, gain}, {bed, from, to}, {music, from, to, bpm, chords}]}`; `--list` lista os sons).
