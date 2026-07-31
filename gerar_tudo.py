"""Pipeline completo: experimentos -> graficos -> diagrama -> relatorio PDF.

Executa, em sequencia, tudo o que e necessario para produzir os entregaveis a
partir do zero (exceto os dados de Docker, gerados por
'docker compose run --rm experimentos').

Uso:
    python gerar_tudo.py            # matriz completa
    python gerar_tudo.py --rapido   # matriz reduzida (demonstracao rapida)
"""

from __future__ import annotations

import sys


def main() -> int:
    rapido = "--rapido" in sys.argv

    from experimentos.run_experiments import executar_suite
    from src.main import detectar_ambiente
    import os

    ambiente = detectar_ambiente()
    saida = os.path.join("results", f"resultados_{ambiente}.csv")

    print(">> [1/4] Executando experimentos ...")
    executar_suite(rapido=rapido, saida=saida)

    print(">> [2/4] Gerando diagrama de arquitetura ...")
    from graficos.diagrama import gerar as gerar_diagrama
    gerar_diagrama()

    print(">> [3/4] Gerando graficos ...")
    from graficos.gerar_graficos import main as gerar_graficos
    gerar_graficos()

    print(">> [4/4] Gerando relatorio PDF ...")
    try:
        from relatorio.gerar_relatorio import main as gerar_relatorio
        gerar_relatorio()
    except ImportError:
        print("   (reportlab nao instalado - pulei o PDF. "
              "Rode: pip install reportlab)")

    print(">> Concluido! Veja results/ e relatorio/Relatorio.pdf")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
