# 04 · Animação: os 12 princípios em código e receitas de atuação

Regra-mãe: **primeiro o pensamento, depois o movimento.** Movimento sem motivo, tire. Velocidade constante e tudo se
movendo junto são os dois sinais mais fortes de "animação de computador".

## Sumário
1. Os 12 princípios → funções · 2. Tabela de tempos (30 fps) · 3. Receitas de atuação · 4. Objetos, texto e
motion graphics · 5. Câmera e transições · 6. Estilos de movimento · 7. Armadilhas

## 1. Os 12 princípios → funções `studio`

| Princípio | O que é | Como |
|---|---|---|
| 1 Amassa e estica | Volume constante: achata e alarga no impacto, estica na velocidade | `squash`, `stretch`, embutidos em `hop`/`drop` |
| 2 Antecipação | Movimento contrário antes da ação | `anticipate(...)`, `hop(..., anticipation=6)` |
| 3 Encenação | Uma ideia clara por vez, silhueta legível | Composição + câmera (`01-direcao.md`) |
| 4 Direto vs. pose a pose | Simulação contínua vs. poses-chave | `bake(fn)` (contínuo) vs. `keys([...])` (poses) |
| 5 Continuidade e sobreposição | Partes soltas atrasam e passam do ponto | `delay(origem, destino, prop, 3)`, `spring_to` |
| 6 Aceleração e desaceleração | Sai devagar, chega devagar | `ease='inout'` (padrão), chaves Bezier |
| 7 Arcos | Nada vivo anda em linha reta | `hop`, `follow_path`, `orbit` |
| 8 Ação secundária | Algo menor reforça a principal (piscar, balançar) | `blink`, `idle`, `noise` |
| 9 Tempo | Quantidade de quadros = peso e emoção | tabela abaixo |
| 10 Exagero | Empurre a pose além do real (com gosto) | `amount`/`height` maiores, holds mais longos |
| 11 Desenho sólido | Volume, peso, assimetria | formas arredondadas, `bevel`, poses não espelhadas |
| 12 Apelo | Formas simples, proporções fofas, olhos grandes | `mascot`, paletas curtas |

## 2. Tabela de tempos (30 fps)

| Ação | Quadros |
|---|---|
| Piscada | 2 fecha + 1 segura + 4 abre (= `blink`) |
| Olhos mudam de alvo (sacada) | 3–4 |
| Corpo segue os olhos | +4 de atraso, gira em 10–16, assenta em 8–12 |
| Antecipação pequena / grande | 4–6 / 8–15 |
| Pulo de 0,5 m | ~18–22 no ar (gravidade real: `hop`, `drop`) |
| Squash no pouso | ataque 2–3, recuperação 10–14 |
| Pop-in de ícone/rótulo | 8–12; cascata com 2–4 entre itens |
| Pausa antes do impacto | 6–15 (com silêncio no som) |
| Texto na tela | ≥ 1 s, ~0,3 s por palavra |
| Movimento de câmera | 24–60; chicote 4–6 |
| Corte | na batida da música (100 bpm = a cada 18 quadros) |

## 3. Receitas de atuação (mascote `ch = st.mascot(...)`, `S = st.sec`)

**Vê → pensa → decide** (a cena mais útil que existe)
```python
f = S(1.0)
st.look_at(ch, alvo, f)                        # olhos chegam em 4 quadros
st.blink(ch, f + 14)                           # piscada de "processando"
st.eyes_then_body(ch, alvo, f + 24, delay=4)   # decide: corpo vira e passa do ponto
```

**Susto (take)**: encolhe, estica, olhos arregalam, segura, volta.
```python
f = S(2.0)
st.squash(ch.body, f, 0.25, attack=5, recover=0)          # encolhe (antecipação)
st.stretch(ch.body, f, f + 9, 0.35)                       # estica para cima
for e in ch.eyes:
    s0 = st.value_at(e, 'scale', f)
    st.spring_to(e, 'scale', s0, s0 * 1.25, f, 12)        # arregala
    st.spring_to(e, 'scale', s0 * 1.25, s0, f + 30, 14)   # volta depois do hold
st.cue(f, 'pop', f=900)
```

**Pulo de alegria** (dois pulinhos no lugar, o segundo menor)
```python
st.hop(ch.root, S(3.0), S(3.6), height=0.35, anticipation=5)
st.hop(ch.root, S(3.6), S(4.1), height=0.2, anticipation=3)
st.cue(S(3.6), 'jump'); st.cue(S(4.1), 'thud', gain=0.6)
```

**Tristeza** (pálpebras meio fechadas, corpo inclina, olhar baixo)
```python
f = S(5.0)
for lid in ch.lids:                                   # -38° aberto ... +90° fechado
    st.tween(lid, 'rotation_euler', st.rot(-38)[0], st.rot(15)[0], f, f + 12, index=0)
st.tween(ch.body, 'rotation_euler', 0, st.rot(8)[0], f, f + 20, index=0)   # inclina para a frente
st.look_at(ch, (0, -3, 0.0), f, frames=8)            # olhar para o chão, devagar
```

**Andar gingando** (mascote sem pernas: o corpo ginga e quica um pouco a cada passo)
```python
import math
from mathutils import Vector
f0, f1, passo = S(1), S(3), 8                          # um passo a cada 8 quadros
st.move(ch.root, (-2, 0, 0), (0, 0, 0), f0, f1, 'inout')
fase = lambda q: math.sin((q - f0) * math.pi / passo)
st.bake(ch.body, 'rotation_euler', lambda q: math.radians(6) * fase(q), f0, f1, index=1, by_frame=True)
st.bake(ch.body, 'location', lambda q: Vector((0, 0, 0.04 * abs(fase(q)))), f0, f1, by_frame=True)
```

**Falar** (narração): `st.talk(ch, S(1.2), S(3.4))` alinhado às frases da voz; olhos e corpo continuam atuando.

**Acenar**: `st.wave(ch, side=-1, frame=S(6))` (braço sobe ~125° para fora: fica visível ao lado da cabeça).

**Idle**: `st.idle(ch)` sempre, do começo ao fim (respiração, balanço, piscadas naturais com `auto_blinks`).

**Pelo atrasando**: pelo de partículas acompanha a malha. Para "sobra" visível, aparente orelhas/antenas/tufos a
empties e use `st.delay(ch.body, tufo, 'rotation_euler', 3, scale=1.4)`; dinâmica de cabelo real (hair dynamics
do Blender) é possível via `bpy`, mas cara: use só em close.

## 4. Objetos, texto e motion graphics

**Chegar com peso**: `st.drop(ob, f, from_z=2.5)` (queda real + quiques + squash). Anote o quadro do pouso para o som:
`pouso = f + round(math.sqrt(2 * altura / 9.81) * st.fps())`.

**Chegar num ponto no ar** (cartão, ícone flutuante): `st.spring_to(ob, 'location', de, para, f, 30)`.

**Aparecer**: `st.pop_in(ob, f, 10)`; cascata `st.stagger(itens, lambda o, q: st.pop_in(o, q, 8), f, 3)`.

**Texto letra a letra**
```python
palavra, x = 'OLÁ!', -0.9
for i, ch_ in enumerate(palavra):
    L = st.text(ch_, size=0.5, depth=0.1, material=mat, location=(x + i * 0.34, 0, 1.2), name=f'letra{i}')
    st.pop_in(L, S(2.0) + i * 3, 10)
    st.cue(S(2.0) + i * 3, 'tick', f=3000 + i * 200)
```
(Ajuste o espaçamento pela largura real: `st.bounds(L)[3].x`.)

**Contador de número** (sem scripts no render): crie um texto por valor e troque a visibilidade.
```python
vals = list(range(0, 101, 5))
for i, v in enumerate(vals):
    t = st.text(f'{v}%', size=0.8, material=mat, location=(0, 0, 1), name=f'num{v}')
    q = S(1.0) + i * 2
    st.visible(t, q, True)
    if i < len(vals) - 1:
        st.visible(t, q + 2, False)
```

**Engrenagens**: `st.turntable(g1, f0, f1, 360)` e `st.turntable(g2, f0, f1, -360 * dentes1 / dentes2)`.

**Linhas/caminhos que se desenham**: um `st.tube` com o `bevel_factor_end` da curva animado
(`st.tween(tubo.data, 'bevel_factor_end', 0, 1, f0, f1)`).

**Números e gráficos**: barras = `box` com `origin` na base e `st.spring_to(barra, 'scale', (1,1,0.001), (1,1,h), f)`.

## 5. Câmera e transições

- Movimento com motivo (`01-direcao.md`); câmera nunca morta: `st.shot.handheld(cam, 0.25)` ou deriva lenta.
- **Travelling lateral**: `shot.dolly(cam, (x, y, z), f0, f1)` + `shot.look(cam, (x, 0, alvo_z), f0, f1)`.
- **Chicote (whip pan)**: `shot.look(cam, novo_ponto, f, f + 5, 'inout')` com motion blur; corte escondido no borrão
  (`st.cut(f + 3, cam2)`).
- **Corte seco na batida**: `st.cut(quadro_da_batida, cam2)`.
- **Cortina de objeto**: algo grande passa colado na lente (`st.move(painel, ...)`) e a cena muda atrás dele.
- **Match cut**: duas câmeras enquadrando formas parecidas (círculo do sol → círculo do logo).
- **Abrir para revelar**: `shot.dolly` para trás + `shot.crane` para cima no fim.
- **Foco que conduz**: `shot.rack_focus(cam, a, b, f0, f1)`.

## 6. Estilos de movimento

| Estilo | Como |
|---|---|
| Pixar/fofo | molas, antecipação, overshoot, olhos expressivos, holds curtos |
| Produto premium | lento e suave (`ease='inout'`, 3–5 s por movimento), órbitas e varreduras de luz |
| Stop-motion de massinha | `st.on_twos(step=2)` + `st.M.clay` + leve tremor de luz (`noise` na potência) |
| Motion graphics | pop-ins, cascatas, movimento em grade, cortes no ritmo |
| Documental/real | `handheld`, lente longa, foco que procura, sem molas exageradas |
| Mecânico | velocidades constantes só onde é máquina; acelere/desacelere nas partidas e paradas |

## 7. Armadilhas

- **Mola no chão** atravessa o piso: chão = `drop`/`hop`.
- **Tudo começa no mesmo quadro**: escalone (`stagger`, `delay`).
- **Velocidade constante** (`ease='linear'`) em coisa viva: use `inout` ou mola.
- **Personagem sem idle**: parece congelado; o `idle` vai do começo ao fim.
- **Rodar sem motivo / flutuar sem motivo**: tire.
- **Braço atravessando a cabeça/corpo**: confira o still no pico do gesto.
- **Movimento rápido sem motion blur** (ou com borrão demais): obturador 0,55 é o padrão.
- **Encadear à mão**: use `st.value_at` para começar do valor animado.
