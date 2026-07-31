"""Interface de linha de comando da aplicacao 'Restaurante Concorrente'.

Fluxo exigido pela atividade:

    Usuario -> Processo Principal -> Multiplas Threads -> Recurso Compartilhado
            -> Resultado

Exemplos de uso:

    # execucao concorrente com 8 cozinheiros e 100 mil pedidos
    python -m src.main --modo threads --threads 8 --operacoes 100000

    # linha de base sequencial
    python -m src.main --modo sequencial --operacoes 100000

    # paralelismo real com processos (desafio extra)
    python -m src.main --modo processos --threads 8 --operacoes 100000

    # demonstrar RACE CONDITION (contador sem sincronizacao)
    python -m src.main --modo threads --threads 8 --operacoes 200000 --inseguro

    # demonstrar DEADLOCK (ordem de travas invertida de proposito)
    python -m src.main --modo threads --threads 4 --operacoes 100000 --deadlock-demo
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from .cozinha import executar, Resultado
from .metrics import tem_psutil


def detectar_ambiente() -> str:
    """Detecta se a aplicacao roda dentro de um container Docker."""
    if os.environ.get("AMBIENTE"):
        return os.environ["AMBIENTE"]
    if os.path.exists("/.dockerenv"):
        return "docker"
    return "nativo"


def _sim_nao(valor: bool) -> str:
    return "SIM" if valor else "NAO"


def imprimir_resultado(r: Resultado) -> None:
    """Exibe TODOS os indicadores exigidos pela atividade."""
    largura = 46
    print("=" * largura)
    print(" RESTAURANTE CONCORRENTE - RESULTADO".center(largura))
    print("=" * largura)
    print(f" Ambiente de execucao   : {r.ambiente}")
    print(f" Modo                   : {r.modo}")
    print(f" Threads/processos      : {r.threads}")
    print(f" Trabalho por operacao  : {r.trabalho} it  | E/S: {r.io}s")
    print("-" * largura)
    print(f" Operacoes realizadas   : {r.operacoes:,}")
    print(f" Operacoes esperadas    : {r.operacoes_esperadas:,}")
    print(f" Tempo total            : {r.tempo_s:.4f} s")
    print(f" Operacoes por segundo  : {r.ops_por_segundo:,.1f} ops/s")
    print("-" * largura)
    print(f" Uso de CPU (medio)     : {r.cpu_medio:.1f} %")
    print(f" Uso de CPU (pico)      : {r.cpu_pico:.1f} %")
    print(f" Memoria (pico RSS)     : {r.memoria_mb:.1f} MB")
    print("-" * largura)
    print(f" Deadlock               : {_sim_nao(r.deadlock)}")
    print(f" Race condition         : {_sim_nao(r.race_condition)}")
    print("=" * largura)


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="restaurante",
        description="Aplicacao concorrente 'Restaurante' (produtor/consumidor "
                    "com semaforos).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--modo", choices=["sequencial", "threads", "processos"],
                   default="threads", help="modo de execucao")
    p.add_argument("--operacoes", type=int, default=100_000,
                   help="quantidade de pedidos (operacoes) a processar")
    p.add_argument("--threads", type=int, default=8,
                   help="numero de cozinheiros (threads) ou processos")
    p.add_argument("--capacidade", type=int, default=64,
                   help="capacidade da lista de pedidos (buffer limitado)")
    p.add_argument("--trabalho", type=int, default=40,
                   help="intensidade de CPU por operacao (iteracoes)")
    p.add_argument("--io", type=float, default=0.0,
                   help="segundos de espera de E/S simulada por operacao")
    p.add_argument("--inseguro", action="store_true",
                   help="desativa a sincronizacao do contador (gera race condition)")
    p.add_argument("--janela-race", type=int, default=200,
                   help="tamanho da janela que evidencia a race condition")
    p.add_argument("--deadlock-demo", action="store_true",
                   help="usa ordem de travas invertida (gera deadlock proposital)")
    p.add_argument("--json", action="store_true",
                   help="imprime o resultado em JSON (para automacao)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)

    if not tem_psutil():
        print("[aviso] psutil nao instalado: metricas de CPU/memoria virao zeradas.",
              file=sys.stderr)

    ambiente = detectar_ambiente()

    if args.deadlock_demo:
        print("[info] Modo DEADLOCK-DEMO: ordem de aquisicao de travas invertida.",
              file=sys.stderr)
    if args.inseguro:
        print("[info] Modo INSEGURO: contador sem sincronizacao (race condition).",
              file=sys.stderr)

    resultado = executar(
        modo=args.modo,
        operacoes=args.operacoes,
        n_threads=args.threads,
        capacidade=args.capacidade,
        trabalho=args.trabalho,
        io=args.io,
        seguro=not args.inseguro,
        janela_race=args.janela_race,
        deadlock_demo=args.deadlock_demo,
        ambiente=ambiente,
    )

    if args.json:
        print(json.dumps(resultado.como_dict(), ensure_ascii=False))
    else:
        imprimir_resultado(resultado)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
