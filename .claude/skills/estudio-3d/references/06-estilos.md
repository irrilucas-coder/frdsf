# 06 · Os 8 visuais (three.js) e como recriá-los no Blender

Cada visual tem uma animação de referência completa em `assets/threejs/styles/<id>.js` (código-fonte original, com
um tema de exemplo). **A referência mostra o visual, não a história**: os objetos, o layout e as batidas dela
pertencem ao tema dela. Descubra o que o conteúdo do usuário precisa mostrar e construa isso no mesmo visual.

Como escolher:

| Conteúdo | Visual |
|---|---|
| Processo que acontece num lugar (ciclo, jornada, cadeia de suprimentos) | Low-Poly, Tiny Diorama |
| História ou processo em poucos passos, tom de livro | Paper Pop-Up, Spotlight Stage |
| Números amigáveis, crescimento, comparação, tema não técnico | Soft Clay |
| Planta, montagem, "como é feito", ergonomia, medidas | Blueprint Build |
| Como algo funciona, fluxo que "acende" na ordem (luz, energia, sinais, dinheiro) | Neon Sign |
| App, fluxo de telas, passos de interface, estatísticas, depoimentos | Floating Screens |
| História, fábula, fato histórico em cenas | Spotlight Stage |

Para cada visual: arquivo, fontes (Google Fonts que o estilo carrega), o que caracteriza e a tradução para o Blender
(`st.` = API do `03-blender-pipeline.md`).

---

## Low-Poly — `low-poly.js` · fonte Oswald · explicativo
- **Visual**: um mundo em miniatura de formas planas e facetadas, como papel dobrado ou pedra cortada: cada triângulo
  um tom, vizinhos levemente diferentes, paleta curta de areia, coral e creme contra água verde-azulada e verdes sálvia.
- **Luz**: um sol baixo e quente de lado, sombras de borda macia, céu azul frio preenchendo os lados de sombra (cada
  faceta fica quente OU fria), névoa pêssego engolindo a distância.
- **Materiais**: facetas foscas tipo papel, sem textura; só a água um pouco brilhante; cor por triângulo, nunca degradê.
- **Câmera**: uma grua contínua com lente longa e foco raso tipo tilt-shift (parece maquete): perto de cada etapa, depois
  abre para a cena toda.
- **Acabamento**: DOF e motion blur reais, cores fiéis, vinheta suave, grão mínimo.
- **Bom para**: processos num lugar; cada etapa é um ponto da paisagem com uma bandeirinha de papel e a câmera percorre
  o caminho.
- **No Blender**: `blob`/`cone` com poucos segmentos + `shade_smooth(ob, False)` (flat) e um `displace` leve; cor por
  face (`M.assign(ob, mat, faces=[...])` com 3–4 tons próximos); `world_sky(elevation=12)` + `sun` quente baixo +
  névoa (volume `principled` no mundo ou `world_gradient` pêssego no horizonte); câmera 85–135 mm, `fstop=1.4`
  (tilt-shift) e `shot.crane`/`dolly` contínuos; bandeiras = `plane` com `M.paper` e `text`.

## Paper Pop-Up — `paper-pop-up.js` · fonte Fraunces · história
- **Visual**: um livro pop-up aberto numa mesa de madeira à luz de abajur; cada cena é feita de cartão cortado, impresso
  em poucas cores chapadas, dobrado no meio, em camadas sobre mecanismos de dobra reais, com o miolo claro aparecendo em
  cada borda cortada.
- **Luz**: um abajur quente do alto à esquerda, sombras macias (cada camada sombreia a de trás e as duas abas de cada
  dobra recebem luz diferente), contorno frio fraco por trás, a mesa some no escuro.
- **Materiais**: cartão grosso sem revestimento com fibra e leve ondulação, tinta fosca com grão, cartão cru nas bordas
  e numa margem fina em volta de cada forma, capas de tecido, madeira escura oleada.
- **Câmera**: lente longa olhando pela dobra central de ~25° acima, a página enchendo o quadro; uma deriva lenta da
  esquerda para a direita que "respira" a cada virada de página e termina num leve push-in; foco raso nas camadas do meio.
- **Bom para**: história ou processo em poucos passos: uma página dupla por passo, um assunto grande no meio, peças de
  apoio dos lados e uma frase curta numa fita de papel. Uma aba de puxar pode mostrar uma mudança no lugar.
- **Mecanismos de dobra** (do código): V-fold (cartão vincado colado através da dobra, levanta quando a página abre),
  box fold (recorte de pé à frente de uma aba, preso por uma alça), float (peça colada numa aba por uma lingueta,
  pode tremer quando a página assenta), slide (sobe por uma fenda puxada pela aba).
- **No Blender**: `box` finos (2 mm) com `M.paper(cor)` e borda clara (`solidify` + segundo material na lateral),
  páginas como `plane` com pivô na lombada (`empty` + rotação animada), abas como pivôs que acompanham o ângulo da
  página (`bake` com a fórmula da dobra), `M.wood` na mesa, `spot`/`area` quente pequeno como abajur, `world_color`
  escuro.

## Soft Clay — `soft-clay.js` · fonte Fredoka · explicativo (usa TEXT3D)
- **Visual**: tudo modelado em massinha e filmado como stop-motion numa mesa pequena: formas gordinhas e levemente
  tortas com digitais, marcas de ferramenta e furinhos, poucas cores de uma mesma caixa de massinha, fundo de papel
  infinito.
- **Luz**: uma lâmpada grande e macia do alto à esquerda formando uma poça no fundo e caindo nos cantos, mais luz
  suave do céu bloqueada em cada vinco e embaixo de cada objeto (sombras de contato reais).
- **Materiais**: massinha fosca e cerosa com brilho aveludado; superfície de digitais, arrastos de faca, furinhos e
  emendas; pontos apertados um pouco mais brilhantes; cada cor com uma segunda cor riscada dentro. Fundo de cartolina.
- **Câmera**: lente macro com foco raso num dolly lento: começa perto o bastante para ler as digitais, acompanha a ação,
  recua no mesmo movimento até o cenário caber e termina num leve push-in.
- **Acabamento**: cores fiéis, quase sem bloom, vinheta leve, pouco grão; leve tremor da lâmpada de pose em pose.
- **Bom para**: o que dá para contar com poucos objetos amigáveis numa mesa: quantidades como pilhas, crescimento,
  comparação, personagens simples, números ou palavras como letras gordas de massinha.
- **No Blender**: `blob`, `capsule`, `box(radius=0.1)` com `M.clay(cor)` (digitais embutidas), `text(...)` gordo com
  `bevel_depth` alto e `M.clay`, `cyclorama` de papel, `area` grande do alto-esquerda + `world_color` claro,
  `st.on_twos(2)` e `noise` na potência da luz. Modelo pronto: `cena_explicativo.py` (com `STOP_MOTION = True`).

## Tiny Diorama — `tiny-diorama.js` · fonte Fredoka · explicativo
- **Visual**: um mundinho inteiro numa placa flutuante, como a maquete de um designer: prédios arredondados, uma van de
  brinquedo, pessoas-pino e árvores-pirulito em poucas tintas foscas, sobre uma placa grossa de terreno cujo corte mostra
  solo, argila e pedras.
- **Luz**: um sol quente e macio da frente-esquerda que desce e esquenta ao longo do clipe, céu frio escurecendo cada
  vinco e contato, e lampadinhas que assumem no final.
- **Materiais**: superfícies pintadas foscas, grama flocada com leve brilho, corte de terra pintado à mão com pedras de
  verdade, placas de cartão. Uma cor de destaque só para o que a história acompanha.
- **Câmera**: lente longa, três quartos de cima, a placa enchendo o quadro. A placa gira numa base mostrando cada parada
  enquanto a câmera sobe e se aproxima devagar; nenhum dos dois para.
- **Acabamento**: tilt-shift forte (faixa fina nítida em volta da ação que viaja com a história; o resto derrete),
  cores fiéis um pouco ricas, vinheta leve.
- **Bom para**: lugares, sistemas e trajetos com algumas paradas e algo que viaja entre elas. Cada parada é uma
  construção com placa que vira da cor neutra para a cor de destaque quando sua parte termina.
- **No Blender**: placa = `box((12, 8, 1.2), radius=0.3)` com faixas de `M.matte` marrom nas laterais e `blob`s de
  pedra, prédios `box` arredondados, árvores = `cylinder` + `sphere`, pessoas = `capsule` + `sphere`, estrada = `tube`
  achatado; `turntable` na placa, `shot.crane` + `push_in`, `fstop=1.2` com `rack_focus` acompanhando a van;
  `sun` com `tween` na elevação/temperatura e `point` nas janelas no fim.

## Blueprint Build — `blueprint-build.js` · sem fontes externas (STROKEFONT) · explicativo
- **Visual**: uma folha de desenho técnico real: azul de blueprint com grão e vincos de dobra, carimbo, grade, traço
  branco em duas espessuras com arestas ocultas tracejadas, cotas e notas numeradas em letras de traço único. O desenho
  vira um wireframe 3D e depois um objeto sólido de pé sobre a própria planta.
- **Luz**: uma luz macia de trás e de lado (topos e um flanco acesos, faces próximas na sombra, sombra longa vindo para
  a câmera), preenchimento frio leve; no fim a luminária do modelo acende.
- **Materiais**: papel azul fosco, tinta branca chapada; o objeto construído é contido e real (carvalho claro, aço
  branco fosco, lã ferrugem, gesso, plástico grafite), com as linhas brancas ainda como um fantasma.
- **Câmera**: uma grua contínua com lente longa: começa bem de cima (planta plana), inclina para três quartos enquanto o
  desenho ganha altura e continua se aproximando até o último quadro.
- **Bom para**: plantas, montagens e "como é feito": primeiro a planta, depois o objeto, com cotas e 2–3 notas
  numeradas presas aos lugares de que falam.
- **No Blender**: folha = `plane` com `M.principled('#1d4e89', rough=0.9)` + grade com `M.emission` fraca em `tube`
  finos; wireframe = modificador `WIREFRAME` (`ob.modifiers.new('w', 'WIREFRAME')`) com `M.emission('#ffffff')`;
  transição wire → sólido com um plano de corte (`boolean` animado) ou `pop_in` do sólido por baixo; cotas = `tube` +
  `text(font='mono')`; câmera de cima (`rotation` 0) indo para 3/4 com `shot.dolly` + `shot.look`.

## Spotlight Stage — `spotlight-stage.js` · fontes Oswald + Playfair Display · história
- **Visual**: um teatrinho de brinquedo à noite: veludo carmim, palco de madeira gasta e um mundo pintado de recortes
  de cartão em camadas, com um cavalete de cartaz na frente para a legenda. A sala é escura; o assunto é destacado por
  fachos de luz cortando a névoa.
- **Luz**: só lâmpadas de palco, cada uma um spot real com facho visível: dois seguidores da plateia nos atores, dois
  gerais de frente que dão a cor da cena, uma luz de cima no centro da ação, um especial no cartaz e uma fileira de
  luzes de horizonte atrás do último plano. Sem preenchimento: o que nenhuma luz toca fica preto.
- **Materiais**: cartão grosso pintado em guache chapado com traço de tinta e grão, cartão cru nas bordas, hastes e
  arames de aço, veludo com galão dourado, tábuas escuras acetinadas.
- **Câmera**: um movimento lento e contínuo de uma poltrona da plateia: começa um pouco à esquerda, recua e atravessa
  enquanto o palco muda, depois sobe e entra com a ação; lente longa, palco inteiro nítido.
- **Acabamento**: fachos com névoa e poeira que só aparece dentro deles, sombras de cada camada na de trás, bloom no
  cartão mais claro, contraste de cinema, vinheta forte.
- **Bom para**: histórias, fatos históricos, fábulas, cenas passo a passo. A troca entre batidas é MOSTRADA (cenário
  sobe/desce/desliza), não cortada; o seguidor diz para onde olhar, a cor do geral diz onde e quando, e uma frase curta
  no cartaz nomeia a cena (pode ter um número correndo).
- **No Blender**: recortes = `box` finos (formas simples em silhueta) com `M.paper` em cores chapadas e borda crua,
  `st.spot` para cada lâmpada + volume no mundo (`principled volume` de densidade 0.02) para os
  fachos; cortinas = `plane` com `M.fabric('#7a0b1d')` e `displace`; `light_preset('dramatico')` como base.

## Neon Sign — `neon-sign.js` · sem fontes externas (STROKEFONT) · explicativo
- **Visual**: um desenho de linha feito de tubos de vidro reais numa parede de tijolo pintada à noite: núcleos
  brilhantes, gás colorido, retornos pintados de preto entrando em capas de borracha, espaçadores transparentes, cada tubo
  apagado esperando como vidro leitoso. Legendas pequenas em letras de tubo. Chão molhado espelhando o fim.
- **Luz**: os tubos são a única luz real: cada um joga sua cor no tijolo, forte logo atrás do vidro e caindo pela
  parede; cada piscada mexe a cena toda. Uma luz de rua fria e fraca mantém o vidro apagado legível.
- **Materiais**: tubo de vidro leitoso, tinta semibrilho sobre tijolo áspero com fuligem e escorridos de chuva, borracha
  preta, espaçadores de acrílico, conduíte galvanizado, asfalto molhado com poças.
- **Câmera**: lente longa, uma grua lenta e contínua: começa um pouco oblíqua (o vidro se destaca da parede), entra na
  parte que está acendendo, segue a luz parede abaixo e assenta baixa e de frente sobre o resultado e seu reflexo no
  chão molhado. Ainda derivando no último quadro.
- **Acabamento**: bloom largo dos núcleos estourados, contraste de cinema com pretos fundos, DOF leve, vinheta, grão
  fino, um traço de aberração cromática.
- **Bom para**: como algo funciona, como um diagrama que acende na ordem em que acontece (luz, eletricidade, sinais,
  água, trânsito, dinheiro, receita, trajeto). Uma batida = um grupo de tubos que acende porque o anterior acendeu;
  contornos são as coisas, uma perseguição de segmentos é o que flui entre elas, poses alternadas são o que se repete
  (chuva, chamas, rodas, batimento); a cor carrega significado. Uma legenda curta por batida; o último a acender é o
  resultado.
- **No Blender**: `tube(pontos, 0.015, M.neon(cor))` + `area`/`point` da mesma cor atrás; tubo apagado = mesmo `tube`
  com `M.glass('#dfe7ea', 0.25)`; acender = `visible` trocando o apagado pelo aceso + `tween` na energia da luz +
  `cues.cue(..., 'neon')`; parede = `box` com `M.concrete` escuro e `add_bump(kind='voronoi')`; chão molhado =
  `principled('#0b0c10', rough=0.05)`; `light_preset('neon')`.
- **Nota técnica (three.js no Windows)**: o primeiro render deste estilo compila shaders pesados (~1–2 min). O
  renderizador mostra o progresso e guarda o cache para os próximos.

## Floating Screens — `floating-screens.js` · fontes Fraunces + Inter · explicativo
- **Visual**: telas como objetos: cartões brancos impressos com uma interface real, cada um com um bloco de vidro
  transparente atrás, pendurados um na frente do outro numa sala clara e quente. O cartão mais novo está sempre mais
  perto e mais nítido; os anteriores ficam atrás, suavemente desfocados.
- **Luz**: uma grande janela macia do alto à direita na frente: cada cartão joga uma sombra macia no de trás e outra mais
  suave na parede, cada botão em relevo tem a sua sombrinha. Sala clara preenche: nada fica escuro.
- **Materiais**: cartão fosco impresso sobre vidro grosso com bordas polidas levemente verdes; peças de interface em
  relevo no mesmo cartão; parede de gesso pintada. Papel quente, tinta escura e exatamente UMA cor de destaque (só
  para "o que você aperta" e "pronto").
- **Câmera**: lente longa num dolly que passa pela fileira numa velocidade constante e nunca para; panoramiza para
  ficar no cartão mais novo, passa para o próximo quando ele chega voando e no fim recua até a sequência inteira caber.
  Foco sempre no cartão mais novo.
- **Acabamento**: cores de interface exatas, DOF e motion blur reais, vinheta fraca, quase sem grão; bloom só numa
  borda de vidro que acende.
- **Bom para**: qualquer coisa feita de passos ou telas: fluxo de app, workflow, processo, estatísticas, citações.
  Um cartão por passo, a ação de cada cartão encenada, um cabo de cada passo para o próximo.
- **No Blender**: interface desenhada em HTML → PNG (`html_to_png.mjs`) aplicada com `M.image(png)` num `plane`
  sobre `box` de vidro (`M.glass('#e8fff4', 0.0, 1.5)`); `area` grande do alto-direita; `world_color` claro e quente;
  `shot.dolly` com `ease='linear'` + `shot.rack_focus` para o cartão novo; cabos = `tube`.

---

## Regras comuns a todos os visuais (vêm dos prompts originais)

- Construa tudo em código: nada de modelos, imagens, HDRIs ou texturas baixados.
- Formas simples, lindamente iluminadas e acabadas, vencem modelos complicados que parecem errados. Desenhe o assunto
  com precisão e confira fatos e números.
- É vídeo, muitas vezes visto no celular: toda palavra necessária grande, nítida e na tela tempo suficiente para ler;
  o assunto enchendo a maior parte do quadro; tudo que importa dentro do quadro o tempo todo.
- Conte como explicativo/história, não como cartão de título: coisas acontecem a objetos ou personagens em 3–4 batidas
  que decorrem uma da outra, e a imagem conta. Palavras são legendas e rótulos pequenos, nunca o assunto.
- Uma batida nova não é automaticamente uma cena nova: quando a próxima ideia constrói sobre a anterior, fique no
  mesmo mundo (as coisas que importam ficam na tela e se movem, crescem, se reorganizam ou se transformam, e a câmera
  viaja).
- Quando a história realmente muda (outro lugar ou tempo, antes/depois, revelação), troque de cena do jeito do visual:
  um giro do cenário, uma página, um objeto que passa e limpa o quadro, uma mudança de luz. Sem cortes secos
  arbitrários.
- O número de cenas da referência não é modelo: ajuste o número de batidas ao conteúdo. 7–12 s, a menos que o conteúdo
  peça mais.
