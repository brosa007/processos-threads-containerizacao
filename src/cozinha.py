"""Orquestracao da simulacao do restaurante.

Implementa os tres modos de execucao e retorna um objeto `Resultado` com todas
as metricas exigidas pela atividade:

    sequencial -> um unico fluxo, sem concorrencia (linha de base / baseline)
    threads    -> produtor/consumidor com lista compartilhada + SEMAFOROS
    processos  -> multiplos processos (paralelismo real, contorna o GIL)

Tambem cuida da deteccao de DEADLOCK (via monitor watchdog) e de
RACE CONDITION (comparando o contador final com o valor esperado).
"""

from __future__ import annotations

import multiprocessing
import sys
import threading
import time
from dataclasses import dataclass, asdict

from .lista_pedidos import ListaPedidos
from .metrics import AmostradorRecursos
from .pedido import Pedido, SENTINELA
from .trabalho import executar_operacao, worker_processo


# ---------------------------------------------------------------------- #
# Estrutura de resultado                                                  #
# ---------------------------------------------------------------------- #
@dataclass
class Resultado:
    modo: str
    threads: int
    operacoes: int
    operacoes_esperadas: int
    tempo_s: float
    ops_por_segundo: float
    cpu_medio: float
    cpu_pico: float
    memoria_mb: float
    deadlock: bool
    race_condition: bool
    ambiente: str = "nativo"
    trabalho: int = 0
    io: float = 0.0

    def como_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------------- #
# Monitor / watchdog de DEADLOCK                                          #
# ---------------------------------------------------------------------- #
class MonitorDeadlock(threading.Thread):
    """Detecta ausencia de progresso (possivel deadlock).

    Se o contador de pedidos preparados nao avancar por `timeout` segundos
    enquanto ainda ha trabalho pendente, sinaliza deadlock.
    """

    def __init__(self, lista: ListaPedidos, operacoes: int,
                 timeout: float = 3.0, intervalo: float = 0.5):
        super().__init__(daemon=True)
        self.lista = lista
        self.operacoes = operacoes
        self.timeout = timeout
        self.intervalo = intervalo
        self.deadlock_detectado = False
        self._parar = threading.Event()

    def run(self) -> None:
        ultimo = -1
        estagnado = 0.0
        while not self._parar.is_set():
            atual = self.lista.contador
            if atual == ultimo and atual < self.operacoes:
                estagnado += self.intervalo
                if estagnado >= self.timeout:
                    self.deadlock_detectado = True
                    return
            else:
                estagnado = 0.0
                ultimo = atual
            time.sleep(self.intervalo)

    def parar(self) -> None:
        self._parar.set()


# ---------------------------------------------------------------------- #
# MODO 1: SEQUENCIAL (linha de base)                                      #
# ---------------------------------------------------------------------- #
def executar_sequencial(operacoes: int, trabalho: int, io: float) -> int:
    contador = 0
    for pid in range(operacoes):
        executar_operacao(pid, trabalho, io)
        contador += 1
    return contador


# ---------------------------------------------------------------------- #
# MODO 2: THREADS (produtor/consumidor + semaforos)                       #
# ---------------------------------------------------------------------- #
def executar_threads(operacoes: int, n_threads: int, capacidade: int,
                     trabalho: int, io: float, lista: ListaPedidos,
                     deadlock_demo: bool = False) -> int:
    adicionar = lista.adicionar_deadlock if deadlock_demo else lista.adicionar
    remover = lista.remover_deadlock if deadlock_demo else lista.remover

    def produtor() -> None:
        for pid in range(operacoes):
            adicionar(Pedido(id=pid, mesa=pid % 20, prato=pid % 8))
        # uma sentinela por cozinheiro -> encerra todos os consumidores
        for _ in range(n_threads):
            adicionar(SENTINELA)

    def consumidor() -> None:
        while True:
            pedido = remover()
            if pedido is SENTINELA:
                break
            executar_operacao(pedido.id, trabalho, io)
            lista.registrar_preparo()

    # daemon=True garante que o interpretador consiga encerrar mesmo se a
    # thread ficar presa (essencial no modo deadlock-demo).
    t_produtor = threading.Thread(target=produtor, name="garcom", daemon=True)
    consumidores = [
        threading.Thread(target=consumidor, name=f"cozinheiro-{i}", daemon=True)
        for i in range(n_threads)
    ]

    t_produtor.start()
    for c in consumidores:
        c.start()

    if deadlock_demo:
        # No modo deadlock as threads podem travar; nao damos join eterno.
        t_produtor.join(timeout=5.0)
        for c in consumidores:
            c.join(timeout=0.1)
    else:
        t_produtor.join()
        for c in consumidores:
            c.join()

    return lista.contador


# ---------------------------------------------------------------------- #
# MODO 3: PROCESSOS (paralelismo real)                                    #
# ---------------------------------------------------------------------- #
def executar_processos(operacoes: int, n_processos: int,
                       trabalho: int, io: float) -> int:
    # Divide os pedidos em N intervalos contiguos (um por processo).
    tamanho = operacoes // n_processos
    tarefas = []
    inicio = 0
    for i in range(n_processos):
        fim = operacoes if i == n_processos - 1 else inicio + tamanho
        tarefas.append((inicio, fim, trabalho, io))
        inicio = fim

    with multiprocessing.Pool(processes=n_processos) as pool:
        parciais = pool.map(worker_processo, tarefas)

    return sum(parciais)


# ---------------------------------------------------------------------- #
# Ponto de entrada unico: executa um modo e coleta metricas              #
# ---------------------------------------------------------------------- #
def executar(modo: str, operacoes: int, n_threads: int, capacidade: int,
             trabalho: int, io: float, seguro: bool = True,
             janela_race: int = 0, deadlock_demo: bool = False,
             ambiente: str = "nativo") -> Resultado:
    """Executa a simulacao no modo escolhido e devolve as metricas."""

    incluir_filhos = (modo == "processos")
    amostrador = AmostradorRecursos(intervalo=0.05, incluir_filhos=incluir_filhos)

    lista = None
    monitor = None
    deadlock = False

    amostrador.start()
    inicio = time.perf_counter()

    if modo == "sequencial":
        preparados = executar_sequencial(operacoes, trabalho, io)

    elif modo == "threads":
        lista = ListaPedidos(capacidade, seguro=seguro, janela_race=janela_race)
        monitor = MonitorDeadlock(lista, operacoes)
        monitor.start()

        # No modo INSEGURO reduzimos o intervalo de troca de threads do CPython
        # (padrao: 5 ms). Sem isso, a janela da condicao de corrida quase nunca
        # coincide com um ponto de preempcao e a race NAO se manifesta -- o
        # programa reportaria "Race condition: NAO" mesmo com o codigo errado.
        # Restauramos o valor original ao final para nao afetar outros modos.
        switch_original = sys.getswitchinterval()
        if not seguro:
            sys.setswitchinterval(1e-6)
        try:
            preparados = executar_threads(
                operacoes, n_threads, capacidade, trabalho, io, lista,
                deadlock_demo=deadlock_demo,
            )
        finally:
            sys.setswitchinterval(switch_original)

        monitor.parar()
        deadlock = monitor.deadlock_detectado

    elif modo == "processos":
        preparados = executar_processos(operacoes, n_threads, trabalho, io)

    else:
        raise ValueError(f"Modo desconhecido: {modo!r}")

    tempo = time.perf_counter() - inicio
    amostrador.parar()
    amostrador.join(timeout=1.0)

    # -- deteccao de RACE CONDITION ------------------------------------- #
    # Se o numero de pedidos efetivamente preparados difere do esperado,
    # houve perda de atualizacao (lost update) -> condicao de corrida.
    if modo == "threads":
        preparados = lista.contador
    race = (preparados != operacoes) and not deadlock

    # numero de fluxos concorrentes reportado
    if modo == "sequencial":
        fluxos = 1
    else:
        fluxos = n_threads

    return Resultado(
        modo=modo,
        threads=fluxos,
        operacoes=preparados,
        operacoes_esperadas=operacoes,
        tempo_s=tempo,
        ops_por_segundo=(preparados / tempo) if tempo > 0 else 0.0,
        cpu_medio=amostrador.cpu_medio,
        cpu_pico=amostrador.cpu_pico,
        memoria_mb=amostrador.mem_pico_mb,
        deadlock=deadlock,
        race_condition=race,
        ambiente=ambiente,
        trabalho=trabalho,
        io=io,
    )
