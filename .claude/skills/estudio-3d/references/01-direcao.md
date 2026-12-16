# 01 · Direção: o que faz um vídeo 3D parecer caro

Nada aqui usa ferramenta ou arquivo da Pixar: é o que ela ensina de graça. A base são os 12 princípios da animação
da Disney, que John Lasseter (Pixar) levou para o 3D em 1987. O material (pelúcia, vidro, plástico) não é o segredo:
o que convence é a soma de **atuação, composição, câmera, foco, motion blur, luz, cor e ritmo**.

Cada seção termina com o "como" em código (`st.` = pacote `studio`, ver `03-blender-pipeline.md`).

## 1. Atuação: primeiro o pensamento, depois o movimento

O personagem precisa parecer que DECIDIU se mexer.

- **Olhar primeiro.** Ele vê a coisa e só depois vira o corpo (olhos lideram, corpo ~4 quadros depois).
- **Preparação.** Ele se encolhe antes de girar, agacha antes de pular, recua antes de avançar.
- **Amassa e estica.** Dá peso ao pulo e ao susto (volume constante: se achata, alarga).
- **Sobra.** O corpo passa do ponto, volta e para (mola). Partes soltas (pelo, orelhas, antena) atrasam.
- **Pausa.** Depois da explosão, ele fica quase parado. É aí que a piscada ganha força.
- **Rosto só com olhos** também atua: abertura (pálpebras), tamanho e direção do olhar mostram emoção.

Como: `st.eyes_then_body(ch, ponto, quadro, delay=4)` · `st.anticipate(...)` · `st.hop/drop` (squash e stretch
embutidos) · `st.spring_to` · `st.delay(origem, destino, 'rotation_euler', 3)` (atraso de partes) · `st.blink`
na virada · `st.idle(ch)` (respiração + balanço + piscadas) · pausas = simplesmente não animar por 10–20 quadros
(mas com `idle`/`noise` por baixo: quase parado, nunca morto).

## 2. Composição: uma ideia por quadro

- **Um único destaque.** O olho precisa saber para onde ir.
- **Silhueta clara.** O personagem deve ser reconhecido só pelo contorno (teste: render preto sobre branco).
- **Contraste de cor.** O herói é o único elemento saturado; o resto é quase neutro.
- **Espaço vazio.** O começo limpo faz a avalanche parecer enorme.
- **Camadas.** Algo na frente (desfocado), o personagem no meio, algo atrás.
- **Regra dos terços e olhar com ar**: espaço na direção para onde o personagem olha ou anda.
- **Formato vertical (9:16)**: herói maior e centralizado, texto no terço central, nada importante nas bordas
  (as interfaces das redes cobrem topo e base).

Como: paleta `P = dict(...)` no topo da cena com UM acento · `st.cyclorama` neutro · objetos de primeiro plano
perto da câmera (o DOF desfoca) · `st.frame_objects(cam, [obs])` para enquadrar.

## 3. Câmera: cada movimento tem um motivo

| Movimento | Sensação | Função `st.shot` |
|---|---|---|
| Começar colado e recuar | curiosidade | `dolly(cam, para, f0, f1)` |
| Girar devagar em volta | profundidade | `orbit(cam, f0, f1, graus)` |
| Aproximar aos poucos | pressão, emoção | `push_in(cam, f0, f1, 0.15)` |
| Avançar rápido | impacto | `push_in(..., 0.4, ease='in')` ou `dolly` curto |
| Chicote (whip) com borrão | energia, troca de cena | `look(cam, ponto, f, f+5)` + motion blur |
| Abrir o quadro | revelação | `dolly` para trás + `crane` para cima |
| Subir/descer (grua) | começo/fim, solenidade | `crane(cam, f0, f1, up)` |
| Câmera na mão | documental, tensão | `handheld(cam, 0.6)` |
| Dolly zoom | vertigem, choque | `dolly_zoom(cam, f0, f1)` |

- Uma lente do começo ao fim (50 mm) dá unidade; a câmera chega perto ANDANDO, sem zoom.
- Produto: 85–100 mm (sem distorção), câmera baixa = herói monumental.
- A câmera nunca fica totalmente parada: `handheld(cam, 0.3)` sutil ou deriva lenta.
- Cortes: vários ângulos no mesmo .blend com `st.cut(quadro, camera)`; corte na batida da música.

## 4. Foco: diga para onde olhar

- O rosto (ou o produto) guia o foco na maior parte do vídeo.
- O que está longe dele desfoca de leve; de muito perto o desfoque aumenta (macro).
- Se tem texto para ler, diminua o desfoque (f/5.6–8).
- Troca de foco = troca de assunto: `st.shot.rack_focus(cam, a, b, f0, f1)`.

Como: `st.camera(..., fstop=2.8, focus=objeto)` · f/1.8–2.8 retrato/produto · f/4–5.6 personagem com cenário ·
f/8 explicativo com texto.

## 5. Motion blur: o que dá velocidade

Uma câmera real borra o que passa rápido. Sem isso, o 3D parece uma sequência de fotos.

- 30 quadros por segundo, obturador 0,55 (o borrão dura pouco mais da metade de cada quadro).
- Calculado no render, para câmera, personagem e objetos (o `st.cycles` já liga).
- Bom para esconder trocas: um objeto pode virar outro no meio de um giro rápido.
- Borrão sozinho não dá peso: o movimento precisa ACELERAR e FREAR (easing, mola).

## 6. Luz: desenhe a forma

- **Principal**: grande e macia, de um lado (45° na frente, acima).
- **Preenchimento**: fraca, do outro lado, para a sombra não ficar preta (razão 3:1 a 4:1).
- **Contorno**: por trás, para separar o personagem do fundo.
- Vidro e metal precisam de coisas para refletir: réguas de luz, fundo escuro. Vidro em fundo claro e liso parece
  plástico.
- Mudança de luz conta história: quando o produto chega, a luz muda (cor, direção, intensidade).

Como: `st.light_preset('pixar'|'produto'|'dramatico'|'noite'|'por_do_sol'|'neon', target=...)` ou `st.three_point`
e `st.area` à mão. Detalhes em `05-materiais-luz.md`.

## 7. Cor e ritmo: conte a história sem palavras

- **Cor**: fundo claro no começo, branco na virada, quase preto na logo (um arco de cor = um arco emocional).
- **Ritmo**: calma, acúmulo, caos, silêncio, impacto e respiro.
- **Som**: a explosão da música cai junto com a explosão na tela; o vídeo termina numa batida.

## Prompt de direção (use em você mesmo antes de animar)

> Dirija esta cena como um curta de animação. Para cada plano, diga: o que o personagem pensa, para onde o público
> olha, por que a câmera se move, o que está em foco e qual contraste muda em relação ao plano anterior. Use
> preparação, amassa e estica, sobra e pausa. Lente de [50] mm. Profundidade de campo e motion blur calculados no
> render. Três camadas de profundidade. Luz principal, preenchimento e contorno. Se um movimento não tiver motivo,
> tire.

**Funciona**: contraste. Uma pausa antes do impacto, o vazio antes do caos.
**Não funciona**: usar tudo ao mesmo tempo. Se tudo se move, nada chama atenção.

## O que funciona / o que não funciona (resumo)

| Funciona | Não funciona |
|---|---|
| Referência (vídeo/imagem) antes de pedir | Pedir "premium", "mais bonito", "nível Pixar" sem exemplo |
| Testar o personagem antes do vídeo | Esconder uma forma fraca com detalhe |
| Material real (comentários, números e textos de verdade) | Comentário ou dado inventado: o público percebe |
| Uma emoção em cada cena | Personagem girando ou flutuando sem motivo |
| Câmera, foco e borrão dentro do 3D | Efeito 2D colado por cima do 3D pronto |
| Prévia barata antes do render | Renderizar em alta cedo demais |
| Correção com print, um pedido por linha | "Não gostei", "refaz", dez ideias na mesma frase |
| Revisar e corrigir antes de mostrar | Aceitar a primeira versão |

## Para estudar (links públicos)

- 12 princípios da animação: https://en.wikipedia.org/wiki/Twelve_basic_principles_of_animation
- Lasseter, 1987, *Principles of Traditional Animation Applied to 3D Computer Animation*:
  https://history.siggraph.org/learning/principles-of-traditional-animation-applied-to-3d-computer-animation-by-lasseter/
- Pixar in a Box (Khan Academy): https://pixar.com/pixar-in-a-box
- Manual do Cycles: https://docs.blender.org/manual/en/latest/render/cycles/index.html
- Motion blur no Blender: https://docs.blender.org/manual/en/latest/render/cycles/render_settings/motion_blur.html
- Câmeras no Blender: https://docs.blender.org/manual/en/latest/render/cameras.html
- Um curta 3D feito só com código, para estudar: https://github.com/awesomeguy2323/keep-warm
