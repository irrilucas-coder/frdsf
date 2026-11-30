# Bots & Cia: motor com preços reais da Binance

O motor roda 20 bots que operam **em demo com preços reais** da Binance. Cada entrada e saída usa
o preço real do momento e desconta 0,1% de taxa em cada lado. **Nenhuma ordem é enviada à Binance
nesta fase** e não há chave de API nenhuma no código.

- `main.py`: inicia o motor e o painel em `http://localhost:8080` (prédio 3D; o modo clássico 2D fica em `/classico.html`)
- `backtest.py`: testa a entrevista e as estratégias no histórico real da Binance
- `entrevista.py`: a entrevista de emprego que decide quem é contratado
- `regime.py`: lê o clima do mercado (alta, queda, lateral, agitado)
- `radar.py`: escolhe as moedas principais, novas e meme coins que podem ser operadas
- `config.py`: todos os números ajustáveis (taxas, regras de promoção, travas, filtros do radar)
- `data/`: estado da empresa e histórico de operações (criado ao rodar, fica fora do Git)

Só precisa de **Python 3.9 ou mais novo**. Não usa nenhuma biblioteca extra.

## Rodar numa VPS (recomendado para ficar 24 horas)

1. **Contrate uma VPS** com Ubuntu 22.04 ou 24.04. O mais barato basta: 1 vCPU e 1 GB de RAM
   (cerca de US$4 a US$6 por mês). **Escolha uma região fora dos Estados Unidos**, de preferência
   **São Paulo**: a Binance bloqueia servidores americanos (erro 451). Opções com São Paulo: Vultr,
   DigitalOcean, AWS Lightsail e Oracle Cloud (esta tem um plano gratuito).
2. **Entre na VPS** pelo terminal (no celular, o app Termux ou JuiceSSH serve):
   ```sh
   ssh root@IP_DA_VPS
   ```
3. **Baixe o projeto** (o Git pede seu usuário do GitHub e, como senha, um token de acesso:
   GitHub → Settings → Developer settings → Personal access tokens):
   ```sh
   apt-get update -y && apt-get install -y git
   git clone -b ccr-e70cb5de-kkl6dv https://github.com/irrilucas-coder/frdsf.git /opt/walkerjhol
   ```
4. **Instale e ligue o motor** (ele passa a iniciar sozinho sempre que a VPS ligar):
   ```sh
   bash /opt/walkerjhol/torre-dos-bots/motor/instalar_vps.sh
   ```
5. **Acompanhe:** `journalctl -u walkerjhol -f` mostra o que os bots estão fazendo.

Para atualizar depois: `cd /opt/walkerjhol && git pull && systemctl restart walkerjhol`.

### Ver o painel da VPS

Por segurança, o painel da VPS fica fechado para a internet (só responde dentro da própria VPS).
Para abrir o prédio, use um destes caminhos:

- **Túnel SSH (computador):** `ssh -L 8080:127.0.0.1:8080 root@IP_DA_VPS` e abra
  `http://localhost:8080` no navegador enquanto o SSH estiver aberto.
- **Tailscale (celular e computador, o mais prático):** instale o Tailscale na VPS
  (`curl -fsSL https://tailscale.com/install.sh | sh && tailscale up`) e no seu celular, com a mesma conta.
  Depois, na VPS, troque `--host 127.0.0.1` por `--host 0.0.0.0` em
  `/etc/systemd/system/walkerjhol.service`, rode `systemctl daemon-reload && systemctl restart walkerjhol`
  e abra `http://NOME_DA_VPS_NO_TAILSCALE:8080`. Libere a porta 8080 só para a rede do Tailscale
  (`ufw allow in on tailscale0 to any port 8080` e `ufw enable`), nunca para a internet inteira.

## Rodar no celular Android (Termux)

1. Instale o **F-Droid** (f-droid.org) e, por ele, o **Termux**. A versão do Termux na Play Store está
   desatualizada e não funciona direito.
2. Abra o Termux e rode:
   ```sh
   pkg update && pkg upgrade -y
   pkg install -y python git
   termux-setup-storage
   ```
3. Baixe o projeto. O repositório é privado, então o Git vai pedir seu usuário do GitHub e, como senha,
   um token de acesso (crie em GitHub → Settings → Developer settings → Personal access tokens):
   ```sh
   git clone -b ccr-e70cb5de-kkl6dv https://github.com/irrilucas-coder/frdsf.git
   cd frdsf/torre-dos-bots/motor
   ```
4. Impeça o Android de pausar o Termux e inicie o motor:
   ```sh
   termux-wake-lock
   python main.py
   ```
5. No navegador do próprio celular, abra **http://localhost:8080**.

Para atualizar depois: `cd ~/frdsf && git pull` e rode `python main.py` de novo. O estado da empresa
continua salvo em `data/`.

### Deixar rodando 24 horas

- **Bateria:** em Configurações → Apps → Termux → Bateria, escolha "Sem restrições".
- Deixe o celular **na tomada**, sem capinha e em lugar ventilado. Se o aparelho tiver a opção de
  limitar a carga a 80%, ative.
- Para rodar em segundo plano e guardar o log:
  ```sh
  nohup python main.py > motor.log 2>&1 &
  tail -f motor.log      # ver o que está acontecendo (Ctrl+C sai do tail, o motor continua)
  ```
- **Iniciar sozinho quando o celular ligar:** instale o app **Termux:Boot** pelo F-Droid, abra uma vez
  e crie o arquivo de início:
  ```sh
  mkdir -p ~/.termux/boot
  printf '#!/data/data/com.termux/files/usr/bin/sh\ntermux-wake-lock\ncd ~/frdsf/torre-dos-bots/motor && python main.py > motor.log 2>&1\n' > ~/.termux/boot/bots.sh
  chmod +x ~/.termux/boot/bots.sh
  ```

### Ver o prédio de outro aparelho

- **Na mesma rede Wi-Fi:** descubra o IP do celular com `ip addr show wlan0` (algo como `192.168.0.15`)
  e abra `http://192.168.0.15:8080` no outro aparelho.
- **De qualquer lugar:** instale o app **Tailscale** no celular-servidor e no seu celular principal,
  entre com a mesma conta e use o endereço que o Tailscale mostra, com `:8080` no fim.

Por enquanto o painel não tem senha: qualquer pessoa na sua rede Wi-Fi que abrir o endereço consegue
ver e clicar em "Autorizar". Ainda não há dinheiro real envolvido. Uma senha entra antes da etapa
com dinheiro real.

## Entrevista de emprego

Nenhum bot entra na empresa sem passar na entrevista (`entrevista.py`):

1. Cada vaga recebe **30 candidatos** com DNAs diferentes. Numa vaga de reposição, metade são
   "filhos" de um dos melhores bots da casa.
2. Cada candidato opera no **histórico real** da Binance das moedas do seu departamento
   (12 dias em 5m, 30 dias em 15m, 75 dias em 1h).
3. O histórico é dividido em **treino** (70%) e **prova final** (30%). Para ser contratado, o candidato
   precisa de pelo menos 10 operações, profit factor de 1,2 e lucro no treino, e também precisa ficar
   positivo na prova final, que não entra na escolha. Assim a empresa não contrata quem só decorou o passado.
4. Se ninguém passar, a **vaga fica aberta** e a empresa tenta de novo em 30 minutos. Melhor uma mesa
   vazia do que um bot que perde dinheiro.

Na primeira vez que o motor liga, ele baixa o histórico e entrevista as 20 vagas. Isso leva alguns
minutos. O painel já abre nesse meio tempo.

## Compra e venda

Cada bot nasce de um lado, definido na vaga:

- **Compra (long), ▲ verde:** ganha quando o preço sobe. Opera na conta **Spot**.
- **Venda (short), ▼ vermelho:** ganha quando o preço cai. Na Binance isso só existe em **Futuros**
  (USDⓈ-M). Aqui ela é simulada como Futuros **sem alavancagem (1x, margem isolada)**, com taxa de
  0,05% por lado e o custo de funding (0,01% a cada 8 horas). Os preços usados são os do Spot.

As 20 vagas são 12 de compra e 8 de venda. A estratégia de venda é a mesma da compra aplicada ao
gráfico "de cabeça para baixo": rompimento de topo vira rompimento de fundo, RSI sobrevendido vira
sobrecomprado, tendência de alta vira tendência de queda.

Cada lado só trabalha no clima certo:

| Departamento | Compra trabalha com a moeda em | Venda trabalha com a moeda em |
|---|---|---|
| Tendência | alta | queda |
| Reversão | alta ou lateral | queda ou lateral |
| Rompimento | alta ou lateral | queda ou lateral |
| Caçadores de moedas novas | alta | não vende (moeda nova pode disparar sem aviso) |
| Memes | alta ou lateral | só queda clara (memes dão arrancadas violentas) |

E o BTC manda em todos: com o BTC em queda ninguém compra, com o BTC em alta ninguém vende, e com o
mercado agitado ninguém opera.

**Antes de usar dinheiro real na venda:** confira se a sua conta Binance tem acesso a Futuros. Em
alguns países a Binance limita derivativos, e as regras mudam. Alguns pares de Futuros também têm valor
mínimo de ordem bem acima de $5 (o BTC, por exemplo), o que não cabe num capital de $40; os bots de
venda ficariam com moedas de mínimo menor. Na conta real a venda continua sem alavancagem.

## Meme coins (departamento Memes)

O radar separa as meme coins da Binance (DOGE, PEPE, SHIB, TRUMP, PENGU, PEOPLE, WIF, BONK, FLOKI e
outras da lista em `config.py`) e aprova até 6 com regras próprias: volume acima de US$1,5 milhão em
24h, spread até 0,30% e pelo menos 7 dias de listagem (meme recém-listada é perigosa demais).

O departamento **Memes** faz entradas e saídas rápidas: gráfico de 5 ou 15 minutos, entra no começo
de uma arrancada (rompe a máxima curta com volume forte e RSI rápido comprador) e sai em poucos
candles, com alvo de 1,5% a 4,5%, stop de 1% a 2,5% e breakeven.

**O spread entra como custo** nas entrevistas e no backtest: a compra é feita pelo preço de venda e a
saída a mercado pelo preço de compra. Nas memes de preço minúsculo isso pesa: em 30/11/2026, uma
operação completa em PEPE ou SHIB custava cerca de 0,48% (spread mais taxas), contra 0,22% em DOGE.

## Como os bots aprendem aos poucos

1. **Entrevista:** só entra quem prova resultado no histórico real (treino e prova final).
2. **Reciclagem diária:** todo dia o bot é testado de novo no mercado recente.
3. **Curso de atualização:** na mesma hora, ele testa 8 variações pequenas da própria estratégia.
   Só adota uma se ela ganhar pelo menos 20% mais no treino e não for pior na prova final. Cada
   aprendizado fica registrado no currículo do bot.
4. **Herança:** quando um bot é demitido, metade dos candidatos à vaga são "filhos" dos melhores da casa.
5. **Promoções:** com semanas de resultado ao vivo, os melhores sobem de andar até a Diretoria.

## Clima do mercado

A cada 10 minutos o motor lê o gráfico de 1 hora do BTC e de cada moeda do radar (`regime.py`):

| Clima | Como reconhece | Quem trabalha |
|---|---|---|
| Alta | preço acima da média de 200h, média de 50h acima da de 200h e subindo | todos |
| Lateral | sem direção clara | Reversão e Rompimento (nas moedas em alta ou de lado) |
| Queda | preço abaixo da média de 200h, média de 50h abaixo e caindo | ninguém compra: todos estudam |
| Agitado | volatilidade mais que o dobro do normal | ninguém abre operação |

Se o **BTC** estiver em queda ou agitado, a empresa inteira para de comprar. A entrevista e o backtest
usam a mesma regra, hora a hora, para que um candidato não seja aprovado por operar em momentos em que,
ao vivo, ele estaria proibido.

## Disciplina dos bots

- Cada bot só avalia o mercado quando fecha um candle do seu tempo gráfico, e só entra com sinal.
- **Descanso** depois de cada operação: 3 candles depois de um ganho, 6 depois de uma perda.
- No máximo **4 entradas por bot por dia** e **8 operações abertas** ao mesmo tempo na empresa.
  Quando as mesas estão cheias, quem tem o melhor currículo escolhe primeiro e os outros esperam na fila.
- **Reciclagem diária:** todo dia cada bot é testado de novo no histórico recente. Quem reprovar
  volta a estudar e tenta de novo em 6 horas; 3 reprovações seguidas e ele é desligado.

## Seu capital (dinheiro real)

Configurado em `config.py` para **$40**:

| Trava | Valor com $40 |
|---|---|
| Perda máxima de uma operação (o tamanho da entrada é calculado pelo stop) | $0,20 (0,5%) |
| Perda real máxima no dia: a Diretoria para até amanhã | $0,80 (2%) |
| Perda real máxima na semana: para até a semana seguinte | $2,00 (5%) |
| Piso do capital: tudo para e só volta com a sua autorização | $36,00 (90%) |
| Operações reais abertas ao mesmo tempo | 2 |

Ou seja, **no pior cenário o sistema para sozinho depois de perder $4** e não volta sem você.
Nenhum sistema de trading garante zero perda. Coloque na Binance só um valor que você aguenta perder.

## Estratégias

Todos os departamentos só compram **a favor da tendência** (preço acima de uma média longa) e cada
operação tem stop de lucro, stop loss, **breakeven** (quando o preço sobe o suficiente, o stop vai para
o preço de entrada mais as taxas e a operação não dá mais prejuízo) e saída por tempo.

- **Tendência:** cruzamento de médias com a média lenta subindo.
- **Reversão:** RSI voltando da zona de sobrevenda.
- **Rompimento:** fechamento acima do topo do canal com volume acima da média.
- **Caçadores de moedas novas:** rompimento com volume forte nas moedas novas aprovadas pelo radar.

## Backtest

```sh
python backtest.py              # teste completo da entrevista (7 dias de trabalho)
python backtest.py --aleatorio  # mesma coisa, mas contratando ao acaso, para comparar
```

O teste completo volta 7 dias no tempo, contrata a empresa inteira pela entrevista usando só o
histórico até ali, e depois mede o trabalho dos contratados nos 7 dias seguintes, que nenhum deles viu.

**Resultados em 30/11/2026** (entradas de $8, taxa de 0,1% em cada lado):

| Versão | Contratados | Operações | Resultado em 7 dias |
|---|---|---|---|
| Estratégias novas, sem entrevista | 20 (ao acaso) | 411 | −$1,73 (PF 0,89) |
| Com entrevista, sem filtro de clima | 2 | 11 | +$0,60 (PF 2,55) |
| Com entrevista e filtro de clima | 1 | 17 | −$0,42 (PF 0,31) |

Com o departamento Memes incluído e o spread cobrado, o mesmo teste não contratou ninguém. Num
diagnóstico com 40 estratégias de memes aleatórias, **sem** o filtro de clima nenhuma deu lucro (perda
média de $4,68 por estratégia); **com** o filtro, a perda média caiu para $0,59 e 4 de 40 ficaram
positivas, mas nenhuma forte o bastante para passar na entrevista.

Nos 75 dias anteriores, o BTC passou **54% do tempo em queda** (de $75,9 mil para $60,2 mil) e só 13%
em alta. Estratégias que só compram, como é obrigatório no Spot, quase não têm boas chances nesse
mercado, e as amostras acima são pequenas demais para concluir que o sistema dá lucro. Ao vivo, a
empresa abriu com as 20 vagas e, nas primeiras rodadas, ninguém passou na entrevista: ela prefere
ficar vazia a operar perdendo.

## O que vem depois

1. Deixar o motor rodando no celular por algumas semanas e acompanhar se os contratados
   continuam positivos ao vivo.
2. Gerência operando na **Testnet** da Binance, com ordens de verdade e dinheiro fictício.
3. Senha no painel, chave de API **sem permissão de saque** e a Diretoria operando na sua conta,
   com os limites que você autorizar.
