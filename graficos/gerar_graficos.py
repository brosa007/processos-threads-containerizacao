"""Geracao automatica dos graficos de desempenho (matplotlib).

Le os CSVs em results/ (resultados_nativo.csv e, se existir,
resultados_docker.csv) e produz os PNGs usados no relatorio:

    grafico_carga_tempo.png    -> tempo x carga (10k/100k/1M) por modo
    grafico_carga_throughput.png-> ops/s x carga por modo
    grafico_escala_threads.png -> ops/s x nº de workers (threads x processos)
    grafico_io.png             -> ops/s x nº de threads (workload de E/S)
    grafico_cpu_memoria.png    -> CPU% e memoria por modo
    grafico_nativo_docker.png  -> nativo x Docker (se houver dados de Docker)

Uso:
    python -m graficos.gerar_graficos
"""

from __future__ import annotations

import csv
import glob
import os

import matplotlib
matplotlib.use("Agg")  # backend sem interface grafica
import matplotlib.pyplot as plt

RESULTS_DIR = "results"

# paleta consistente por modo/ambiente
COR = {
    "sequencial": "#4C72B0",
    "threads": "#DD8452",
    "processos": "#55A868",
    "nativo": "#4C72B0",
    "docker": "#C44E52",
}
ROTULO = {"sequencial": "Sequencial", "threads": "Threads",
          "processos": "Processos", "nativo": "Nativo", "docker": "Docker"}

# Cor propria para a linha de base "threads com 1 worker" (mesma familia da
# cor de threads, mais clara) -- e uma variante do modo threads, nao um modo.
COR["threads_1"] = "#F0B27A"

# Series da Suite A. Um "modo" nao basta como chave: o modo threads aparece
# duas vezes (1 e 8 workers), e a serie de 1 worker existe justamente para
# separar o custo da fila/semaforos do custo do GIL. Filtrar so por modo faria
# o grafico pegar silenciosamente a primeira linha que casasse.
SERIES_A = [
    ("sequencial", 1, "Sequencial", "sequencial"),
    ("threads", 1, "Threads (1) - so a fila", "threads_1"),
    ("threads", 8, "Threads (8)", "threads"),
    ("processos", 8, "Processos (8)", "processos"),
]


def series_disponiveis(dados, ambiente="nativo"):
    """Devolve apenas as series da Suite A que existem nos dados carregados.

    Mantem a compatibilidade com CSVs antigos (gerados antes da inclusao da
    linha de base threads=1), que simplesmente nao terao essa serie.
    """
    out = []
    for modo, n, rot, cor in SERIES_A:
        if any(d.get("suite") == "A" and d.get("ambiente") == ambiente
               and d.get("modo") == modo and d.get("threads") == n
               for d in dados):
            out.append((modo, n, rot, cor))
    return out


# ---------------------------------------------------------------------- #
# Carregamento dos dados                                                  #
# ---------------------------------------------------------------------- #
def _num(v: str):
    try:
        if v in ("True", "False"):
            return v == "True"
        f = float(v)
        return int(f) if f.is_integer() else f
    except (ValueError, AttributeError):
        return v


def carregar() -> list[dict]:
    linhas: list[dict] = []
    for caminho in glob.glob(os.path.join(RESULTS_DIR, "resultados_*.csv")):
        with open(caminho, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                linhas.append({k: _num(v) for k, v in row.items()})
    return linhas


def filtrar(dados, **criterios):
    out = []
    for d in dados:
        if all(d.get(k) == v for k, v in criterios.items()):
            out.append(d)
    return out


def _salvar(fig, nome: str) -> str:
    caminho = os.path.join(RESULTS_DIR, nome)
    fig.tight_layout()
    fig.savefig(caminho, dpi=130)
    plt.close(fig)
    print(f"  gerado: {caminho}")
    return caminho


# ---------------------------------------------------------------------- #
# Graficos                                                                #
# ---------------------------------------------------------------------- #
def grafico_carga_tempo(dados, ambiente="nativo"):
    cargas = sorted({d["operacoes_esperadas"] for d in dados
                     if d["suite"] == "A" and d["ambiente"] == ambiente})
    series = series_disponiveis(dados, ambiente)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    x = range(len(cargas))
    largura = 0.8 / max(len(series), 1)
    desloc = (len(series) - 1) / 2
    for i, (modo, n, rot, cor) in enumerate(series):
        alturas = []
        for c in cargas:
            r = filtrar(dados, suite="A", ambiente=ambiente, modo=modo,
                        threads=n, operacoes_esperadas=c)
            alturas.append(r[0]["tempo_s"] if r else 0)
        pos = [xi + (i - desloc) * largura for xi in x]
        ax.bar(pos, alturas, largura, label=rot, color=COR[cor])
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"{c:,}" for c in cargas])
    ax.set_xlabel("Operacoes (pedidos)")
    ax.set_ylabel("Tempo de execucao (s)")
    ax.set_title(f"Tempo de execucao por carga e modo ({ROTULO[ambiente]})")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    return _salvar(fig, "grafico_carga_tempo.png")


def grafico_carga_throughput(dados, ambiente="nativo"):
    cargas = sorted({d["operacoes_esperadas"] for d in dados
                     if d["suite"] == "A" and d["ambiente"] == ambiente})
    series = series_disponiveis(dados, ambiente)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    x = range(len(cargas))
    largura = 0.8 / max(len(series), 1)
    desloc = (len(series) - 1) / 2
    for i, (modo, n, rot, cor) in enumerate(series):
        alturas = []
        for c in cargas:
            r = filtrar(dados, suite="A", ambiente=ambiente, modo=modo,
                        threads=n, operacoes_esperadas=c)
            alturas.append(r[0]["ops_por_segundo"] if r else 0)
        pos = [xi + (i - desloc) * largura for xi in x]
        ax.bar(pos, alturas, largura, label=rot, color=COR[cor])
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"{c:,}" for c in cargas])
    ax.set_xlabel("Operacoes (pedidos)")
    ax.set_ylabel("Operacoes por segundo")
    ax.set_title(f"Vazao (throughput) por carga e modo ({ROTULO[ambiente]})")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    return _salvar(fig, "grafico_carga_throughput.png")


def grafico_escala_threads(dados, ambiente="nativo"):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for modo in ["threads", "processos"]:
        r = sorted(filtrar(dados, suite="B", ambiente=ambiente, modo=modo),
                   key=lambda d: d["threads"])
        if not r:
            continue
        xs = [d["threads"] for d in r]
        ys = [d["ops_por_segundo"] for d in r]
        ax.plot(xs, ys, marker="o", label=ROTULO[modo], color=COR[modo])
    ax.set_xlabel("Numero de workers (threads / processos)")
    ax.set_ylabel("Operacoes por segundo")
    ax.set_title(f"Escalabilidade: threads x processos - CPU-bound ({ROTULO[ambiente]})")
    ax.legend()
    ax.grid(alpha=0.3)
    return _salvar(fig, "grafico_escala_threads.png")


def grafico_io(dados, ambiente="nativo"):
    r_seq = filtrar(dados, suite="C", ambiente=ambiente, modo="sequencial")
    r_thr = sorted(filtrar(dados, suite="C", ambiente=ambiente, modo="threads"),
                   key=lambda d: d["threads"])
    if not r_thr:
        return None
    fig, ax = plt.subplots(figsize=(8, 4.5))
    xs = [d["threads"] for d in r_thr]
    ys = [d["ops_por_segundo"] for d in r_thr]
    ax.plot(xs, ys, marker="o", label="Threads", color=COR["threads"])
    if r_seq:
        ax.axhline(r_seq[0]["ops_por_segundo"], linestyle="--",
                   color=COR["sequencial"], label="Sequencial (1)")
    ax.set_xlabel("Numero de threads")
    ax.set_ylabel("Operacoes por segundo")
    ax.set_title(f"Ganho das threads em workload de E/S ({ROTULO[ambiente]})")
    ax.legend()
    ax.grid(alpha=0.3)
    return _salvar(fig, "grafico_io.png")


def grafico_cpu_memoria(dados, ambiente="nativo"):
    carga = max((d["operacoes_esperadas"] for d in dados
                 if d["suite"] == "A" and d["ambiente"] == ambiente), default=0)
    series = series_disponiveis(dados, ambiente)
    cpu, mem = [], []
    for modo, n, rot, cor in series:
        r = filtrar(dados, suite="A", ambiente=ambiente, modo=modo,
                    threads=n, operacoes_esperadas=carga)
        cpu.append(r[0]["cpu_medio"] if r else 0)
        mem.append(r[0]["memoria_mb"] if r else 0)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
    cores = [COR[c] for _, _, _, c in series]
    nomes = [r.replace(" - so a fila", "\n(so a fila)") for _, _, r, _ in series]
    ax1.bar(nomes, cpu, color=cores)
    ax1.set_ylabel("CPU media (%)")
    ax1.set_title(f"Uso de CPU ({carga:,} ops)")
    ax1.grid(axis="y", alpha=0.3)
    ax2.bar(nomes, mem, color=cores)
    ax2.set_ylabel("Memoria pico (MB)")
    ax2.set_title(f"Uso de memoria ({carga:,} ops)")
    ax2.grid(axis="y", alpha=0.3)
    return _salvar(fig, "grafico_cpu_memoria.png")


def grafico_nativo_docker(dados):
    if not any(d["ambiente"] == "docker" for d in dados):
        print("  (sem dados de Docker - grafico nativo x docker ignorado)")
        return None
    # (modo, n_workers) para nao confundir threads(1) com threads(8)
    modos = [("sequencial", 1), ("threads", 8), ("processos", 8)]
    carga = max((d["operacoes_esperadas"] for d in dados if d["suite"] == "A"),
                default=0)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = range(len(modos))
    largura = 0.35
    for i, amb in enumerate(["nativo", "docker"]):
        alturas = []
        for modo, n in modos:
            r = filtrar(dados, suite="A", ambiente=amb, modo=modo,
                        threads=n, operacoes_esperadas=carga)
            alturas.append(r[0]["tempo_s"] if r else 0)
        pos = [xi + (i - 0.5) * largura for xi in x]
        ax.bar(pos, alturas, largura, label=ROTULO[amb], color=COR[amb])
    ax.set_xticks(list(x))
    ax.set_xticklabels([ROTULO[m] for m, _ in modos])
    ax.set_ylabel("Tempo de execucao (s)")
    ax.set_title(f"Nativo x Docker - tempo por modo ({carga:,} ops)")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    return _salvar(fig, "grafico_nativo_docker.png")


def main() -> int:
    dados = carregar()
    if not dados:
        print("Nenhum CSV encontrado em results/. Rode os experimentos antes.")
        return 1
    print("[graficos] gerando imagens em results/ ...")
    grafico_carga_tempo(dados)
    grafico_carga_throughput(dados)
    grafico_escala_threads(dados)
    grafico_io(dados)
    grafico_cpu_memoria(dados)
    grafico_nativo_docker(dados)
    print("[graficos] concluido.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
