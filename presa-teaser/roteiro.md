# Roteiro com tempo

> Uma linha por batida. O tempo manda: imagem, ação e som são escritos no MESMO relógio.
> Quadro = segundos × fps + 1 (cena começa no quadro 1). Ex.: 2,5 s a 30 fps = quadro 76.
> Depois de aprovado, cada linha vira código em `cena.py` (posições, chaves, `st.cue(...)`).

Duração total: __ s · fps: 30 · quadros: 1–___

| # | Início (s) | Fim (s) | Quadros | Plano / câmera | Ação (o que se move e COMO: antecipação, overshoot, quem lidera) | Som (deixa no quadro exato) | Texto na tela |
|---|---|---|---|---|---|---|---|
| 1 | 0.0 | 1.5 | 1–45 | Geral, 35 mm, câmera desce devagar (crane) | Personagem parado, respira; olhos procuram | ambiência `room` · `whoosh` em 0.2 s | — |
| 2 | 1.5 | 3.0 | 46–90 | Médio, 50 mm, push-in leve | Olhos primeiro (4 quadros antes), corpo vira com overshoot | `pop` em 1.6 s | — |
| 3 | 3.0 | 4.5 | 91–135 | Close, 85 mm f/2.8, foco no rosto | Antecipação (agacha 6 quadros), pulo, squash ao pousar | `jump` 3.2 s · `thud` 4.1 s | — |
| 4 | 4.5 | 6.0 | 136–180 | Geral de novo | Produto/logo entra com mola; personagem acena | `success` 4.7 s · música termina NO TEMPO | Mensagem final |

## Regras de tempo que funcionam

- Uma ideia por plano; dê 1–2 s para cada coisa importante ser LIDA.
- Antecipação 4–8 quadros antes de toda ação grande; overshoot + acomodação 8–15 quadros depois.
- Olhos lideram, corpo segue ~4 quadros depois; pisque nas viradas de cabeça.
- O pico da música cai no quadro do impacto principal; o vídeo termina no tempo da música.
- Nada perfeitamente parado: respiração, deriva leve de câmera, partículas.
