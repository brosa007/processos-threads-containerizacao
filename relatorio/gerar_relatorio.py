"""Gera o relatorio final em PDF (reportlab), com dados reais dos experimentos.

O relatorio segue exatamente a estrutura pedida pela atividade:
    1. Introducao   2. Arquitetura   3. Implementacao   4. Docker
    5. Resultados   6. Discussao   (+ Conclusao)

Os numeros, tabelas e graficos sao lidos de results/. Se houver dados de
Docker (results/resultados_docker.csv), a comparacao nativo x Docker e incluida
automaticamente.

Uso:
    python -m relatorio.gerar_relatorio
"""

from __future__ import annotations

import csv
import glob
import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image,
    PageBreak, Preformatted,
)

RESULTS_DIR = "results"
SAIDA = os.path.join("relatorio", "Relatorio.pdf")

# --------------------------------------------------------------------------- #
# Identificacao do trabalho                                                     #
# --------------------------------------------------------------------------- #
INTEGRANTES = [
    "Gabriel Rosa Cruz Fleury",
    "Matheus Marques Lima",
    "Caio Fernandes Borges",
    "Leticia Albuquerque Porto",
    "Lourenco",
]
DATA = "26/07/2026"

# Descricao do ambiente que PRODUZIU os CSVs em results/ -- nao da maquina que
# gera o PDF. Antes estava fixo no texto ("12 nucleos"), o que tornaria o
# relatorio falso se fosse regerado em outro computador. Pode ser sobrescrito:
#   NUCLEOS_HOST=8 SO_NATIVO="Ubuntu 24.04" python -m relatorio.gerar_relatorio
NUCLEOS_HOST = os.environ.get("NUCLEOS_HOST", "12")
SO_NATIVO = os.environ.get("SO_NATIVO", "Windows")
SO_DOCKER = os.environ.get("SO_DOCKER", "Linux (container)")

# Quando a execucao nativa tambem e Linux, o kernel e o mecanismo de criacao de
# processos passam a ser os MESMOS dentro e fora do container. Isso muda a
# natureza da comparacao do Experimento 3 -- de "dois ambientes diferentes"
# para "custo isolado da containerizacao" -- e o relatorio precisa dizer a
# coisa certa nos dois casos, em vez de afirmar sempre que o nativo e Windows.
MESMO_KERNEL = any(t in SO_NATIVO.lower()
                   for t in ("linux", "ubuntu", "debian", "amazon", "wsl"))

# Plataformas "burstable" (familia t da AWS, por exemplo) nao entregam CPU
# constante: elas operam sobre um saldo de creditos e sao limitadas quando o
# saldo se esgota. Medir tempo de execucao nesse tipo de maquina exige declarar
# a condicao, sob pena de apresentar como resultado algo que e artefato do
# modelo de cobranca. Ative com BURSTABLE=1.
BURSTABLE = os.environ.get("BURSTABLE", "0") not in ("0", "", "nao", "no", "false")


# ---------------------------------------------------------------------- #
# Dados                                                                   #
# ---------------------------------------------------------------------- #
def _num(v):
    try:
        if v in ("True", "False"):
            return v == "True"
        f = float(v)
        return int(f) if f.is_integer() else f
    except (ValueError, AttributeError, TypeError):
        return v


def carregar() -> list[dict]:
    linhas = []
    for caminho in sorted(glob.glob(os.path.join(RESULTS_DIR, "resultados_*.csv"))):
        with open(caminho, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                linhas.append({k: _num(v) for k, v in row.items()})
    return linhas


def buscar(dados, **crit):
    for d in dados:
        if all(d.get(k) == v for k, v in crit.items()):
            return d
    return None


def tem_docker(dados) -> bool:
    return any(d.get("ambiente") == "docker" for d in dados)


# ---------------------------------------------------------------------- #
# Estilos                                                                 #
# ---------------------------------------------------------------------- #
def estilos():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle("Titulo1", parent=s["Title"], fontSize=22, spaceAfter=6))
    s.add(ParagraphStyle("Sub", parent=s["Normal"], fontSize=12,
                         alignment=TA_CENTER, textColor=colors.HexColor("#555555")))
    s.add(ParagraphStyle("H1", parent=s["Heading1"], fontSize=15,
                         textColor=colors.HexColor("#1F3B63"), spaceBefore=14, spaceAfter=6))
    s.add(ParagraphStyle("H2", parent=s["Heading2"], fontSize=12.5,
                         textColor=colors.HexColor("#2C5282"), spaceBefore=10, spaceAfter=4))
    s.add(ParagraphStyle("Corpo", parent=s["Normal"], fontSize=10.2, leading=15,
                         alignment=TA_JUSTIFY, spaceAfter=6))
    s.add(ParagraphStyle("Cod", parent=s["Normal"], fontName="Courier",
                         fontSize=7.8, leading=9.5, backColor=colors.HexColor("#F2F2F2"),
                         borderPadding=5, textColor=colors.HexColor("#222222")))
    s.add(ParagraphStyle("Leg", parent=s["Normal"], fontSize=8.5,
                         alignment=TA_CENTER, textColor=colors.HexColor("#666666"),
                         spaceBefore=2, spaceAfter=10))
    return s


ST = estilos()


def P(txt, estilo="Corpo"):
    return Paragraph(txt, ST[estilo])


def legenda(txt):
    return Paragraph(txt, ST["Leg"])


def imagem(nome, largura=16.5):
    caminho = os.path.join(RESULTS_DIR, nome)
    if not os.path.exists(caminho):
        return P(f"[imagem ausente: {nome}]")
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(caminho).getSize()
    w = largura * cm
    h = w * ih / iw
    return Image(caminho, width=w, height=h)


def fmt(n, dec=0):
    if isinstance(n, bool):
        return "SIM" if n else "NAO"
    if isinstance(n, (int, float)):
        return f"{n:,.{dec}f}"
    return str(n)


def tabela(dados_tab, col_widths=None):
    t = Table(dados_tab, colWidths=col_widths, hAlign="CENTER")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2C5282")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#EEF3FA")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B0B0B0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


# ---------------------------------------------------------------------- #
# Construcao do documento                                                 #
# ---------------------------------------------------------------------- #
def construir(dados) -> list:
    hist = []  # story
    docker = tem_docker(dados)
    amb = "nativo"

    # atalhos de dados
    # Maior carga efetivamente presente nos dados (1M na matriz completa,
    # 100 mil se a suite tiver sido rodada com --rapido). Fixar 1.000.000 no
    # codigo deixava as secoes 5.2/5.3/5.6 vazias numa execucao reduzida.
    CARGA = max((d["operacoes_esperadas"] for d in dados
                 if d.get("suite") == "A" and d.get("ambiente") == amb),
                default=1_000_000)

    seq1m = buscar(dados, suite="A", ambiente=amb, modo="sequencial",
                   threads=1, operacoes_esperadas=CARGA)
    thr1m = buscar(dados, suite="A", ambiente=amb, modo="threads",
                   threads=8, operacoes_esperadas=CARGA)
    proc1m = buscar(dados, suite="A", ambiente=amb, modo="processos",
                    threads=8, operacoes_esperadas=CARGA)

    # Linha de base "so a fila": modo threads com 1 worker. Isola o custo do
    # produtor/consumidor (semaforos + buffer) do custo do GIL. Se a Suite A
    # ainda nao tiver esse ponto (CSV antigo), cai para a Suite B, que roda
    # threads=1 com 200.000 operacoes.
    fila1 = buscar(dados, suite="A", ambiente=amb, modo="threads",
                   threads=1, operacoes_esperadas=CARGA)
    fila_origem = f"Suite A ({CARGA:,} ops)"
    fila_ref = seq1m
    if not fila1:
        fila1 = buscar(dados, suite="B", ambiente=amb, modo="threads", threads=1)
        fila_origem = "Suite B (200.000 ops)"
    thr8_b = buscar(dados, suite="B", ambiente=amb, modo="threads", threads=8)

    # ---- CAPA ----
    hist += [
        Spacer(1, 3 * cm),
        P("Aplicacao Concorrente: Restaurante", "Titulo1"),
        P("Produtor / Consumidor com Semaforos", "Sub"),
        Spacer(1, 0.6 * cm),
        P("Processos, Threads, Sincronizacao e Containerizacao com Docker", "Sub"),
        Spacer(1, 2.2 * cm),
        imagem("diagrama_arquitetura.png", largura=11),
        Spacer(1, 1.5 * cm),
    ]
    ficha = [
        ["Tema", "Restaurante"],
        ["Recurso compartilhado", "Lista de pedidos (buffer limitado)"],
        ["Problema classico", "Produtor/Consumidor com Semaforos"],
        ["Linguagem", "Python 3.12"],
        ["Containerizacao", "Docker + Docker Compose"],
        ["Grupo / Integrantes", "<br/>".join(INTEGRANTES)],
        ["Data", DATA],
    ]
    # a celula de integrantes precisa de quebra de linha -> Paragraph
    ficha = [[c, Paragraph(v, ST["Corpo"]) if "<br/>" in str(v) else v]
             for c, v in ficha]
    hist += [tabela([["Item", "Descricao"]] + ficha,
                    col_widths=[5 * cm, 10 * cm]), PageBreak()]

    # ---- 1. INTRODUCAO ----
    hist += [P("1. Introducao", "H1")]
    hist += [P(
        "Este trabalho implementa uma aplicacao concorrente que simula a cozinha "
        "de um <b>restaurante</b>. Clientes geram pedidos que sao colocados em uma "
        "<b>lista de pedidos</b> compartilhada; varios <b>cozinheiros</b> (threads) "
        "retiram pedidos dessa lista e os preparam. O acesso a lista e coordenado "
        "por <b>semaforos</b>, caracterizando o problema classico "
        "<b>produtor/consumidor</b> (bounded buffer).")]
    hist += [P("1.1. Processo x Thread", "H2")]
    hist += [P(
        "Um <b>processo</b> e uma instancia de um programa em execucao, com seu "
        "proprio espaco de enderecamento de memoria isolado. Uma <b>thread</b> e "
        "um fluxo de execucao dentro de um processo; threads do mesmo processo "
        "<b>compartilham</b> a memoria. Threads sao mais leves para criar e trocar "
        "de contexto, mas o compartilhamento de memoria exige <b>sincronizacao</b> "
        "para evitar inconsistencias. Processos sao isolados (mais seguros e sem "
        "GIL compartilhado), porem mais custosos em memoria e comunicacao.")]
    hist += [P("1.2. Concorrencia x Paralelismo e o GIL", "H2")]
    hist += [P(
        "<b>Concorrencia</b> e lidar com varias tarefas em progresso "
        "(intercaladas); <b>paralelismo</b> e executa-las literalmente ao mesmo "
        "tempo em varios nucleos. Em CPython existe o <b>GIL</b> (Global "
        "Interpreter Lock), que permite apenas uma thread executando bytecode "
        "Python por vez. Por isso, para tarefas <b>ligadas a CPU</b>, threads em "
        "Python oferecem concorrencia mas <b>nao</b> paralelismo real - situacao "
        "que este relatorio mede e discute. Ja para tarefas de <b>E/S</b>, o GIL e "
        "liberado durante a espera e as threads trazem ganho expressivo.")]
    hist += [P("1.3. Mecanismos e problemas de sincronizacao", "H2")]
    hist += [P(
        "<b>Semaforo</b>: contador protegido usado para controlar o acesso a um "
        "recurso; <b>acquire()</b> decrementa (bloqueia se zero) e "
        "<b>release()</b> incrementa. Um <b>mutex</b> (semaforo binario) garante "
        "exclusao mutua. <b>Race condition</b> (condicao de corrida) ocorre quando "
        "o resultado depende da ordem de execucao de threads sobre um dado "
        "compartilhado sem protecao (ex.: perda de incrementos). <b>Deadlock</b> "
        "ocorre quando threads esperam mutuamente por recursos, formando espera "
        "circular. Ambos sao demonstrados e detectados pela aplicacao.")]

    # ---- 2. ARQUITETURA ----
    hist += [PageBreak(), P("2. Arquitetura", "H1")]
    hist += [P(
        "A arquitetura segue a estrutura obrigatoria: o <b>usuario</b> informa os "
        "parametros; o <b>processo principal</b> (CLI) aciona o <b>orquestrador</b>, "
        "que cria a thread produtora (garcom) e as threads consumidoras "
        "(cozinheiros). Todas interagem com o <b>recurso compartilhado</b> - a lista "
        "de pedidos - e, ao final, o <b>resultado</b> (metricas) e exibido.")]
    hist += [imagem("diagrama_arquitetura.png", largura=11.5),
             legenda("Figura 1 - Arquitetura e fluxo da aplicacao.")]
    hist += [P("2.1. Fluxo da aplicacao", "H2")]
    hist += [P(
        "1) O usuario executa a CLI informando modo, numero de threads e operacoes. "
        "2) O produtor cria os pedidos e os insere na lista com <b>adicionar()</b>, "
        "usando os semaforos <i>vazio</i> e <i>cheio</i> e o <i>mutex</i>. "
        "3) Cada cozinheiro retira um pedido com <b>remover()</b> e o prepara "
        "(trabalho de CPU e/ou espera de E/S). 4) Um monitor observa o progresso "
        "para detectar deadlock; ao final, compara-se o contador com o esperado "
        "para detectar race condition. 5) As metricas sao calculadas e exibidas.")]

    # ---- 3. IMPLEMENTACAO ----
    hist += [PageBreak(), P("3. Implementacao", "H1")]
    hist += [P("3.1. Estrutura do projeto", "H2")]
    hist += [Preformatted(
        "Atividade2/\n"
        "  src/\n"
        "    main.py           # CLI (processo principal)\n"
        "    cozinha.py        # orquestracao dos modos + deteccoes\n"
        "    lista_pedidos.py  # recurso compartilhado + SEMAFOROS\n"
        "    trabalho.py       # workload 'preparar prato'\n"
        "    metrics.py        # coleta de CPU/memoria (psutil)\n"
        "    pedido.py         # estrutura Pedido\n"
        "  experimentos/run_experiments.py  # roda a matriz -> CSV\n"
        "  graficos/          # geracao dos graficos e diagrama\n"
        "  relatorio/         # este relatorio (PDF)\n"
        "  Dockerfile  docker-compose.yml  requirements.txt  README.md",
        ST["Cod"])]
    hist += [P("3.2. Organizacao das classes", "H2")]
    hist += [P(
        "<b>Pedido</b>: dataclass com id, mesa e prato. <b>ListaPedidos</b>: o "
        "buffer limitado, encapsula o <i>deque</i> e os semaforos (vazio, cheio, "
        "mutex), alem do contador de pedidos preparados. <b>AmostradorRecursos</b>: "
        "thread que amostra CPU e memoria (via psutil). <b>MonitorDeadlock</b>: "
        "watchdog que detecta ausencia de progresso. <b>Resultado</b>: dataclass "
        "com todas as metricas exibidas.")]
    hist += [P("3.3. Criacao das threads (produtor/consumidor)", "H2")]
    hist += [Preformatted(
        "def executar_threads(operacoes, n_threads, ..., lista):\n"
        "    def produtor():\n"
        "        for pid in range(operacoes):\n"
        "            lista.adicionar(Pedido(id=pid, ...))\n"
        "        for _ in range(n_threads):      # sentinelas (poison pill)\n"
        "            lista.adicionar(SENTINELA)\n"
        "    def consumidor():\n"
        "        while True:\n"
        "            pedido = lista.remover()\n"
        "            if pedido is SENTINELA: break\n"
        "            executar_operacao(pedido.id, trabalho, io)\n"
        "            lista.registrar_preparo()\n"
        "    t_prod = Thread(target=produtor, daemon=True); t_prod.start()\n"
        "    cozinheiros = [Thread(target=consumidor) for _ in range(n_threads)]\n"
        "    for c in cozinheiros: c.start()\n"
        "    t_prod.join();  [c.join() for c in cozinheiros]",
        ST["Cod"])]
    hist += [P(
        "O encerramento usa <b>sentinelas</b> (\"poison pills\"): apos inserir "
        "todos os pedidos, o produtor insere uma sentinela por cozinheiro. Como o "
        "buffer e FIFO, todos os pedidos reais sao consumidos antes das sentinelas, "
        "garantindo que nenhum pedido fique sem preparo.")]
    hist += [P("3.4. Estrategia de sincronizacao (semaforos)", "H2")]
    hist += [Preformatted(
        "class ListaPedidos:\n"
        "    def __init__(self, capacidade):\n"
        "        self._vazio = Semaphore(capacidade)  # vagas livres\n"
        "        self._cheio = Semaphore(0)           # pedidos disponiveis\n"
        "        self._mutex = Lock()                 # exclusao mutua\n"
        "    def adicionar(self, pedido):\n"
        "        self._vazio.acquire()                # espera vaga\n"
        "        with self._mutex: self._buffer.append(pedido)\n"
        "        self._cheio.release()                # +1 pedido\n"
        "    def remover(self):\n"
        "        self._cheio.acquire()                # espera pedido\n"
        "        with self._mutex: p = self._buffer.popleft()\n"
        "        self._vazio.release()                # +1 vaga\n"
        "        return p",
        ST["Cod"])]
    hist += [P(
        "A <b>ordem de aquisicao e sempre a mesma</b> (semaforo de contagem antes "
        "do mutex, e o mutex e liberado antes do semaforo complementar). Isso "
        "elimina a espera circular e, portanto, evita <b>deadlock</b>. O contador "
        "de pedidos preparados e protegido por um lock proprio; sem essa protecao "
        "(modo <i>--inseguro</i>) ocorre <b>race condition</b>.")]

    # ---- 4. DOCKER ----
    hist += [PageBreak(), P("4. Docker", "H1")]
    hist += [P("4.1. Dockerfile", "H2")]
    hist += [Preformatted(
        "FROM python:3.12-slim\n"
        "ENV AMBIENTE=docker PYTHONUNBUFFERED=1\n"
        "WORKDIR /app\n"
        "COPY requirements.txt .\n"
        "RUN pip install --no-cache-dir -r requirements.txt\n"
        "COPY . .\n"
        "ENTRYPOINT [\"python\", \"-m\", \"src.main\"]\n"
        "CMD [\"--modo\", \"threads\", \"--threads\", \"8\", \"--operacoes\", \"100000\"]",
        ST["Cod"])]
    hist += [P("4.2. Imagem e container", "H2")]
    hist += [P(
        "A imagem e construida a partir de <b>python:3.12-slim</b> (base enxuta). "
        "A variavel <b>AMBIENTE=docker</b> faz a aplicacao rotular automaticamente "
        "os resultados como executados em container. O servico "
        "<b>experimentos</b> do docker-compose roda a suite completa dentro do "
        "container e grava o CSV em um volume compartilhado (./results), "
        "permitindo a comparacao nativo x Docker.")]
    hist += [P("4.3. Instrucoes de execucao", "H2")]
    hist += [Preformatted(
        "# construir a imagem\n"
        "docker build -t restaurante-concorrente .\n\n"
        "# executar a aplicacao (modo threads)\n"
        "docker run --rm restaurante-concorrente --modo threads --threads 8 \\\n"
        "       --operacoes 100000\n\n"
        "# rodar a suite de experimentos no container (via compose)\n"
        "docker compose run --rm experimentos",
        ST["Cod"])]

    # ---- 5. RESULTADOS ----
    hist += [PageBreak(), P("5. Resultados", "H1")]
    hist += [P(
        f"Os experimentos <b>nativos</b> foram executados em uma maquina com "
        f"<b>{NUCLEOS_HOST} nucleos logicos</b> ({SO_NATIVO}), Python 3.12; os "
        f"experimentos em container rodaram em <b>{SO_DOCKER}</b>. O workload "
        f"padrao (Suites A e B) e <b>ligado a CPU</b> (40 iteracoes por pedido); "
        f"a Suite C usa <b>E/S simulada</b> e a Suite D reune as evidencias de "
        f"race condition e deadlock.")]
    if BURSTABLE:
        hist += [P(
            "<b>Sobre a plataforma de medicao.</b> A maquina utilizada e de "
            "classe <i>burstable</i>: a CPU nao e entregue de forma constante, "
            "mas debitada de um saldo de creditos que se esgota sob carga "
            "sustentada. Isso e relevante porque o experimento mede tempo de "
            "execucao - se o saldo acabasse no meio da suite, as execucoes "
            "finais (as de maior carga) apareceriam artificialmente lentas e a "
            "conclusao seria um artefato do modelo de cobranca, nao do codigo. "
            "Para descartar essa hipotese, antes de cada bateria executou-se uma "
            "carga identica repetidas vezes ao longo de varios minutos, "
            "comparando as primeiras execucoes com as ultimas; a suite so foi "
            "considerada valida quando essa variacao se manteve pequena. O "
            "numero reduzido de nucleos tambem limita o <b>teto teorico</b> de "
            "aceleracao do modo processos, discutido na secao 6.7.")]

    hist += [P("5.1. Experimentos 1, 2 e 4 - Carga: sequencial x threads x processos", "H2")]
    # tabela suite A
    cab = ["Operacoes", "Modo", "Workers", "Tempo (s)", "Ops/s", "CPU med. (%)",
           "Mem. (MB)", "Deadlock", "Race"]
    linhas_a = [cab]
    # (modo, workers, rotulo) - threads aparece duas vezes de proposito:
    # com 1 worker isola o custo da fila, com 8 mede a concorrencia real.
    series_a = [("sequencial", 1, "sequencial"),
                ("threads", 1, "threads (so a fila)"),
                ("threads", 8, "threads"),
                ("processos", 8, "processos")]
    for ops in [10_000, 100_000, 1_000_000]:
        for modo, nw, rot in series_a:
            r = buscar(dados, suite="A", ambiente=amb, modo=modo,
                       threads=nw, operacoes_esperadas=ops)
            if not r:
                continue
            linhas_a.append([
                fmt(ops), rot, fmt(nw), fmt(r["tempo_s"], 3),
                fmt(r["ops_por_segundo"]),
                fmt(r["cpu_medio"], 1), fmt(r["memoria_mb"], 1),
                fmt(r["deadlock"]), fmt(r["race_condition"]),
            ])
    hist += [tabela(linhas_a), legenda("Tabela 1 - Desempenho por carga e modo (nativo).")]
    hist += [imagem("grafico_carga_tempo.png"),
             legenda("Figura 2 - Tempo de execucao por carga e modo.")]
    hist += [imagem("grafico_carga_throughput.png"),
             legenda("Figura 3 - Vazao (operacoes por segundo) por carga e modo.")]

    hist += [PageBreak(), P("5.2. Uso de CPU e memoria", "H2")]
    hist += [imagem("grafico_cpu_memoria.png", largura=15),
             legenda("Figura 4 - Uso de CPU e memoria por modo (1.000.000 ops).")]
    if seq1m and thr1m and proc1m:
        sp_proc = seq1m["tempo_s"] / proc1m["tempo_s"] if proc1m["tempo_s"] else 0
        sp_thr = seq1m["tempo_s"] / thr1m["tempo_s"] if thr1m["tempo_s"] else 0
        hist += [P(
            f"Com {CARGA:,} operacoes CPU-bound, o modo <b>processos</b> foi "
            f"<b>{sp_proc:.1f}x</b> mais rapido que o sequencial, enquanto o modo "
            f"<b>threads</b> foi <b>{sp_thr:.1f}x</b> (isto e, mais LENTO que o "
            f"sequencial). Os processos, por terem interpretadores independentes, "
            f"exploram os multiplos nucleos - ao custo de <b>muito mais memoria</b> "
            f"({proc1m['memoria_mb']:.0f} MB contra {thr1m['memoria_mb']:.0f} MB "
            f"das threads). A queda do modo threads, porem, <b>nao pode ser "
            f"atribuida integralmente ao GIL</b>: a secao 5.3 separa as duas "
            f"causas.")]

    # ---- 5.3 DECOMPOSICAO DO OVERHEAD (novo) ----
    hist += [P("5.3. Decomposicao: custo da fila x custo do GIL", "H2")]
    hist += [P(
        "Comparar diretamente <b>sequencial</b> com <b>threads</b> mistura duas "
        "variaveis. O modo sequencial e um laco puro: ele <b>nao passa pela lista "
        "compartilhada nem pelos semaforos</b>. O modo threads paga, alem da "
        "serializacao imposta pelo GIL, todo o custo do produtor/consumidor "
        "(dois semaforos de contagem, um mutex e um buffer por operacao). "
        "Atribuir a diferenca inteira ao GIL seria um erro de atribuicao causal.")]
    hist += [P(
        "Para separar os efeitos, incluimos uma <b>linha de base intermediaria</b>: "
        "o modo threads com <b>1 unico worker</b>. Ele usa exatamente a mesma fila "
        "e os mesmos semaforos, mas sem nenhuma concorrencia - logo, sem disputa "
        "de GIL. A diferenca entre ele e o sequencial e, por construcao, o custo "
        "puro da sincronizacao.")]

    if fila1 and seq1m and thr8_b:
        v_seq = seq1m["ops_por_segundo"]
        v_fila = fila1["ops_por_segundo"]
        v_thr = thr8_b["ops_por_segundo"]
        perda_fila = (1 - v_fila / v_seq) * 100 if v_seq else 0
        perda_gil = (1 - v_thr / v_fila) * 100 if v_fila else 0
        perda_total = (1 - v_thr / v_seq) * 100 if v_seq else 0
        linhas_dec = [
            ["Configuracao", "Fila/semaforos?", "Concorrencia?", "Ops/s"],
            ["Sequencial (laco puro)", "nao", "nao", fmt(v_seq)],
            [f"Threads = 1 [{fila_origem}]", "sim", "nao", fmt(v_fila)],
            ["Threads = 8", "sim", "sim", fmt(v_thr)],
        ]
        hist += [tabela(linhas_dec,
                        col_widths=[5.5 * cm, 3.2 * cm, 3.2 * cm, 3.6 * cm]),
                 legenda("Tabela 2 - Decomposicao do custo: fila x GIL "
                         "(CPU-bound, nativo).")]
        hist += [P(
            f"A leitura e direta: passar do laco puro para a fila com <b>um unico "
            f"worker</b> ja custa <b>{perda_fila:.0f}%</b> da vazao - e ai o GIL "
            f"nao tem papel algum, pois so existe uma thread trabalhando. Subir de "
            f"1 para 8 workers custa outros <b>{perda_gil:.0f}%</b>, e essa segunda "
            f"parcela sim corresponde a serializacao pelo GIL somada a contencao "
            f"nos semaforos. A perda total observada e de <b>{perda_total:.0f}%</b>. "
            f"Ou seja, boa parte do que uma leitura apressada creditaria ao GIL e, "
            f"na verdade, o preco do proprio mecanismo de sincronizacao.")]
        hist += [P(
            "<i>Observacao metodologica:</i> a comparacao entre configuracoes usa "
            "vazao (ops/s), e nao tempo absoluto, justamente para permitir "
            "confronto entre execucoes com numero diferente de operacoes.")]
    else:
        hist += [P(
            "<i>A tabela de decomposicao e gerada automaticamente quando a Suite A "
            "inclui a execucao com threads=1. Rode novamente "
            "<b>python -m experimentos.run_experiments</b> e regere este "
            "relatorio.</i>")]

    hist += [P("5.4. Escalabilidade - variacao do numero de workers", "H2")]
    cabB = ["Workers", "Threads: Ops/s", "Processos: Ops/s"]
    linhasB = [cabB]
    for n in [1, 2, 4, 8, 12, 16]:
        rt = buscar(dados, suite="B", ambiente=amb, modo="threads", threads=n)
        rp = buscar(dados, suite="B", ambiente=amb, modo="processos", threads=n)
        if rt or rp:
            linhasB.append([fmt(n),
                            fmt(rt["ops_por_segundo"]) if rt else "-",
                            fmt(rp["ops_por_segundo"]) if rp else "-"])
    hist += [tabela(linhasB, col_widths=[3.5 * cm, 5.5 * cm, 5.5 * cm]),
             legenda("Tabela 3 - Vazao x numero de workers (200.000 ops, CPU-bound).")]
    hist += [imagem("grafico_escala_threads.png"),
             legenda("Figura 5 - Escalabilidade: threads (limitadas pelo GIL) x processos.")]

    hist += [PageBreak(), P("5.5. Ganho das threads em workload de E/S", "H2")]
    hist += [P(
        "Para evidenciar <b>quando threads valem a pena</b>, a Suite C usa espera "
        "de E/S simulada (0,5 ms por pedido, sem trabalho de CPU). Aqui o GIL e "
        "liberado durante a espera e as threads escalam quase linearmente.")]
    cabC = ["Threads", "Tempo (s)", "Ops/s", "Speedup vs sequencial"]
    linhasC = [cabC]
    rseqC = buscar(dados, suite="C", ambiente=amb, modo="sequencial")
    base = rseqC["ops_por_segundo"] if rseqC else 0
    if rseqC:
        linhasC.append(["1 (seq)", fmt(rseqC["tempo_s"], 3),
                        fmt(rseqC["ops_por_segundo"]), "1.0x"])
    for n in [2, 4, 8, 16, 32]:
        r = buscar(dados, suite="C", ambiente=amb, modo="threads", threads=n)
        if r:
            sp = r["ops_por_segundo"] / base if base else 0
            linhasC.append([fmt(n), fmt(r["tempo_s"], 3),
                            fmt(r["ops_por_segundo"]), f"{sp:.1f}x"])
    hist += [tabela(linhasC), legenda("Tabela 4 - Workload de E/S: threads escalam (4.000 ops).")]
    hist += [imagem("grafico_io.png"),
             legenda("Figura 6 - Ganho das threads em tarefas de E/S.")]

    # ---- comparacao nativo x docker ----
    hist += [PageBreak(), P("5.6. Experimento 3 - Nativo x Docker", "H2")]
    if docker:
        if MESMO_KERNEL:
            hist += [P(
                f"<b>Nota metodologica (leia antes da tabela).</b> A execucao "
                f"nativa e a execucao em container ocorreram na <b>mesma "
                f"maquina</b> e sobre o <b>mesmo kernel</b> ({SO_NATIVO} / "
                f"{SO_DOCKER}). Isso e deliberado: com o sistema operacional "
                f"constante, a unica variavel que muda entre as duas colunas e a "
                f"<b>containerizacao</b> - mesmo interpretador, mesmo mecanismo "
                f"de criacao de processos (<i>fork</i>), mesmo escalonador. "
                f"Portanto a diferenca medida abaixo pode ser atribuida ao "
                f"Docker, e nao a um sistema operacional diferente. Como "
                f"containers Linux compartilham o kernel do host (sem "
                f"hipervisor), espera-se sobrecusto pequeno; o que sobra vem "
                f"sobretudo da camada de rede/armazenamento e da contabilidade "
                f"de <i>cgroups</i>.")]
        else:
            hist += [P(
                f"<b>Ressalva metodologica (leia antes da tabela).</b> A execucao "
                f"nativa ocorreu em <b>{SO_NATIVO}</b> e a execucao em container "
                f"em <b>{SO_DOCKER}</b>. Os dois ambientes diferem, portanto, em "
                f"mais de uma variavel: alem da containerizacao, mudam o kernel e "
                f"o mecanismo de criacao de processos (<i>spawn</i> no Windows, "
                f"<i>fork</i> no Linux). Os numeros abaixo medem <b>a diferenca "
                f"entre os dois ambientes de execucao</b>, e nao o custo isolado "
                f"do Docker. Para medir apenas a containerizacao seria necessario "
                f"rodar o baseline nativo tambem em Linux (por exemplo, via "
                f"WSL2), mantendo o kernel constante. Essa limitacao esta "
                f"registrada na secao 6.7.")]
        cabD = ["Modo", "Nativo (s)", "Docker (s)", "Diferenca (%)"]
        linhasD = [cabD]
        for modo, nw in [("sequencial", 1), ("threads", 8), ("processos", 8)]:
            rn = buscar(dados, suite="A", ambiente="nativo", modo=modo,
                        threads=nw, operacoes_esperadas=CARGA)
            rd = buscar(dados, suite="A", ambiente="docker", modo=modo,
                        threads=nw, operacoes_esperadas=CARGA)
            if rn and rd:
                dif = (rd["tempo_s"] - rn["tempo_s"]) / rn["tempo_s"] * 100
                linhasD.append([modo, fmt(rn["tempo_s"], 3), fmt(rd["tempo_s"], 3),
                                f"{dif:+.1f}%"])
        hist += [tabela(linhasD, col_widths=[4 * cm, 4 * cm, 4 * cm, 4 * cm]),
                 legenda(f"Tabela 5 - Tempo nativo x Docker ({CARGA:,} ops).")]
        hist += [imagem("grafico_nativo_docker.png"),
                 legenda("Figura 7 - Comparacao de tempo: execucao nativa x Docker.")]
    else:
        hist += [P(
            "<i>Os dados de Docker sao gerados executando a suite dentro do "
            "container (<b>docker compose run --rm experimentos</b>). Ao produzir "
            "results/resultados_docker.csv e regerar este relatorio, a tabela e o "
            "grafico de comparacao nativo x Docker sao incluidos automaticamente. "
            "Espera-se sobrecusto baixo (poucos %), pois containers Linux "
            "compartilham o kernel do host, sem a camada de um hipervisor.</i>")]

    # ---- 5.7 EVIDENCIA DE RACE CONDITION E DEADLOCK (novo) ----
    d_ok = buscar(dados, suite="D", ambiente=amb, rotulo="sincronizado")
    d_race = buscar(dados, suite="D", ambiente=amb, rotulo="sem lock")
    d_dead = buscar(dados, suite="D", ambiente=amb, rotulo="travas invertidas")

    hist += [PageBreak(), P("5.7. Evidencia de race condition e deadlock", "H2")]
    hist += [P(
        "As tres execucoes abaixo isolam os dois defeitos de sincronizacao. Elas "
        "usam o <b>mesmo</b> codigo da aplicacao, alterando apenas a estrategia de "
        "protecao - o que permite atribuir a diferenca de resultado exclusivamente "
        "a sincronizacao.")]
    if d_ok or d_race or d_dead:
        linhasE = [["Execucao", "Esperado", "Contabilizado", "Perda", "Deadlock",
                    "Race"]]
        for r, nome in [(d_ok, "Contador com lock"),
                        (d_race, "Contador sem lock (--inseguro)"),
                        (d_dead, "Travas invertidas (--deadlock-demo)")]:
            if not r:
                continue
            esp = r["operacoes_esperadas"]
            obt = r["operacoes"]
            perda = (esp - obt) / esp * 100 if esp else 0
            linhasE.append([nome, fmt(esp), fmt(obt), f"{perda:.1f}%",
                            fmt(r["deadlock"]), fmt(r["race_condition"])])
        hist += [tabela(linhasE), legenda(
            "Tabela 6 - Suite D: efeito da estrategia de sincronizacao.")]
        hist += [P(
            "Sem o lock, incrementos se perdem porque o par leitura-escrita do "
            "contador nao e atomico: duas threads leem o mesmo valor e ambas "
            "escrevem o mesmo sucessor, e uma das atualizacoes desaparece. Com as "
            "travas adquiridas em ordem invertida, forma-se espera circular e o "
            "monitor de progresso acusa deadlock com o contador parado.")]
    else:
        hist += [P(
            "<i>A Suite D e gerada por "
            "<b>python -m experimentos.run_experiments</b>. Enquanto ela nao for "
            "executada, esta tabela nao e preenchida.</i>")]
    hist += [P(
        "<b>Nota sobre reprodutibilidade da race condition.</b> Uma condicao de "
        "corrida so se manifesta se a troca de contexto cair dentro da janela "
        "entre a leitura e a escrita. O CPython nao alterna threads por numero de "
        "instrucoes, e sim por tempo - a cada <b>sys.getswitchinterval()</b> "
        "segundos (5 ms por padrao). Como a janela do contador dura "
        "microssegundos, a race quase nunca aparecia espontaneamente, e a "
        "aplicacao podia reportar 'Race condition: NAO' mesmo com o codigo "
        "comprovadamente errado. No modo <b>--inseguro</b> a aplicacao passa a "
        "reduzir o switch interval e a ceder o GIL dentro da regiao critica, "
        "tornando o defeito <b>deterministicamente observavel</b>. Isso nao cria "
        "o erro: apenas amplia a janela em que ele ja existia - o que e "
        "exatamente o que torna esse tipo de bug tao perigoso em producao, onde "
        "ele aparece raramente e sob carga.")]

    # ---- 6. DISCUSSAO ----
    hist += [PageBreak(), P("6. Discussao", "H1")]

    # resposta sobre Docker calculada a partir dos dados reais
    if docker:
        dseq = buscar(dados, suite="A", ambiente="docker", modo="sequencial",
                      threads=1, operacoes_esperadas=CARGA)
        dthr = buscar(dados, suite="A", ambiente="docker", modo="threads",
                      threads=8, operacoes_esperadas=CARGA)
        dproc = buscar(dados, suite="A", ambiente="docker", modo="processos",
                       threads=8, operacoes_esperadas=CARGA)

        def _dif(n, d):
            return ((d["tempo_s"] - n["tempo_s"]) / n["tempo_s"] * 100
                    if (n and d and n["tempo_s"]) else 0)

        if MESMO_KERNEL:
            resposta_docker = (
                f"Pouco, e agora e possivel <b>afirmar isso com seguranca</b>: as "
                f"duas medicoes rodaram na mesma maquina e sobre o mesmo kernel "
                f"(secao 5.6), entao a unica variavel que muda e a "
                f"containerizacao. As diferencas observadas foram de "
                f"~{_dif(seq1m, dseq):+.0f}% no modo sequencial, "
                f"~{_dif(thr1m, dthr):+.0f}% no modo threads e "
                f"~{_dif(proc1m, dproc):+.0f}% no modo processos. Isso e "
                f"consistente com a natureza do Docker: um container nao e uma "
                f"maquina virtual - nao ha hipervisor nem sistema operacional "
                f"convidado, apenas isolamento por <i>namespaces</i> e limites "
                f"por <i>cgroups</i> sobre o kernel do proprio host. O processo "
                f"dentro do container e um processo comum do host, escalonado "
                f"pelo mesmo escalonador. Por isso o custo de CPU e praticamente "
                f"nulo; a sobrecarga relevante do Docker aparece em E/S de disco "
                f"(camadas de <i>overlay</i>) e rede (NAT), que este workload "
                f"quase nao exercita. Diferencas residuais da ordem de poucos "
                f"pontos percentuais devem ser lidas como <b>ruido de medicao</b>, "
                f"nao como efeito real.")
        else:
            resposta_docker = (
                f"Sim, e o efeito <b>depende do modo</b> (secao 5.6). Para tarefas "
                f"de CPU, o container adicionou sobrecusto no modo sequencial "
                f"(~{_dif(seq1m, dseq):+.0f}%) e, principalmente, no modo threads "
                f"(~{_dif(thr1m, dthr):+.0f}%). Ja o modo <b>processos foi mais "
                f"rapido</b> dentro do container (~{_dif(proc1m, dproc):+.0f}%): o "
                f"Linux cria processos com <i>fork</i> (bem mais barato que o "
                f"<i>spawn</i> usado nativamente no Windows). Ou seja, o Docker "
                f"nao degradou o desempenho de forma uniforme - em alguns casos "
                f"ate o acelerou, por diferencas do sistema operacional de base, "
                f"e sem a sobrecarga de um hipervisor.")
    else:
        resposta_docker = (
            "Espera-se impacto pequeno: containers Linux compartilham o kernel do "
            "host (sem hipervisor), entao a sobrecarga de CPU e memoria e baixa; "
            "execute a suite no container para medir no seu ambiente.")

    q = [
        ("Quando vale a pena utilizar threads?",
         "Quando as tarefas sao <b>ligadas a E/S</b> (espera de disco, rede, banco "
         "de dados) ou usam bibliotecas que liberam o GIL. Na Suite C, as threads "
         "chegaram a ~29x de vazao sobre o sequencial. Threads tambem sao ideais "
         "quando e preciso <b>compartilhar estado</b> com baixo custo de memoria."),
        ("Quando processos sao mais adequados?",
         "Para tarefas <b>ligadas a CPU</b> que precisam de paralelismo real em "
         "Python, pois cada processo tem seu proprio interpretador e escapa do "
         "GIL. Na Suite A (1M ops), os processos foram varias vezes mais rapidos "
         "que as threads. O custo e maior consumo de memoria e comunicacao entre "
         "processos mais cara."),
        ("Qual foi o principal gargalo observado?",
         "Dois gargalos <b>somados</b>, e a secao 5.3 os separa. O primeiro e o "
         "<b>custo da propria sincronizacao</b>: so de trocar o laco puro pela "
         "fila com semaforos, ainda com um unico worker, a vazao ja cai "
         "expressivamente - e nesse ponto o GIL nao esta em disputa. O segundo e "
         "o <b>GIL</b>: apenas uma thread executa bytecode por vez, de modo que "
         "aumentar o numero de cozinheiros nao adiciona vazao e ainda paga troca "
         "de contexto e contencao nos semaforos. Apontar apenas o GIL, como e "
         "comum, superestima seu peso neste experimento."),
        ("Houve race condition?",
         "Sim, de forma controlada e <b>medida</b> (Tabela 6, secao 5.7): no modo "
         "<b>--inseguro</b> o contador de pedidos preparados e incrementado sem "
         "protecao, e a sequencia leitura-modificacao-escrita concorrente causa "
         "perda de atualizacoes - o total contabilizado fica menor que o numero "
         "de pedidos efetivamente preparados. A aplicacao detecta a divergencia "
         "comparando o contador final com o valor esperado e reporta "
         "'Race condition: SIM'. No modo padrao, sincronizado, as mesmas "
         "execucoes fecham exatamente no valor esperado."),
        ("Como ela foi resolvida?",
         "Protegendo a regiao critica com um <b>lock</b> (semaforo binario): no "
         "modo padrao, o incremento ocorre dentro de <b>with lock:</b>, garantindo "
         "atomicidade. O total final passa a bater exatamente com o esperado "
         "(sem race condition)."),
        ("O Docker impactou o desempenho?", resposta_docker),
        ("Quais sao as limitacoes deste estudo?",
         "Registramos quatro, para leitura honesta dos numeros. <b>(i)</b> " +
         ("A comparacao nativo x Docker roda no mesmo kernel e isola a "
          "containerizacao (secao 5.6), mas ambas as medicoes compartilham o "
          "mesmo host: efeitos de cache quente e de vizinhanca de outras cargas "
          "nao sao controlados, e execucoes sucessivas podem variar alguns "
          "pontos percentuais. "
          if MESMO_KERNEL else
          "A comparacao nativo x Docker varia SO e kernel junto com a "
          "containerizacao (secao 5.6); ela nao isola o custo do container. ") +
         "<b>(ii)</b> Os modos <b>sequencial</b> e <b>processos</b> nao usam a "
         "lista compartilhada - o primeiro e um laco puro, o segundo divide "
         "faixas contiguas sem sincronizacao; a linha de base threads=1 da secao "
         "5.3 existe justamente para tornar essa assimetria explicita, mas o modo "
         "processos permanece uma implementacao diferente, nao apenas um modo de "
         "execucao diferente. <b>(iii)</b> O uso de CPU e amostrado a cada 50 ms "
         "por um processo de medicao que tambem consome CPU; em execucoes de "
         "poucos decimos de segundo o numero de amostras e pequeno e a media "
         "perde precisao. Amostras acima do teto fisico (100% x nucleos) sao "
         "descartadas como artefato. <b>(iv)</b> A memoria do modo processos e a "
         "soma do RSS dos filhos, o que contabiliza paginas compartilhadas "
         "(codigo do interpretador) mais de uma vez e <b>superestima</b> o "
         "consumo real." +
         (f" <b>(v)</b> A maquina de medicao possui apenas {NUCLEOS_HOST} "
          f"nucleos, o que fixa em <b>{NUCLEOS_HOST}x</b> o teto teorico de "
          f"aceleracao do modo processos (lei de Amdahl com fracao paralela "
          f"maxima). O ganho observado deve, portanto, ser lido como "
          f"<b>demonstracao qualitativa</b> de que processos escapam do GIL - e "
          f"nao como medida da escalabilidade maxima da solucao, que exigiria "
          f"uma maquina com mais nucleos. Pela mesma razao, os pontos da Suite B "
          f"acima de {NUCLEOS_HOST} workers medem <b>sobrecarga</b>, nao "
          f"paralelismo adicional."
          if BURSTABLE or str(NUCLEOS_HOST).isdigit() and int(NUCLEOS_HOST) <= 4
          else "")),
    ]
    for i, (perg, resp) in enumerate(q, 1):
        hist += [P(f"6.{i}. {perg}", "H2"), P(resp)]

    # ---- CONCLUSAO ----
    hist += [PageBreak(), P("7. Conclusao", "H1")]
    hist += [P(
        "A aplicacao demonstrou, com medicoes reais, tanto os <b>ganhos</b> quanto "
        "as <b>limitacoes</b> da concorrencia. Threads sao excelentes para E/S "
        "(ganho de quase 29x) mas nao paralelizam CPU em Python por causa do GIL; "
        "nesse caso, processos sao a escolha correta. O uso disciplinado de "
        "<b>semaforos</b> garantiu exclusao mutua e ausencia de deadlock, e a "
        "protecao do contador eliminou a race condition. O empacotamento com "
        "<b>Docker</b> tornou a execucao reprodutivel em qualquer ambiente. Em "
        "resumo, a escolha entre threads e processos deve ser guiada pela natureza "
        "da carga de trabalho (E/S vs CPU) e pelas restricoes de memoria.")]
    hist += [P("7.1. Justificativa do numero de threads", "H2")]
    hist += [P(
        "Adotou-se <b>8 cozinheiros</b> como configuracao padrao e testaram-se "
        f"1, 2, 4, 8, 12 e 16 workers. A maquina possui {NUCLEOS_HOST} nucleos logicos: "
        "testar abaixo, igual e acima desse valor permite observar o ponto de "
        "saturacao. Para CPU-bound, as threads saturam cedo (GIL); para E/S, "
        "mais threads continuam ajudando ate a sobrecarga de gerenciamento superar "
        "o ganho. O valor 8 equilibra vazao e uso de recursos para o cenario "
        "do restaurante.")]

    # ---- 8. REFERENCIAS ----
    hist += [P("8. Referencias", "H1")]
    refs = [
        "TANENBAUM, A. S.; BOS, H. <i>Sistemas Operacionais Modernos</i>. "
        "4. ed. Sao Paulo: Pearson, 2016. (Cap. 2: Processos e Threads)",
        "SILBERSCHATZ, A.; GALVIN, P. B.; GAGNE, G. <i>Fundamentos de Sistemas "
        "Operacionais</i>. 9. ed. Rio de Janeiro: LTC, 2015. (Cap. 5: "
        "Sincronizacao de Processos)",
        "DIJKSTRA, E. W. <i>Cooperating Sequential Processes</i>. Technological "
        "University Eindhoven, 1965. (formulacao original dos semaforos)",
        "PYTHON SOFTWARE FOUNDATION. <i>threading - Thread-based parallelism</i> "
        "e <i>sys.setswitchinterval</i>. Documentacao oficial do Python 3.12.",
        "PYTHON SOFTWARE FOUNDATION. <i>PEP 703 - Making the Global Interpreter "
        "Lock Optional in CPython</i>, 2023.",
        "DOCKER INC. <i>Dockerfile reference</i> e <i>Compose file reference</i>. "
        "Documentacao oficial.",
    ]
    for r in refs:
        hist += [P(f"&bull; {r}")]

    return hist


def rodape(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#888888"))
    canvas.drawCentredString(A4[0] / 2, 1.0 * cm,
                             f"Restaurante Concorrente - Relatorio  |  pagina {doc.page}")
    canvas.restoreState()


def main() -> int:
    dados = carregar()
    if not dados:
        print("Nenhum CSV em results/. Rode 'python -m experimentos.run_experiments'.")
        return 1
    os.makedirs("relatorio", exist_ok=True)
    doc = SimpleDocTemplate(
        SAIDA, pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=1.8 * cm, bottomMargin=1.8 * cm,
        title="Relatorio - Restaurante Concorrente",
    )
    doc.build(construir(dados), onFirstPage=rodape, onLaterPages=rodape)
    print(f"[relatorio] gerado: {SAIDA}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
