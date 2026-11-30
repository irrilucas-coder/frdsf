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
DEFAULT_GOAL = 1.0       # meta de lucro do dia por bot (US$)
DEFAULT_LOSS = 0.5       # perda máxima do dia por bot (US$)
STREAK_PAUSE = 3         # perdas seguidas que disparam a pausa
PAUSE_SECONDS = 30 * 60
PANIC_DROP = -1.2        # queda do BTC (%) em PANIC_WINDOW minutos que pausa novas entradas
PANIC_WINDOW = 5
PANIC_SECONDS = 10 * 60
COMPANY_DAILY_LOSS = 3.0 # perda real somada no dia que para a Diretoria
TZ_OFFSET_HOURS = -3     # horário de Brasília, para virar o dia

# ---------------------------------------------------------------- Radar de moedas
MIN_QUOTE_VOLUME = 10_000_000   # volume mínimo em 24h (US$)
MAX_SPREAD_PCT = 0.15
MIN_AGE_HOURS = 24
NEW_COIN_DAYS = 365             # listada há menos que isso conta como "moeda nova"
MAX_ABS_CHANGE_24H = 40.0       # movimento extremo: bloqueia
N_MAJORS = 14
N_NOVAS = 8
EXCLUDE_BASES = {
    "USDC", "FDUSD", "TUSD", "DAI", "USDP", "BUSD", "EUR", "EURI", "AEUR", "USDE", "XUSD",
    "BFUSD", "USD1", "PAXG", "WBTC", "WBETH", "BNSOL", "TRY", "BRL", "RLUSD", "U", "XAUT",
}
RADAR_REFRESH = 10 * 60

# ---------------------------------------------------------------- Loop e servidor
CYCLE_SECONDS = 15
HOST, PORT = "0.0.0.0", 8080
DATA_DIR = "data"

# ---------------------------------------------------------------- Entrevista de emprego
HIST_DAYS = {"5m": 12, "15m": 30, "1h": 75}   # histórico usado em cada tempo gráfico
HIST_REFRESH = 6 * 3600          # baixa o histórico de novo a cada 6 horas
INTERVIEW_CANDIDATES = 30        # candidatos por vaga
INTERVIEW_SPLIT = 0.7            # 70% treino, 30% prova final
INTERVIEW_MIN_TRADES = 10        # operações mínimas no treino
INTERVIEW_PF = 1.2               # profit factor mínimo no treino
INTERVIEW_TEST_MIN = 3           # operações mínimas na prova final
INTERVIEW_RETRY = 30 * 60        # vaga sem aprovado: tenta de novo depois disso
INTERVIEWS_PER_CYCLE = 2         # entrevistas por ciclo (para o painel não travar)
N_INTERVIEW_COINS = 6            # moedas usadas na entrevista
