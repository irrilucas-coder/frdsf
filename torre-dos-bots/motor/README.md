# Bots & Cia: motor com preços reais da Binance

O motor roda 20 bots que operam **em demo com preços reais** da Binance. Cada entrada e saída usa
o preço real do momento e desconta 0,1% de taxa em cada lado. **Nenhuma ordem é enviada à Binance
nesta fase** e não há chave de API nenhuma no código.

- `main.py`: inicia o motor e o painel (o prédio) em `http://localhost:8080`
- `backtest.py`: testa as estratégias no histórico real da Binance
- `config.py`: todos os números ajustáveis (taxas, regras de promoção, travas, filtros do radar)
- `data/`: estado da empresa e histórico de operações (criado ao rodar, fica fora do Git)

Só precisa de **Python 3.9 ou mais novo**. Não usa nenhuma biblioteca extra.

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

## Backtest

```sh
python backtest.py --dias 14 --dnas 10
```

Testa 10 DNAs aleatórios de cada departamento nos últimos 14 dias de candles reais de 6 moedas
principais, com as mesmas regras e taxas do motor.

**Primeiro resultado (14 dias até 30/11/2026):** com as faixas de DNA iniciais, todos os departamentos
perderam dinheiro (acerto de 38% e profit factor de 0,44 no geral). Os alvos de lucro são pequenos
perto dos 0,2% de taxa por operação. É exatamente para isso que existem os andares de demo e o
backtest: descobrir o que não funciona antes de arriscar dinheiro.

## O que vem depois

1. Melhorar as estratégias até o backtest ficar positivo de forma consistente
   (e testar em períodos diferentes para não "decorar" o passado).
2. Gerência operando na **Testnet** da Binance, com ordens de verdade e dinheiro fictício.
3. Senha no painel, chave de API **sem permissão de saque** e a Diretoria operando na sua conta,
   com os limites que você autorizar.
