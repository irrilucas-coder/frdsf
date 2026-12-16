# 08 · Revisão, QA e correções

Você nunca mostra nada sem antes olhar. A IA mede o volume e os pixels; o julgamento final é do usuário, então
entregue a ele coisas já limpas e diga o que conferiu.

## 1. Quando revisar

| Momento | O que abrir |
|---|---|
| Depois de `stills` | `render/stills/folha_stills.jpg` + os stills inteiros dos momentos críticos |
| Depois de `preview` | `render/folha_preview.jpg`; quadros soltos ao redor de cada evento (`stills --frames`) |
| Depois de `render` | `qa render/final.mp4` + a folha do QA + quadros de impacto em resolução cheia |
| three.js | `--storyboard N` / `--stills`; depois `estudio.py sheet video.mp4 --count 16` |

Olhar quadros soltos: `estudio.py stills cena.py --frames 118,119,120,121` (o quadro antes, o do contato e os depois).
Folha de um vídeo em tempos exatos: `python <skill>/scripts/contact_sheet.py video.mp4 --times 1.0,1.1,1.2,1.3`.

## 2. Lista de revisão (procure TUDO, em cada folha)

**Geometria e física**
- Objeto atravessando outro (braço na cabeça, cartão no corpo, mola no chão, texto entrando na parede).
- Objeto flutuando sem querer (sem sombra de contato) ou afundado no chão.
- Pés deslizando quando o personagem deveria estar parado.
- Bordas retas demais (falta `bevel`), faces escuras/estranhas (normais invertidas), costuras.

**Texto**
- Cortado pela borda do quadro, letras encostando ou sobrepostas, acento faltando, erro de grafia.
- Ilegível no celular (pequeno demais, pouco tempo na tela, desfocado pelo DOF, baixo contraste).
- Texto diferente do que o usuário escreveu (nunca "melhore" o texto dele sem pedir).

**Composição e câmera**
- Assunto cortado, olhando para fora do quadro sem ar, pequeno demais, centro de interesse duplo.
- Horizonte torto sem motivo; câmera atravessando objetos; corte no meio de um movimento sem motivo.
- Quadro vazio ou preto (câmera errada, objeto escondido, luz apagada, quadro faltando).

**Luz e cor**
- Branco estourado (sem relevo) ou preto esmagado; faixa escura em diagonal no chão (borda de luz de área).
- Cor da marca diferente do hex do briefing (confira com conta-gotas numa área plana bem iluminada).
- Ruído, vaga-lumes (pontos brancos), manchas do denoise em áreas escuras, cintilação entre quadros.

**Movimento**
- Pulo/estalo entre dois quadros (chave duplicada, troca de câmera errada), tremor indesejado.
- Velocidade constante em coisa viva; tudo começando junto; personagem congelado (sem idle).
- Movimento sem motivo; pausa longa demais ou nenhuma pausa antes do impacto.
- Motion blur ausente em movimento rápido ou borrão em quadro que deveria estar parado.

**Som**
- Efeito fora do quadro do evento (adiantado/atrasado mais de 1–2 quadros); evento importante sem som.
- Música terminando depois do vídeo ou cortando no meio de uma nota; pico da música fora do impacto.
- Distorção (pico > -1 dBTP), volume fora de -14 LUFS (±1), voz encoberta pela música.

**Técnico**
- Resolução, fps e duração do briefing; `yuv420p`, BT.709, AAC 48 kHz; arquivo abre no celular.

## 3. QA automático

```
python <skill>/scripts/estudio.py qa render/final.mp4 [--expect 30] [--lufs -14]
```

Gera `final_qa.json` e uma folha de contato, e avisa: resolução ímpar · pix_fmt ≠ yuv420p · sem vídeo · duração
diferente da esperada · **tela preta** (intervalo) · **imagem parada** (intervalo; ok se a pausa for intencional) ·
volume fora do alvo · pico verdadeiro alto · vídeo sem som. Aviso técnico zerado não substitui olhar a folha.

Conferir a cor de um pixel (x=960, y=540) de um still, sem bibliotecas extras (funciona em qualquer shell):
```
python -c "import subprocess as s;b=s.run(['ffmpeg','-v','error','-i','still.png','-vf','crop=1:1:960:540,format=rgb24','-f','rawvideo','-'],capture_output=True).stdout;print('#%02x%02x%02x'%tuple(b[:3]))"
```

## 4. Correções

Modelo que o usuário usa (ensine se ele disser só "não gostei"):

> Em [SEGUNDO], [O QUE VEJO]. Quero [RESULTADO]. Referência: [PRINT]. Não mude o resto.

Como você executa:
1. Repita o pedido em uma linha (segundo/quadro, o problema, o resultado esperado) e o que NÃO vai mudar.
2. Mude só isso no `cena.py` (uma correção por vez quando forem independentes; várias se o usuário listou várias).
3. Gere um antes/depois do trecho: `stills --frames` nos mesmos quadros e mostre lado a lado.
4. Depois do OK, refaça só os quadros afetados: `render cena.py --range a-b --overwrite` (o resto é reaproveitado).
5. Se a correção muda o tempo (som/cortes), refaça a prévia inteira com som.

Pedidos vagos ("mais premium", "refaz") → 2–3 perguntas objetivas ou duas variações em stills para escolher.

## 5. Entrega

- `render/final.mp4` (H.264, yuv420p, BT.709, AAC 48 kHz, -14 LUFS), mais o que fizer sentido:
  versão com fundo transparente (`--transparent` + `assemble --transparent --out final.mov`, ProRes 4444),
  versões por formato (16:9, 9:16 1080×1920, 4:5 1080×1350: mude `resolution` e reenquadre as câmeras, não corte),
  um still bonito para capa/thumbnail (`stills --frames N --percent 100 --samples 256`).
- three.js: o HTML autocontido (`bundle_html.mjs`) além do MP4.
- Diga ao usuário o que foi conferido, o que foi suposto (fatos/números) e onde estão os arquivos.
