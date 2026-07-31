"""Gera o diagrama de arquitetura/fluxo da aplicacao (para o relatorio).

Reproduz a estrutura obrigatoria da atividade:

    Usuario -> Processo Principal -> Multiplas Threads -> Recurso Compartilhado
            -> Resultado

destacando o papel dos SEMAFOROS (vazio / cheio / mutex) na lista de pedidos.
"""

from __future__ import annotations

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

RESULTS_DIR = "results"


def _caixa(ax, xy, w, h, texto, cor, fs=10, cor_texto="white"):
    x, y = xy
    caixa = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                           linewidth=1.5, edgecolor="#333333", facecolor=cor)
    ax.add_patch(caixa)
    ax.text(x + w / 2, y + h / 2, texto, ha="center", va="center",
            fontsize=fs, color=cor_texto, weight="bold", wrap=True)


def _seta(ax, p1, p2):
    seta = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=18,
                           linewidth=1.8, color="#333333")
    ax.add_patch(seta)


def gerar() -> str:
    fig, ax = plt.subplots(figsize=(7.5, 9.5))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 13)
    ax.axis("off")

    cx = 5.0        # centro horizontal
    lw = 4.6        # largura padrao
    lh = 0.9        # altura padrao

    # --- pilha vertical de blocos ---
    _caixa(ax, (cx - lw / 2, 11.6), lw, lh, "USUARIO\n(parametros da execucao)", "#4C72B0")
    _caixa(ax, (cx - lw / 2, 10.0), lw, lh, "PROCESSO PRINCIPAL\n(src/main.py - CLI)", "#4C72B0")
    _caixa(ax, (cx - lw / 2, 8.4), lw, lh, "ORQUESTRADOR\n(src/cozinha.py)", "#8172B3")

    # produtor
    _caixa(ax, (0.4, 6.6), 3.4, 1.0, "GARCOM (produtor)\ngera pedidos", "#DD8452", fs=9)
    # consumidores (threads)
    _caixa(ax, (5.8, 6.9), 3.8, 0.55, "COZINHEIRO 1 (thread)", "#DD8452", fs=8)
    _caixa(ax, (5.8, 6.25), 3.8, 0.55, "COZINHEIRO 2 (thread)", "#DD8452", fs=8)
    _caixa(ax, (5.8, 5.6), 3.8, 0.55, "COZINHEIRO N (thread)", "#DD8452", fs=8)

    # recurso compartilhado
    _caixa(ax, (cx - lw / 2, 3.7), lw, 1.4,
           "RECURSO COMPARTILHADO\nLISTA DE PEDIDOS (buffer limitado)\n"
           "Semaforos: vazio | cheio | mutex", "#55A868", fs=9)

    # resultado
    _caixa(ax, (cx - lw / 2, 1.9), lw, 1.1,
           "RESULTADO / METRICAS\ntempo, ops/s, CPU, memoria,\ndeadlock, race condition", "#C44E52", fs=9)

    # --- setas do fluxo principal ---
    _seta(ax, (cx, 11.6), (cx, 10.9))
    _seta(ax, (cx, 10.0), (cx, 9.3))
    _seta(ax, (cx, 8.4), (2.1, 7.6))     # -> garcom
    _seta(ax, (cx, 8.4), (7.7, 7.45))    # -> cozinheiros

    # garcom -> recurso (adicionar)
    _seta(ax, (2.1, 6.6), (cx - 1.0, 5.1))
    # recurso -> cozinheiros (remover)
    _seta(ax, (7.0, 5.6), (7.4, 5.1))
    _seta(ax, (7.4, 5.1), (cx + 1.2, 5.1))
    # cozinheiros -> recurso e recurso -> resultado
    _seta(ax, (cx, 3.7), (cx, 3.0))

    # rotulos nas setas
    ax.text(2.5, 5.9, "adicionar()\n(vazio->mutex->cheio)", fontsize=7.5,
            ha="center", color="#555")
    ax.text(8.2, 5.35, "remover()\n(cheio->mutex->vazio)", fontsize=7.5,
            ha="center", color="#555")

    ax.set_title("Arquitetura e fluxo - Restaurante Concorrente",
                 fontsize=13, weight="bold", pad=12)

    os.makedirs(RESULTS_DIR, exist_ok=True)
    caminho = os.path.join(RESULTS_DIR, "diagrama_arquitetura.png")
    fig.tight_layout()
    fig.savefig(caminho, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"  gerado: {caminho}")
    return caminho


if __name__ == "__main__":
    gerar()
