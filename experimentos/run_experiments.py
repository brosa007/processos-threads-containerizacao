"""Executor automatizado de experimentos.

Roda a matriz de experimentos exigida pela atividade e grava os resultados em
CSV. A mesma matriz e usada nativamente e dentro do Docker (o ambiente e
detectado automaticamente), permitindo a comparacao nativo x Docker.

Suites:
    A (carga)   -> sequencial x threads x processos, com 10k / 100k / 1M ops.
    B (threads) -> variacao do numero de threads/processos (1..16).
    C (E/S)     -> workload de E/S (mostra o ganho real das threads).

Uso:
    python -m experimentos.run_experiments               # todas as suites
    python -m experimentos.run_experiments --rapido      # versao curta (demo)
    python -m experimentos.run_experiments --saida results/x.csv
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time

from src.cozinha import executar
from src.main import detectar_ambiente


# ---------------------------------------------------------------------- #
# Definicao da matriz de experimentos                                     #
# ---------------------------------------------------------------------- #
def matriz(rapido: bool = False) -> list[dict]:
    cargas = [10_000, 100_000] if rapido else [10_000, 100_000, 1_000_000]
    exps: list[dict] = []

    # --- Suite A: carga (sequencial x threads x processos) ---
    #
    # A linha `threads=1` NAO e redundante: ela isola o custo do proprio
    # produtor/consumidor (fila + semaforos), que existe no modo threads mas
    # nao no modo sequencial. Sem esse ponto de controle, a diferenca entre
    # "sequencial" e "threads" mistura duas causas -- overhead de
    # sincronizacao e serializacao pelo GIL -- e nao e possivel atribuir a
    # perda a nenhuma delas. Com ele, a decomposicao fica:
    #   sequencial -> threads(1) : custo da fila/semaforos
    #   threads(1) -> threads(8) : custo do GIL + contencao
    for ops in cargas:
        exps.append(dict(suite="A", modo="sequencial", operacoes=ops,
                         threads=1, trabalho=40, io=0.0))
        exps.append(dict(suite="A", modo="threads", operacoes=ops,
                         threads=1, trabalho=40, io=0.0))
        exps.append(dict(suite="A", modo="threads", operacoes=ops,
                         threads=8, trabalho=40, io=0.0))
        exps.append(dict(suite="A", modo="processos", operacoes=ops,
                         threads=8, trabalho=40, io=0.0))

    # --- Suite B: variacao do numero de threads/processos ---
    #
    # A serie precisa conter o numero de nucleos da maquina: e nele que o modo
    # processos atinge o pico, e a comparacao "abaixo / igual / acima do numero
    # de nucleos" e o que da sentido ao grafico de escalabilidade. Fixar
    # [1,2,4,8,12,16] no codigo so fazia sentido na maquina de 12 nucleos onde
    # os primeiros experimentos rodaram; numa instancia de 2 vCPUs, o ponto
    # "igual ao numero de nucleos" simplesmente nao seria medido.
    nc = os.cpu_count() or 8
    if rapido:
        n_workers = sorted({1, 2, nc})
    else:
        n_workers = sorted({1, 2, 4, 8, 16, nc})
    for n in n_workers:
        exps.append(dict(suite="B", modo="threads", operacoes=200_000,
                         threads=n, trabalho=40, io=0.0))
        exps.append(dict(suite="B", modo="processos", operacoes=200_000,
                         threads=n, trabalho=40, io=0.0))

    # --- Suite C: workload de E/S (ganho das threads) ---
    exps.append(dict(suite="C", modo="sequencial", operacoes=4000,
                     threads=1, trabalho=0, io=0.0005))
    for n in ([2, 4, 8] if rapido else [2, 4, 8, 16, 32]):
        exps.append(dict(suite="C", modo="threads", operacoes=4000,
                         threads=n, trabalho=0, io=0.0005))

    # --- Suite D: evidencia de RACE CONDITION e DEADLOCK ---
    # Ate entao as secoes 6.4/6.5 do relatorio eram afirmacoes sem dado
    # tabelado. Estas tres execucoes produzem a evidencia numerica:
    #   1) sincronizado   -> contador bate com o esperado, race = NAO
    #   2) sem lock       -> perda de atualizacoes, race = SIM
    #   3) travas trocadas-> ausencia de progresso, deadlock = SIM
    exps.append(dict(suite="D", modo="threads", operacoes=200_000, threads=8,
                     trabalho=40, io=0.0, seguro=True, rotulo="sincronizado"))
    exps.append(dict(suite="D", modo="threads", operacoes=200_000, threads=8,
                     trabalho=40, io=0.0, seguro=False, rotulo="sem lock"))
    exps.append(dict(suite="D", modo="threads", operacoes=100_000, threads=4,
                     trabalho=40, io=0.0, deadlock_demo=True,
                     rotulo="travas invertidas"))

    return exps


CAMPOS_CSV = [
    "suite", "rotulo", "ambiente", "modo", "threads", "operacoes",
    "operacoes_esperadas", "tempo_s", "ops_por_segundo", "cpu_medio",
    "cpu_pico", "memoria_mb", "deadlock", "race_condition", "trabalho", "io",
]


def executar_suite(rapido: bool, saida: str) -> None:
    ambiente = detectar_ambiente()
    experimentos = matriz(rapido)
    total = len(experimentos)
    linhas = []

    print(f"[experimentos] ambiente={ambiente} | {total} execucoes | "
          f"saida={saida}", file=sys.stderr)
    t0 = time.perf_counter()

    for i, cfg in enumerate(experimentos, 1):
        print(f"  ({i:>2}/{total}) suite={cfg['suite']} modo={cfg['modo']:<10} "
              f"ops={cfg['operacoes']:>9,} workers={cfg['threads']:>2} "
              f"io={cfg['io']}", file=sys.stderr, end=" ... ")
        sys.stderr.flush()

        r = executar(
            modo=cfg["modo"],
            operacoes=cfg["operacoes"],
            n_threads=cfg["threads"],
            capacidade=64,
            trabalho=cfg["trabalho"],
            io=cfg["io"],
            seguro=cfg.get("seguro", True),
            deadlock_demo=cfg.get("deadlock_demo", False),
            ambiente=ambiente,
        )
        d = r.como_dict()
        d["suite"] = cfg["suite"]
        d["rotulo"] = cfg.get("rotulo", "")
        linhas.append({c: d.get(c) for c in CAMPOS_CSV})
        print(f"{r.tempo_s:7.3f}s  {r.ops_por_segundo:>12,.0f} ops/s",
              file=sys.stderr)

    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_CSV)
        w.writeheader()
        w.writerows(linhas)

    print(f"[experimentos] concluido em {time.perf_counter() - t0:.1f}s -> "
          f"{saida}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Executor de experimentos.")
    p.add_argument("--rapido", action="store_true",
                   help="matriz reduzida (para demonstracao rapida)")
    p.add_argument("--saida", default=None,
                   help="caminho do CSV de saida (padrao depende do ambiente)")
    args = p.parse_args(argv)

    ambiente = detectar_ambiente()
    saida = args.saida or os.path.join("results", f"resultados_{ambiente}.csv")
    executar_suite(args.rapido, saida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
