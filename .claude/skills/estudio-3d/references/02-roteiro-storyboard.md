# 02 · Briefing, roteiro com tempo e storyboard

O fluxo em 7 passos (com portões de aprovação): **1 Referência · 2 Teste do personagem · 3 Roteiro com tempo ·
4 Animação em prévia · 5 Render final · 6 Som · 7 Revisão com print.** Nesta skill o briefing vem antes de tudo e o
storyboard fica entre o roteiro e a prévia.

Os prompts abaixo são modelos: troque o que está entre colchetes. Eles servem tanto para o usuário pedir quanto para
você se orientar (você é quem executa).

## 1. Referência

Não comece por "um vídeo premium". Comece por um exemplo.

> Veja este vídeo/imagem quadro a quadro e me diga o que faz ele parecer caro: material, luz, câmera, movimento dos
> olhos, ritmo e texto. Depois me diga como fazer isso com o meu [personagem/produto]. Ainda não crie nada.

- Vídeo em `referencias/`: extraia quadros para olhar (`python <skill>/scripts/contact_sheet.py ref.mp4 --count 16`).
- Link da internet: baixar é uma ação que precisa de OK (regra 1); peça o arquivo ou a permissão.
- **Funciona**: vídeo de referência e imagem da tela que se quer. **Não funciona**: "mais bonito", "mais premium",
  "nível Pixar" sem exemplo.

## 2. Briefing (`briefing.md`)

Pergunte só o que falta, numa mensagem curta e numerada. O mínimo para começar:

1. O que é o vídeo em uma frase, para quem e onde vai passar (formato: 16:9, 9:16, 1:1, 4:5).
2. Duração (15/30/60 s) e estilo (com referência, se houver).
3. Herói: personagem (nome, material, personalidade em 3 palavras) ou produto (formas, cores hex, medidas).
4. Texto exato do fim (CTA), site, **arquivo do logo** (SVG).
5. Som: música do usuário, música sintetizada (grátis) ou biblioteca paga (só com OK); narração?
6. O que não pode aparecer.

Se o usuário disser "decide você", decida, registre as suposições no briefing e mostre-as junto do roteiro.

## 3. Roteiro com tempo (`roteiro.md`)

> Escreva um roteiro de [25] segundos em tabela: tempo, o que o personagem sente, o que a câmera faz, o texto na tela
> e o som. Cada cena precisa ter uma emoção. Use só estes comentários reais: [LISTA]. Não mude o texto de ninguém e
> esconda os nomes.

Regras:
- **Uma emoção por cena** (ex.: sono, susto, atenção, pânico, decisão, piscada) e um motivo para cada movimento.
- Quadro = segundos × fps + 1. Anote o quadro de cada evento: imagem e som usam o MESMO número.
- Dê 1–2 s para cada coisa importante ser lida; texto na tela: ~3 palavras por segundo no máximo.
- Antecipação 4–8 quadros antes de toda ação grande; acomodação 8–15 quadros depois.
- Arco de ritmo: calma → acúmulo → caos → silêncio → impacto → respiro.
- O fim cai numa batida da música, junto com o último elemento da tela.
- **Não funciona**: personagem girando ou flutuando sem motivo; comentário inventado (o público percebe).

Formato da tabela (o modelo já vem no projeto):

| # | Início (s) | Fim (s) | Quadros | Plano / câmera | Ação + emoção | Som (quadro exato) | Texto na tela |
|---|---|---|---|---|---|---|---|

Mostre o roteiro e espere o OK antes de modelar a cena inteira.

## 4. Teste do personagem / produto

> Crie [PERSONAGEM] em [MATERIAL] no Blender, por Python. Use a forma e as cores oficiais, que estão em [PASTA]. Ele
> precisa ser reconhecido só pela silhueta. Luz principal macia, preenchimento fraco e contorno por trás. Faça só uma
> imagem parada e compare com a referência.

Se for pelúcia, acrescente:

> Gere o pelo fio por fio: fios finos, muito densos e penteados na mesma direção.

(Referência de escala: um personagem de pelúcia premium usou 2,17 milhões de fios. `st.fur(ob, density=1.0)` ≈ 2 M.)

- **Funciona**: forma simples, cor forte, silhueta clara. No pelo: fio fino e penteado.
- **Não funciona**: esconder uma forma fraca com detalhe. No pelo: fio grosso e bagunçado vira grama.
- Comando: `estudio.py stills cena.py --seconds 0.5` (ou 3 ângulos: crie 3 câmeras e use `st.cut`).
- Mostre 1–3 stills. Ajuste até o OK. Só então anime.

## 5. Storyboard (stills dos momentos-chave)

Antes de animar tudo, bloqueie a cena: posições-chave, câmera de cada batida, textos no lugar.

- Blender: `estudio.py stills cena.py --seconds t1,t2,...` (um tempo por batida, 3–8 batidas) →
  `render/stills/folha_stills.jpg`.
- three.js: `estudio.py three --style estilo.js --storyboard 6 --outdir storyboard/` (ou `--stills t1,t2`).
- Apresente cada painel com: número da batida, início e fim, texto exato na tela, o que muda em relação ao painel
  anterior, o que a câmera faz e os sons principais. Abaixo, liste os fatos e números que você teve de supor.
- Se o agente consegue mostrar HTML/artefatos, monte uma página com a grade de painéis e as legendas; senão, mostre
  a folha de contato e a tabela.
- Espere o OK. Depois do OK, construa a animação EXATAMENTE como no storyboard, reaproveitando o código da cena.
- **Storyboard em vídeo (animatic)**, quando o ritmo importa (narração, comercial longo): os stills (ou clipes que
  o usuário forneceu/aprovou baixar) + voz guia + música, com o rótulo de cada plano:
  `estudio.py voz narracao.txt --split --out audio/vg.wav` (voz do sistema, mede cada frase) e
  `estudio.py animatic storyboard.json` (formato em `11-formatos-comerciais.md` §3). Só para aprovação.

## 6. Animação em prévia

> Anime com estas regras: os olhos se movem primeiro e o corpo vem 4 quadros depois. Todo movimento passa um pouco do
> ponto, volta e acomoda, como uma mola. O corpo amassa e estica no pulo e no susto. O pelo atrasa em relação ao
> corpo. O rosto tem só olhos: mude abertura, tamanho e direção para mostrar emoção. Antes de um movimento grande,
> faça uma preparação no sentido contrário.

Para a câmera:

> Ponha os cartões dentro da cena 3D, na frente e atrás do personagem, sem atravessar o corpo. Use profundidade de
> campo e borrão de movimento calculados no render. A câmera nunca fica totalmente parada. Nas trocas de cena, faça
> um chicote rápido com borrão.

- **Funciona**: olho antes do corpo, mola, preparação antes do salto, borrão real.
- **Não funciona**: velocidade constante, tudo se movendo junto, cartões colados por cima do vídeo pronto.
- Comando: `estudio.py preview cena.py` → `render/preview.mp4` + `render/folha_preview.jpg` (todos os momentos lado
  a lado). Filme longo: construa e mostre parte por parte (uma prévia por parte), como nos formatos comerciais.

## 7. Render final

> Mostre primeiro uma prévia em baixa qualidade, com todos os momentos lado a lado. Só renderize em Full HD depois de
> conferir. Divida os quadros entre várias placas. Se algo mudar, refaça só os quadros afetados.

Números de referência de um curta premium: 750 quadros Full HD, ~9 s por quadro numa NVIDIA L40S, 128–256 amostras
por pixel com redução de ruído.

- **Funciona**: prévia barata, render em paralelo, fundo transparente (`--transparent`): trocar a cor do fundo não
  exige refazer o 3D.
- **Não funciona**: renderizar em alta para descobrir se a cena ficou boa.

## 8. Logo em 3D (com o arquivo do usuário)

> Refaça esta logo em 3D, usando os números exatos do SVG: [ARQUIVO]. Casca de vidro grossa e transparente, com borda
> arredondada que distorce a luz. Miolo aceso com o degradê da marca. Símbolo em relevo. Fundo quase preto com um
> brilho da cor da marca atrás.

- `st.svg_logo('referencias/logo.svg', width=2, depth=0.25, bevel_depth=0.04, material=st.M.glass(...))` + uma cópia
  um pouco menor por dentro com `emissive=3` (as cores do SVG acesas) ou um degradê emissivo (receita completa em
  `05-materiais-luz.md`).
- **Funciona**: fundo escuro, borda grossa e luzes que aparecem só no reflexo.
- **Não funciona**: vidro em fundo liso e claro (sem nada para refletir, parece plástico).
- Sem SVG? Peça. Nunca redesenhe a marca.

## 9. Som

> Ache na música o momento mais forte e alinhe com [QUADRO DA EXPLOSÃO]. Termine a trilha em uma batida, junto com o
> último elemento da tela. Ponha um som curto em cada cartão, pulo e texto. Volume final: -14 LUFS.

Exemplo de pedido de efeito para geradores de som (em inglês): `single soft cute bubble pop UI notification, short,
clean, dry`. Detalhes em `07-som.md`.

## 10. Como o usuário dirige você

Modelo de correção:

> Em [SEGUNDO], [O QUE VEJO]. Quero [RESULTADO]. Referência: [PRINT]. Não mude o resto.

Exemplo: *Na tela dos ícones, o branco está estourado. Quero ver o relevo e a sombra. Não mude o resto.*

Modelo de autorrevisão (você aplica sempre, sem ele pedir):

> Antes de me entregar, abra os quadros e procure: objeto atravessando outro, texto cortado, letras encostando,
> quadro vazio, tremor, branco estourado e cor diferente da marca. Corrija e só depois me mostre.

- **Funciona**: print com seta, um pedido por linha, dizer o que não mudar.
- **Não funciona**: "não gostei", "refaz", dez ideias na mesma frase. Se vier assim, faça 2–3 perguntas objetivas
  (qual segundo? o que incomoda: cor, ritmo, enquadramento?) ou proponha duas variações em stills.
