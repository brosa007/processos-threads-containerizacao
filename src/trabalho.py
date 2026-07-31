"""Workload de 'preparar o prato'.

A funcao `preparar_prato` e usada IGUALMENTE por todos os modos (sequencial,
threads e processos), garantindo que a comparacao de desempenho seja justa:
a unica diferenca entre os experimentos e a forma de concorrencia, nunca o
trabalho realizado por operacao.

O trabalho e uma pequena computacao de CPU deterministica (um gerador
congruente linear). Isso torna o workload:
    - reprodutivel (mesma entrada -> mesma saida);
    - ligado a CPU (CPU-bound), o que evidencia o efeito do GIL do Python
      quando se usam threads.

Opcionalmente, `io` simula espera de E/S (forno, entrega) com `time.sleep`,
cenario em que as threads mostram ganho real mesmo com o GIL.
"""

import time


def preparar_prato(pedido_id: int, trabalho: int) -> int:
    """Simula o preparo de um prato: trabalho de CPU deterministico.

    Args:
        pedido_id: identificador do pedido (semente da computacao).
        trabalho:  numero de iteracoes (intensidade de CPU por operacao).

    Returns:
        Um 'checksum' inteiro (impede que o interpretador otimize o laco).
    """
    checksum = pedido_id & 0xFFFF
    for i in range(trabalho):
        checksum = (checksum * 1103515245 + 12345 + i) & 0x7FFFFFFF
    return checksum


def executar_operacao(pedido_id: int, trabalho: int, io: float) -> int:
    """Executa uma unica operacao (preparo de prato + eventual espera de E/S)."""
    resultado = preparar_prato(pedido_id, trabalho)
    if io > 0:
        time.sleep(io)
    return resultado


# ---------------------------------------------------------------------- #
# Funcao de nivel de modulo usada pelos PROCESSOS (precisa ser picklable  #
# no Windows, que usa 'spawn'). Cada processo prepara um intervalo de     #
# pedidos [inicio, fim) e devolve quantos preparou.                       #
# ---------------------------------------------------------------------- #
def worker_processo(args) -> int:
    inicio, fim, trabalho, io = args
    preparados = 0
    for pid in range(inicio, fim):
        executar_operacao(pid, trabalho, io)
        preparados += 1
    return preparados
