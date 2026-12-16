# 12 · Render na nuvem e em várias máquinas

**Regra 1 da skill: nuvem custa dinheiro. Nada aqui roda sem um SIM explícito do usuário**, depois de ele ver a
estimativa de tempo e de custo. Criar conta, instalar o pacote `modal` e cadastrar cartão também são decisões dele.

## 1. Antes de pensar em nuvem

1. Meça: `python <skill>/scripts/estudio.py estimate cena.py` → segundos por quadro × quadros = horas locais.
2. Tente baratear primeiro (quase sempre resolve):
   - amostras 64–128 com redução de ruído (o padrão) em vez de 256+; `--noise 0.02` deixa o Cycles parar antes
     onde já está limpo;
   - vidro e pelo só onde a câmera vê de perto; `st.simplify()` em planos abertos;
   - prévia sempre em `preview` (16 amostras, 50 %); render final só depois do OK.
3. Várias máquinas suas, de graça: o `render` é retomável e trava cada quadro com um arquivo `.lock`, então duas
   ou mais máquinas podem renderizar a MESMA pasta ao mesmo tempo (pasta de rede ou sincronizada), cada uma
   pegando quadros livres:
   ```
   # máquina A e máquina B, mesma pasta do projeto, mesmo comando:
   python <skill>/scripts/estudio.py render cena.py --no-video
   # quando todos os quadros existirem, numa delas:
   python <skill>/scripts/estudio.py render cena.py          # pula tudo e só monta final.mp4 com o som
   ```
   As máquinas precisam da mesma versão do Blender. Numa máquina só, dois processos na mesma GPU NÃO aceleram.
   Partes diferentes em máquinas diferentes também servem: `render cena.py --range 1-900` numa,
   `--range 901-1800` na outra.

## 2. Quando a nuvem vale a pena

Muitos quadros pesados (filme de 60–75 s com vidro, pelo, 4K) e a máquina local levaria mais de uma noite, ou não
tem GPU. Para prévias e vídeos curtos, a máquina local basta.

**Como dizer ao usuário** (exemplo):
> O render final tem 1.800 quadros. Aqui leva ~25 s por quadro (~12,5 h). Na nuvem (Modal, GPU L4), em 30 GPUs ao
> mesmo tempo, sai em ~30–40 min. Custo estimado: [quadros × segundos por quadro na GPU da nuvem × preço por
> segundo da GPU, conferido em modal.com/pricing hoje] + alguns minutos de subida. Precisa de conta no Modal com
> cartão seu e de instalar o pacote `modal` (pip). Quer seguir com a nuvem ou prefere deixar rodando aqui à noite?

Não invente preço: abra a página de preços atual (ou peça ao usuário) antes de calcular. A GPU da nuvem pode ser
mais lenta ou mais rápida que a local; renderize 1 bloco pequeno primeiro para medir.

## 3. Modal (`assets/templates/modal_render.py`)

Modelo pronto, não executado nesta máquina (precisa de conta): na primeira vez, rode só um bloco pequeno
(`--frames 1-10`), confira os PNG e só então o resto.

Preparação (uma vez, com OK):
```
pip install modal
modal setup                    # login no navegador; conta e cartão do usuário
```
Uso, na pasta do projeto, depois de `estudio.py build cena.py`:
```
modal run <skill>/assets/templates/modal_render.py --blend cena.blend --frames 1-10      # teste: 1 bloco
modal run <skill>/assets/templates/modal_render.py --blend cena.blend --chunk 10 [--samples 128]
python <skill>/scripts/estudio.py render cena.py      # pula os quadros que vieram da nuvem e monta com som
```
- O que faz: empacota o `.blend` (fontes, imagens e logo vão dentro dele; a nuvem não vê o seu disco), sobe com o
  pacote `studio` para uma imagem Linux com a MESMA versão do Blender (`ESTUDIO_BLENDER_VERSION`, padrão 5.3.0),
  divide os quadros em blocos, renderiza cada bloco numa GPU em paralelo e baixa os PNG para `render/frames`.
- Retomável: quadros que já existem localmente são pulados.
- GPU: `ESTUDIO_GPU=L4` (padrão) ou outra do catálogo do Modal, como variável de ambiente antes do `modal run`.
- Cenas com arquivos externos grandes (HDRI, texturas escaneadas) sobem a cada bloco: prefira blocos maiores
  (`--chunk 20–30`) para não pagar transferência repetida.

## 4. Outras opções (todas com OK)

- Fazendas de render comerciais que aceitam Blender/Cycles: cobram por GHz-hora ou por quadro; o usuário cria a
  conta e envia o `.blend` empacotado (`File > External Data > Pack Resources`, ou o `_nuvem.blend` que o modelo do
  Modal gera).
- Fazendas comunitárias gratuitas (trocam tempo de máquina por créditos): exigem conta e instalar um cliente;
  são lentas para prazos curtos e o arquivo fica visível para terceiros, então não servem para material
  confidencial da marca.
- Máquina com GPU alugada por hora (instância na nuvem com Linux + Blender): mesma lógica do item 1.3, só que
  você paga pelo tempo ligado; desligue ao terminar.

Em todos os casos: diga o custo estimado, onde os arquivos vão ficar e espere o SIM.
