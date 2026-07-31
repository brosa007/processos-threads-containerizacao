"""Coleta de metricas de desempenho: tempo, uso de CPU e uso de memoria.

O `AmostradorRecursos` roda numa thread separada e, a cada intervalo, amostra:
    - o uso de CPU (%) do processo (e, opcionalmente, dos processos filhos);
    - a memoria residente (RSS), guardando o pico.

Para o modo 'processos', `incluir_filhos=True` soma o consumo dos workers
filhos, permitindo enxergar o paralelismo real (CPU% pode passar de 100%).
"""

from __future__ import annotations

import os
import threading
import time

try:
    import psutil
    _TEM_PSUTIL = True
except ImportError:  # pragma: no cover - fallback caso a lib nao exista
    _TEM_PSUTIL = False


# Teto fisico do uso de CPU: um processo (com filhos) nao pode consumir mais do
# que 100% x numero de nucleos. Amostras acima disso sao artefato de medicao
# (delta de tempo minusculo entre duas leituras) e devem ser descartadas.
_NUCLEOS = os.cpu_count() or 1
_TETO_CPU = 100.0 * _NUCLEOS * 1.10   # 10% de folga para ruido de arredondamento


class AmostradorRecursos(threading.Thread):
    """Amostra CPU e memoria do processo em segundo plano."""

    def __init__(self, intervalo: float = 0.05, incluir_filhos: bool = False):
        super().__init__(daemon=True)
        self.intervalo = intervalo
        self.incluir_filhos = incluir_filhos
        self._parar = threading.Event()

        self.amostras_cpu: list[float] = []
        self.mem_pico_bytes: int = 0

        if _TEM_PSUTIL:
            self._proc = psutil.Process()
            self._filhos: dict[int, "psutil.Process"] = {}
        else:
            self._proc = None

    # -- coleta de uma amostra ------------------------------------------ #
    def _amostrar(self) -> None:
        cpu = self._proc.cpu_percent(None)
        mem = self._proc.memory_info().rss

        if self.incluir_filhos:
            for filho in self._proc.children(recursive=True):
                try:
                    mem += filho.memory_info().rss
                    if filho.pid not in self._filhos:
                        # A primeira leitura de um filho e apenas 'prime':
                        # psutil precisa de duas leituras para calcular o
                        # percentual, e a primeira devolveria o acumulado desde
                        # a criacao do processo (valor inutil, e enorme).
                        filho.cpu_percent(None)
                        self._filhos[filho.pid] = filho
                    else:
                        cpu += filho.cpu_percent(None)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

        # Descarta amostras fisicamente impossiveis (> 100% x nucleos). Elas
        # ocorrem quando o intervalo entre duas leituras de cpu_percent e
        # proximo de zero, o que inflaria a media (ja se observou 2.700% num
        # host de 1 nucleo antes desta correcao).
        if 0.0 <= cpu <= _TETO_CPU:
            self.amostras_cpu.append(cpu)
        self.mem_pico_bytes = max(self.mem_pico_bytes, mem)

    def run(self) -> None:
        if self._proc is None:
            return
        # 'Prime' feito AQUI (e nao no __init__): cpu_percent(None) mede o
        # consumo desde a chamada anterior. Se o prime ficasse no construtor, a
        # primeira amostra teria um delta de tempo quase nulo e produziria um
        # percentual absurdo. Primamos e esperamos um intervalo completo antes
        # da primeira leitura valida.
        try:
            self._proc.cpu_percent(None)
        except Exception:
            pass
        if self._parar.wait(self.intervalo):
            return

        while not self._parar.is_set():
            try:
                self._amostrar()
            except Exception:
                pass
            time.sleep(self.intervalo)

    def parar(self) -> None:
        self._parar.set()

    # -- resultados ----------------------------------------------------- #
    @property
    def cpu_medio(self) -> float:
        # Media sobre TODAS as amostras validas. Filtrar os zeros (como se fazia
        # antes) descartava periodos de ociosidade reais e enviesava a media
        # para cima, superestimando o uso de CPU.
        if not self.amostras_cpu:
            return 0.0
        return sum(self.amostras_cpu) / len(self.amostras_cpu)

    @property
    def n_amostras(self) -> int:
        return len(self.amostras_cpu)

    @property
    def cpu_pico(self) -> float:
        return max(self.amostras_cpu) if self.amostras_cpu else 0.0

    @property
    def mem_pico_mb(self) -> float:
        return self.mem_pico_bytes / (1024 * 1024)


def tem_psutil() -> bool:
    return _TEM_PSUTIL
