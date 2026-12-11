"""Configurações do motor da Bots & Cia.

Tudo que você talvez queira ajustar fica aqui.
"""

# ---------------------------------------------------------------- Binance
# Endereços tentados em ordem. O data-api só serve dados públicos de mercado,
# que é tudo o que o motor usa nesta fase (nenhuma ordem é enviada).
BASES = [
    "https://data-api.binance.vision",
    "https://api.binance.com",
]
QUOTE = "USDT"

# ---------------------------------------------------------------- Empresa
N_BOTS = 20
FEE = 0.001            # taxa por lado (0,1%). Com BNB cai para 0,075%.
SLIPPAGE = 0.0002      # derrapagem extra no stop loss e na saída a mercado
ENTRY_MIN, ENTRY_MAX = 6.0, 10.0   # valor de cada entrada em demo (US$)

FLOORS = [
    # (rótulo, cargo, modo)
    ("T",  "Estagiário",   "demo"),
    ("1º", "Analista Jr.", "demo"),
    ("2º", "Analista",     "demo"),
    ("3º", "Analista Sr.", "demo"),
    ("4º", "Especialista", "demo"),
    ("5º", "Sênior",       "demo"),
    ("6º", "Gerente",      "testnet"),
    ("7º", "Diretoria",    "real"),
]
TOP = len(FLOORS) - 1
TESTNET_FLOOR = 6

# Requisito para subir do andar f para f+1: mínimo de operações no andar,
# acerto e profit factor nas últimas 20 operações.
REQ = [
    {"min": 8,  "wr": 0.50, "pf": 1.0},
    {"min": 10, "wr": 0.52, "pf": 1.1},
    {"min": 12, "wr": 0.55, "pf": 1.2},
    {"min": 15, "wr": 0.57, "pf": 1.3},
    {"min": 20, "wr": 0.60, "pf": 1.4},
    {"min": 25, "wr": 0.63, "pf": 1.6},
    {"min": 30, "wr": 0.68, "pf": 1.9},
]
DEMOTE_LAST, DEMOTE_PF, DEMOTE_MIN = 10, 0.75, 6
FIRE_MIN_TRADES, FIRE_PF, FIRE_PNL = 14, 0.6, -0.9

# ---------------------------------------------------------------- Proteção (Gerência e Diretoria)
DEFAULT_GOAL = 0.6       # meta de lucro do dia por bot (US$)
DEFAULT_LOSS = 0.3       # perda máxima do dia por bot (US$)
STREAK_PAUSE = 3         # perdas seguidas que disparam a pausa
PAUSE_SECONDS = 30 * 60
PANIC_DROP = -1.2        # queda do BTC (%) em PANIC_WINDOW minutos que pausa novas entradas
PANIC_WINDOW = 5
PANIC_SECONDS = 10 * 60
TZ_OFFSET_HOURS = -3     # horário de Brasília, para virar o dia

# ---------------------------------------------------------------- Radar de moedas
MIN_QUOTE_VOLUME = 5_000_000    # volume mínimo em 24h (US$)
MAX_SPREAD_PCT = 0.15
MIN_AGE_HOURS = 24
NEW_COIN_DAYS = 365             # listada há menos que isso conta como "moeda nova"
MAX_ABS_CHANGE_24H = 40.0       # movimento extremo: bloqueia
N_MAJORS = 40
N_NOVAS = 20
EXCLUDE_BASES = {
    "USDC", "FDUSD", "TUSD", "DAI", "USDP", "BUSD", "EUR", "EURI", "AEUR", "USDE", "XUSD",
    "BFUSD", "USD1", "PAXG", "WBTC", "WBETH", "BNSOL", "TRY", "BRL", "RLUSD", "U", "XAUT",
}
RADAR_REFRESH = 10 * 60

# ---------------------------------------------------------------- Loop e servidor
CYCLE_SECONDS = 4
HOST, PORT = "0.0.0.0", 8080
DATA_DIR = "data"

# ---------------------------------------------------------------- Entrevista de emprego
HIST_DAYS = {"10s": 0.5, "1m": 2, "3m": 6, "5m": 14, "15m": 45, "1h": 120}  # histórico usado em cada tempo gráfico
HIST_REFRESH = 6 * 3600          # baixa o histórico de novo a cada 6 horas
INTERVIEW_CANDIDATES = 30        # candidatos por vaga
INTERVIEW_SPLIT = 0.7            # 70% treino, 30% prova final
INTERVIEW_MIN_TRADES = 8         # operações mínimas no treino
INTERVIEW_PF = 1.2               # profit factor mínimo no treino
INTERVIEW_TEST_MIN = 3           # operações mínimas na prova final
INTERVIEW_RETRY = 30 * 60        # vaga sem aprovado: tenta de novo depois disso
INTERVIEWS_PER_CYCLE = 2         # entrevistas por ciclo (para o painel não travar)
N_INTERVIEW_COINS = 6            # moedas usadas na entrevista

# ---------------------------------------------------------------- Seu capital (dinheiro real)
CAPITAL = 40.0                  # quanto você vai colocar na Binance (US$)
RISK_PER_TRADE_PCT = 0.5        # perda máxima de UMA operação: 0,5% do capital ($0,20 com $40)
DAILY_LOSS_PCT = 2.0            # a empresa para o dinheiro real no dia se perder 2% ($0,80)
WEEKLY_LOSS_PCT = 5.0           # ... e na semana se perder 5% ($2,00)
FLOOR_PCT = 90.0                # se o capital cair abaixo de 90% ($36), tudo para e espera você
MAX_OPEN_REAL = 2               # no máximo 2 operações reais ao mesmo tempo
MIN_ORDER = 6.0                 # menor entrada (a Binance exige cerca de $5)

# ---------------------------------------------------------------- Disciplina dos bots
MAX_OPEN_DEMO = 120             # operações abertas ao mesmo tempo em demo e estágio
REST_CANDLES = 3                # descanso depois de uma operação (em candles do tempo gráfico do bot)
REST_CANDLES_LOSS = 6           # descanso maior depois de uma perda
MAX_TRADES_DAY = 4              # entradas por bot por dia
REVIEW_EVERY = 20 * 60          # formados voltam a estudar a cada 20 minutos (entre as operações)
REVIEW_RETRY = 6 * 3600         # quem reprovar tenta de novo depois disso
REVIEW_MAX_FAILS = 3            # reprovou 3 vezes seguidas: é desligado e a vaga vai para entrevista

# ---------------------------------------------------------------- Meme coins
MEME_BASES = {
    "1000PEPE", "1000SHIB", "1000BONK", "1000FLOKI", "1000SATS", "1000CAT", "1000RATS", "1000CHEEMS", "1MBABYDOGE",
    "FARTCOIN", "PNUT", "MOODENG", "GOAT", "POPCAT", "BRETT", "SPX", "MEW", "NEIRO", "DOGS", "TRUMP", "MELANIA",
    "PENGU", "AI16Z", "CHILLGUY", "HIPPO", "VINE", "MOG", "BABYDOGE", "PUMP", "WIF", "BOME", "MEME", "TURBO",
    "DOGE", "SHIB", "PEPE", "FLOKI", "BONK", "WIF", "BOME", "NEIRO", "TURBO", "PEOPLE", "MEME", "PNUT",
    "DOGS", "1000SATS", "1MBABYDOGE", "ACT", "PENGU", "TRUMP", "MUBARAK", "TST", "BROCCOLI714",
    "1000CHEEMS", "BANANAS31", "MOODENG", "GOAT", "POPCAT", "BRETT", "SPX", "FARTCOIN", "MEW",
}
N_MEMES = 25
MEME_MIN_VOLUME = 1_000_000     # memes: volume mínimo menor
MEME_MAX_SPREAD = 0.30          # spread máximo aceito para memes (%)
MEME_MIN_AGE_DAYS = 7           # meme recém-listada é perigosa demais: espera 7 dias

# ---------------------------------------------------------------- Aprendizado contínuo
LEARN_TRIES = 8                 # variações testadas no "curso de atualização" de cada bot
LEARN_GAIN = 1.2                # só adota a variação se ela for 20% melhor no treino...
                                # ...e não pior na prova final

# ---------------------------------------------------------------- Venda (short, em Futuros)
# Na conta Spot só dá para ganhar comprando. Para ganhar na queda, a venda usa Futuros USDⓈ-M
# sem alavancagem (1x, margem isolada). Nesta fase é tudo simulado com os preços do Spot.
SHORT_FEE = 0.0005              # taxa de Futuros por lado (0,05%)
FUNDING_8H = 0.0001             # custo médio de manter a posição aberta (0,01% a cada 8 horas)

# ---------------------------------------------------------------- Centro de treinamento
# Os bots são permanentes: ninguém é demitido, quem vai mal volta a estudar.
TRAIN_MUTATIONS = 7             # variações da própria estratégia testadas em cada sessão
TRAIN_FRESH = 3                 # ideias novas por sessão enquanto o bot ainda não se formou
TRAIN_EVERY = 0                 # estudo contínuo: um bot atrás do outro, 24 horas por dia
TRAIN_PER_CYCLE = 3             # sessões por ciclo do motor
TRAIN_COINS = 6                 # moedas analisadas em cada sessão (sorteadas, para conhecer o mercado todo)
MAX_ESPEC = 4                   # moedas na especialidade de cada bot

# ---------------- Treinamento intensivo (só demo; o dinheiro real segue as regras rígidas acima)
ESTAGIO = True                  # bots ainda em formação também operam em demo (estágio prático)
MAX_TRADES_DAY_DEMO = 100000    # sem limite de entradas por dia em demo (robô não cansa)
REST_CANDLES_DEMO = 0           # sem descanso em demo
REST_CANDLES_LOSS_DEMO = 0

# ---------------- Carteira demo (funciona como uma conta real, mas com dinheiro de mentira)
DEMO_SALDO = 200.0              # saldo inicial da carteira demo em US$ (treino com mais operações ao mesmo tempo)
DEMO_RISCO_PCT = 0.5            # cada entrada arrisca no máximo 0,5% do saldo se bater o stop
DEMO_MAX_ENTRADA_PCT = 1.5      # cada entrada usa no máximo 1,5% do saldo (cerca de US$ 3): cabem ~65 operações juntas

# ---------------- Operações no formato de Futuros (long e short, para todos os bots)
FEE_FUT = 0.0005                # taxa de Futuros por lado (0,05%), usada em todas as operações
NOTICIAS_A_CADA = 5 * 60        # notícias do mercado na TV a cada 5 minutos

# ---------------- Operar e aprender ao vivo
TODAS_MOEDAS_DEPTO = True       # formados analisam todas as moedas do departamento (especialidade primeiro)
MAX_MOEDAS_BOT = 30             # limite de moedas analisadas por bot a cada candle
APRENDE_MIN_OPS = 5             # operações ao vivo numa moeda para o bot tirar conclusão sobre ela

# ---------------- Banca demo: reinício automático só se zerar
DEMO_ZERA_ABAIXO = 10.0         # se o saldo cair abaixo disso (US$), a banca demo reinicia com o saldo inicial

# ---------------- Todos analisam a cada 1 minuto
TF_FIXO = "1m"                  # todos os bots trabalham em velas de 1 minuto (None = cada um escolhe)

# ---------------- Várias operações por bot (demo e estágio), sempre em futuros (long e short)
OPS_POR_BOT = 2                 # uma operação por bot: entrou, saiu, entra de novo (sem acumular)
MAX_POR_MOEDA_LADO = 3          # no máximo 3 operações no mesmo lado da mesma moeda, somando todos os bots
DEMO_MIN_ORDER = 1.5            # menor entrada em demo (margem, como nos futuros)

# ---------------- Sempre operando: quem está sem operação e sem sinal da estratégia entra pela leitura do gráfico de 1 minuto
LEITURA_RAPIDA = False          # desligado: cada bot entra só pela própria estratégia
LEITURA_RAPIDA_NOTA = 30       # nota mínima da leitura (de 0 a 100) a favor da operação

# ---------------- Moeda única: todos os bots operam e estudam só esta moeda (None = cada um escolhe as suas)
MOEDA_UNICA = None              # (substituído por MOEDAS)

# ---------------- Futuros com alavancagem na demo: cada entrada usa US$ 5 de margem com 20x (= US$ 100 de posição)
DEMO_MARGEM = 5.0
DEMO_ALAVANCAGEM = 20

# ---------------- Só fecha no lucro (demo e estágio): encerra assim que o lucro líquido chega ao mínimo
SO_LUCRO = False                # (protocolo Master Chef: stop técnico; operações antigas seguem a regra antiga)
LUCRO_MIN_USD = 0.50            # lucro mínimo por operação, já descontadas as taxas (US$)

# ---------------- Sobe e desce pelo resultado ao vivo (demo): quem lucra sobe de andar, quem perde desce
SOBE_PELO_LUCRO = True
SOBE_LUCRO = 2.0                # lucro (fechadas + em aberto) para subir um andar / se formar no estágio (US$)
SOBE_MIN_OPS = 5                # mínimo de operações no andar antes de subir
DESCE_PERDA = 3.0               # perda (fechadas + em aberto) que faz descer um andar (US$)

# ---------------- Relatório no celular (app gratuito ntfy): resumo de hora em hora e avisos importantes
RELATORIO_LIGADO = True
RELATORIO_A_CADA = 1800         # segundos entre um relatório e outro (30 min)

# ---------------- Proteções da estratégia (demo)
FILTRO_CURTO = True             # só compra se o gráfico de 5 min não estiver em queda; só vende se não estiver em alta
MOVIMENTO_FORTE = 1.2           # BTC subiu mais que 1,2% na última hora: ninguém vende (e caiu 1,2%: ninguém compra)
MAX_POR_LADO = 30               # no máximo 30 operações abertas no mesmo lado (compra ou venda), somando as 4 moedas
FREIO_PERDA_LADO = 15.0         # perda em aberto de um lado NUMA MOEDA passou de US$ 15: ninguém abre mais nesse lado dessa moeda
LUCRO_DECAI = [(1800, 0.25), (5400, 0.05)]  # operação parada: depois de 30 min aceita US$ 0,25; depois de 90 min, US$ 0,05 (sempre lucro)

# ---------------- Entradas pontuais: análise completa + uma entrada por vez na empresa
RITMO = True
ENTRADA_A_CADA = 15             # segundos entre uma entrada e outra na empresa (4 moedas: mais ritmo)
NOTA_MIN = 56                   # nota mínima da análise (0 a 100) para entrar

# ---------------- 4 moedas: BTC + 3 memecoins (todos os bots operam e estudam só estas)
MOEDAS = ["BTCUSDT", "DOGEUSDT", "WIFUSDT", "TRUMPUSDT"]  # PEPE saiu: no Spot o preço baixo dá spread de 0,28% (1 degrau de preço)
ALAV_MEME = 10                  # memes mexem muito mais: 10x (liquida só se andar ~10% contra); BTC continua 20x
MAX_POR_MOEDA_LADO = 2          # no máximo 2 operações abertas no mesmo lado da mesma moeda (ninguém entra igual)
NOTA_ANALISE_PURA = 65          # sem sinal da estratégia, só entra se a análise completa der 70 ou mais

# ---------------- Arbitragem de funding (demo): compra à vista + venda nos futuros, recebe o funding
FUNDING_LIGADO = True
FUNDING_CAPITAL = 100.0         # capital demo separado (não mexe na banca dos robôs)
FUNDING_ENTRA_ANUAL = 15.0      # só entra se o funding anualizado passar de 15%
FUNDING_ALERTA_ANUAL = 40.0     # avisa no celular quando alguma moeda passar de 40% ao ano

# ---------------- Protocolo Master Chef: comitê de 5 papéis antes de cada entrada
COMITE = True
COMITE_TOP = 8                  # avalia as 5 melhores oportunidades do ciclo (da melhor para a pior)
HOLD_MAX = 30 * 60             # operação do comitê fica no máximo 3 h (se não bateu stop nem alvo, sai)
MODO_APRENDIZADO = True         # demo: entra mesmo com Contra/Risco contra para ter movimento e aprender; só travas físicas bloqueiam

# ---------------- Relatório diário no GitHub (para a análise automática das 6h30)
GITHUB_REPO = "irrilucas-coder/frdsf"
GITHUB_RAMO_RELATORIOS = "relatorios"
RELATORIO_DIARIO_HORA = (6, 15)  # hora do servidor (Brasília)

# ---------------- Mais movimento e corte dos piores
APROVA_POR_CICLO = 3            # o comitê pode aprovar até 2 entradas por ciclo
CORTE_A_CADA = 3 * 3600         # a cada 3 h, sai quem está no prejuízo nas últimas 24 h
CORTE_MAX = 4                   # no máximo 4 por vez
CORTE_MIN_OPS = 5               # só avalia quem tem pelo menos 5 operações nas 24 h
MIN_BOTS = 20                   # nunca fica com menos de 20 bots
TOP_DUAS_OPS = 5                # os 5 que mais lucram podem ter 2 operações abertas

# ---------------- Fonte dos preços: MEXC (a Binance fica só de reserva se a MEXC falhar)
FONTE = "mexc"

# ---------------- Escalação: só os melhores operam (entre 10 e 20, normalmente ~15)
ESCALA_A_CADA = 30 * 60         # refaz a escalação a cada 30 min
ESCALA_MIN = 10
ESCALA_MAX = 20

# ---------------- Demo livre: cada agente escolhe a alavancagem e aprende com o resultado (a banca pode estourar)
ALAVANCAGENS = [10, 20, 50]
DEMO_LIVRE = True               # sem limite de 2% por operação, sem limite de exposição e sem freio de drawdown
SEM_REPETIR_SEG = 600           # depois de uma entrada numa moeda/lado, ninguém repete a mesma por 10 min

# ---------------- Estratégia invertida: onde a estratégia manda comprar, vende (e vice-versa). False desliga.
INVERTER = False

# ---------------- Sempre a favor da tendência (vale em qualquer modo, inclusive no aprendizado)
SO_TENDENCIA = True             # compra só com tendência de alta (15m/1h/4h), vende só com tendência de queda; sem direção, não opera
