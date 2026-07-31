"""Recurso compartilhado: a LISTA DE PEDIDOS (buffer limitado).

Este e o coracao do problema classico *produtor/consumidor* resolvido com
SEMAFOROS:

    - garcons (produtores) colocam pedidos na lista;
    - cozinheiros (consumidores) retiram pedidos para prepara-los.

Tres mecanismos de sincronizacao protegem o recurso:

    vazio  (Semaphore, inicia em `capacidade`)
        conta quantas VAGAS livres existem no buffer. O produtor faz
        `acquire()` antes de inserir; o consumidor faz `release()` depois de
        remover. Impede o produtor de escrever num buffer cheio.

    cheio  (Semaphore, inicia em 0)
        conta quantos PEDIDOS existem no buffer. O consumidor faz `acquire()`
        antes de remover; o produtor faz `release()` depois de inserir. Impede
        o consumidor de ler de um buffer vazio.

    mutex  (Lock / semaforo binario)
        garante EXCLUSAO MUTUA no acesso a estrutura interna (o deque), pois
        varios produtores/consumidores podem mexer no buffer ao mesmo tempo.

A ordem de aquisicao (contador -> mutex) e sempre a mesma para produtores e
consumidores, o que evita espera circular e, portanto, DEADLOCK.
"""

from __future__ import annotations

import threading
import time
from collections import deque

from .pedido import Pedido, SENTINELA


class ListaPedidos:
    """Buffer limitado (bounded buffer) sincronizado por semaforos."""

    def __init__(self, capacidade: int, seguro: bool = True, janela_race: int = 0):
        self._buffer: deque[Pedido] = deque()
        self.capacidade = capacidade

        # --- semaforos do produtor/consumidor ---
        self._vazio = threading.Semaphore(capacidade)  # vagas livres
        self._cheio = threading.Semaphore(0)           # pedidos disponiveis
        self._mutex = threading.Lock()                 # exclusao mutua no deque

        # --- contador de pedidos preparados (recurso compartilhado extra) ---
        # Serve para demonstrar (e detectar) RACE CONDITION.
        self.contador = 0
        self._lock_contador = threading.Lock()
        self.seguro = seguro          # True  -> incremento protegido
        self._janela = janela_race    # alarga a janela da condicao de corrida

    # ------------------------------------------------------------------ #
    # Operacoes do PRODUTOR / CONSUMIDOR (ordem correta -> sem deadlock)  #
    # ------------------------------------------------------------------ #
    def adicionar(self, pedido: Pedido) -> None:
        """Insere um pedido (chamado pelos garcons/produtor)."""
        self._vazio.acquire()          # espera haver vaga
        with self._mutex:              # regiao critica
            self._buffer.append(pedido)
        self._cheio.release()          # avisa que ha +1 pedido

    def remover(self) -> Pedido:
        """Retira um pedido (chamado pelos cozinheiros/consumidores)."""
        self._cheio.acquire()          # espera haver pedido
        with self._mutex:              # regiao critica
            pedido = self._buffer.popleft()
        self._vazio.release()          # avisa que abriu +1 vaga
        return pedido

    # ------------------------------------------------------------------ #
    # Contador de pedidos preparados                                     #
    # ------------------------------------------------------------------ #
    def registrar_preparo(self) -> None:
        """Incrementa o contador de pedidos preparados.

        Modo SEGURO: incremento protegido por lock -> sem perda de atualizacao.
        Modo INSEGURO: leitura-modificacao-escrita sem protecao. Com varias
        threads, o GIL pode trocar de contexto entre a leitura e a escrita,
        gerando 'lost updates' -> RACE CONDITION detectavel ao final.
        """
        if self.seguro:
            with self._lock_contador:
                self.contador += 1
        else:
            valor = self.contador            # leitura
            # Janela artificial entre a leitura e a escrita.
            #
            # ATENCAO (ponto sutil): um laco de N iteracoes NAO garante a troca
            # de contexto. O CPython nao preempta por numero de instrucoes, e
            # sim por TEMPO -- a cada `sys.getswitchinterval()` segundos (5 ms
            # por padrao). Um laco de algumas centenas de iteracoes dura
            # microssegundos e quase nunca cai dentro de um ponto de troca.
            #
            # Por isso o modo inseguro tambem reduz o switch interval (ver
            # `cozinha.executar`) e chama time.sleep(0), que forca a liberacao
            # imediata do GIL DENTRO da regiao critica. Assim a perda de
            # atualizacoes (lost update) passa a ser reproduzivel.
            for _ in range(self._janela):
                pass
            time.sleep(0)                    # cede o GIL no meio do RMW
            self.contador = valor + 1        # escrita (pode sobrescrever)

    # ------------------------------------------------------------------ #
    # Variante PROPOSITALMENTE ERRADA para demonstrar DEADLOCK            #
    # (ordem de aquisicao invertida: mutex ANTES do semaforo de contagem) #
    # ------------------------------------------------------------------ #
    def adicionar_deadlock(self, pedido: Pedido) -> None:
        self._mutex.acquire()          # pega o mutex primeiro (ERRADO)
        self._vazio.acquire()          # ...e so depois espera vaga -> trava
        self._buffer.append(pedido)
        self._cheio.release()
        self._mutex.release()

    def remover_deadlock(self) -> Pedido:
        self._mutex.acquire()          # pega o mutex primeiro (ERRADO)
        self._cheio.acquire()          # ...e so depois espera pedido -> trava
        pedido = self._buffer.popleft()
        self._vazio.release()
        self._mutex.release()
        return pedido
