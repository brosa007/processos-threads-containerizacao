# 🍽️ Restaurante Concorrente

Aplicação **concorrente** que simula a cozinha de um restaurante para demonstrar,
com medições reais, os **ganhos e as limitações** do uso de múltiplas threads.

- **Tema:** Restaurante
- **Recurso compartilhado:** Lista de pedidos (buffer limitado)
- **Problema clássico:** Produtor/Consumidor com **Semáforos**
- **Linguagem:** Python 3.12 · **Containerização:** Docker + Docker Compose

Clientes geram pedidos → colocados numa **lista compartilhada** → vários
**cozinheiros (threads)** retiram e preparam os pedidos → o acesso é coordenado
por **semáforos** (`vazio`, `cheio`, `mutex`).

```
Usuário → Processo Principal → Múltiplas Threads → Recurso Compartilhado → Resultado
```

---

## 📂 Estrutura do projeto

```
Atividade2/
├── src/
│   ├── main.py            # CLI (processo principal) — exibe todas as métricas
│   ├── cozinha.py         # orquestra os modos + detecção de deadlock/race
│   ├── lista_pedidos.py   # RECURSO COMPARTILHADO + SEMÁFOROS
│   ├── trabalho.py        # workload "preparar o prato"
│   ├── metrics.py         # coleta de CPU e memória (psutil)
│   └── pedido.py          # estrutura Pedido + sentinela
├── experimentos/run_experiments.py   # roda a matriz de experimentos → CSV
├── graficos/
│   ├── gerar_graficos.py  # gera os gráficos (matplotlib)
│   └── diagrama.py        # gera o diagrama de arquitetura
├── relatorio/gerar_relatorio.py      # gera o Relatorio.pdf (reportlab)
├── results/               # CSVs, gráficos e diagrama (gerados)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── VIDEO_ROTEIRO.md       # roteiro do vídeo de demonstração (≤ 1 min)
```

---

## 🚀 Como executar (nativo)

### 1. Instalar dependências

```bash
python -m pip install -r requirements.txt
```

### 2. Executar a aplicação

```bash
python -m src.main --modo threads --threads 8 --operacoes 100000
```

A aplicação exibe **todos** os indicadores exigidos:

```
==============================================
      RESTAURANTE CONCORRENTE - RESULTADO
==============================================
 Ambiente de execucao   : nativo
 Modo                   : threads
 Threads/processos      : 8
 Operacoes realizadas   : 100,000
 Tempo total            : 1.6630 s
 Operacoes por segundo  : 60,149.0 ops/s
 Uso de CPU (medio)     : 98.5 %
 Uso de CPU (pico)      : 145.0 %
 Memoria (pico RSS)     : 22.2 MB
 Deadlock               : NAO
 Race condition         : NAO
==============================================
```

### Principais opções da CLI

| Opção | Descrição | Padrão |
|---|---|---|
| `--modo` | `sequencial`, `threads` ou `processos` | `threads` |
| `--operacoes` | quantidade de pedidos a processar | `100000` |
| `--threads` | nº de cozinheiros (threads) ou processos | `8` |
| `--trabalho` | intensidade de CPU por operação (iterações) | `40` |
| `--io` | segundos de E/S simulada por operação | `0.0` |
| `--inseguro` | desativa a sincronização do contador → **race condition** | off |
| `--deadlock-demo` | inverte a ordem das travas → **deadlock** proposital | off |
| `--json` | imprime o resultado em JSON (automação) | off |

### Exemplos por experimento

```bash
# Experimento 1 — Sequencial (linha de base)
python -m src.main --modo sequencial --operacoes 100000

# Experimento 2 — Concorrente (threads + semáforos)
python -m src.main --modo threads --threads 8 --operacoes 100000

# Desafio extra — Paralelismo real com processos
python -m src.main --modo processos --threads 8 --operacoes 1000000

# Demonstrar RACE CONDITION (reproduz de forma determinística)
python -m src.main --modo threads --threads 8 --operacoes 200000 --inseguro

# Demonstrar DEADLOCK (e sua detecção)
python -m src.main --modo threads --threads 4 --operacoes 100000 --deadlock-demo

# Mostrar o GANHO das threads (workload de E/S)
python -m src.main --modo sequencial --operacoes 4000 --trabalho 0 --io 0.001
python -m src.main --modo threads --threads 16 --operacoes 4000 --trabalho 0 --io 0.001
```

---

## 🧪 Experimentos, gráficos e relatório

```bash
# 1) Rodar a matriz completa de experimentos (Suites A, B e C) → results/resultados_nativo.csv
python -m experimentos.run_experiments          # (--rapido para versão curta)

# 2) Gerar os gráficos e o diagrama
python -m graficos.gerar_graficos
python -m graficos.diagrama

# 3) Gerar o relatório em PDF (relatorio/Relatorio.pdf)
python -m pip install reportlab
python -m relatorio.gerar_relatorio
```

> Os experimentos cobrem: **Exp. 1** (sequencial), **Exp. 2** (threads),
> **Exp. 4** (carga: 10 mil / 100 mil / 1 milhão), variação do nº de workers,
> workload de E/S e evidência de race/deadlock. Para cada execução registram-se
> **tempo, ops/s, CPU e memória**.

### Suítes de experimentos

| Suíte | O que mede | Por que existe |
|---|---|---|
| **A** | carga 10k/100k/1M × sequencial, threads(1), threads(8), processos | Exp. 1, 2 e 4 |
| **B** | 1 → 16 workers, threads × processos | escalabilidade e ponto de saturação |
| **C** | workload de E/S, 1 → 32 threads | mostra *quando* threads valem a pena |
| **D** | com lock / sem lock / travas invertidas | evidência numérica de race e deadlock |

> **A linha `threads=1` da Suíte A não é redundante.** O modo sequencial é um
> laço puro: não passa pela fila nem pelos semáforos. Comparar "sequencial ×
> threads" mistura duas causas — custo de sincronização e GIL. A execução com
> **1 worker** usa a mesma fila sem nenhuma concorrência, isolando o custo da
> sincronização. A seção 5.3 do relatório faz essa decomposição.

### Ambiente descrito no relatório

O relatório descreve a máquina que **produziu os CSVs**, não a que gera o PDF.
Ajuste se necessário:

```bash
NUCLEOS_HOST=12 SO_NATIVO="Windows 11" python -m relatorio.gerar_relatorio
```

---

## 🐳 Como executar com Docker

> Requer o **Docker Desktop** em execução.

```bash
# Construir a imagem
docker build -t restaurante-concorrente .

# Executar a aplicação em container (modo threads)
docker run --rm restaurante-concorrente --modo threads --threads 8 --operacoes 100000

# Executar em outro modo
docker run --rm restaurante-concorrente --modo processos --operacoes 1000000

# Via docker-compose
docker compose run --rm app
docker compose run --rm app --modo sequencial --operacoes 100000
```

### Experimento 3 — Rodar a suite dentro do container (nativo × Docker)

```bash
# Gera results/resultados_docker.csv (volume compartilhado)
docker compose run --rm experimentos

# Depois, regenere gráficos e relatório para incluir a comparação nativo × Docker
python -m graficos.gerar_graficos
python -m relatorio.gerar_relatorio
```

---

## 📊 O que a aplicação mede e demonstra

| Indicador | Como é obtido |
|---|---|
| Tempo total de execução | `time.perf_counter()` |
| Nº de threads utilizadas | parâmetro `--threads` |
| Operações realizadas | contador de pedidos preparados |
| Operações por segundo | operações ÷ tempo |
| Uso de CPU (médio e pico) | `psutil` (inclui processos filhos no modo `processos`) |
| Uso de memória (pico RSS) | `psutil` |
| Ocorrência de **deadlock** | monitor *watchdog* de progresso |
| Ocorrência de **race condition** | comparação do contador final com o esperado |

### Principais achados

- **CPU-bound:** por causa do **GIL** do CPython, as *threads* **não** paralelizam e
  podem ficar mais lentas que o sequencial; **processos** exploram os múltiplos núcleos.
- **I/O-bound:** as *threads* escalam quase linearmente (ganho de **~29×** com 32 threads).
- **Sincronização:** o uso correto de semáforos evita *deadlock*; proteger o
  contador com *lock* elimina a *race condition*.
- **Decomposição do custo:** a maior parte da perda do modo `threads` em CPU-bound
  vem da **fila/semáforos**, não do GIL — ver Tabela 2 do relatório.

### Nota sobre a reprodutibilidade da race condition

O CPython **não** alterna threads por número de instruções, e sim por **tempo**
(`sys.getswitchinterval()`, 5 ms por padrão). Como a janela entre a leitura e a
escrita do contador dura microssegundos, a condição de corrida quase nunca cai
num ponto de preempção — o programa podia reportar `Race condition: NAO` mesmo
com o código comprovadamente errado.

Por isso o modo `--inseguro` reduz o switch interval e cede o GIL dentro da
região crítica (`time.sleep(0)`). Isso **não cria** o defeito: apenas amplia a
janela em que ele já existia. É exatamente o que torna esse tipo de bug perigoso
em produção — ele aparece raramente e sob carga.

### Nota sobre a medição de CPU

`psutil.cpu_percent(None)` mede o consumo desde a chamada anterior. Se a
"primagem" ficar longe da primeira amostra real, o delta de tempo é quase nulo e
o percentual explode (chegamos a observar **2721%** num host de 1 núcleo). O
amostrador agora prima dentro da própria thread, espera um intervalo completo
antes da primeira leitura e descarta amostras acima do teto físico
(100% × nº de núcleos).

---

## ⚙️ Requisitos

- Python 3.12+
- `psutil`, `matplotlib` (aplicação e gráficos) — ver `requirements.txt`
- `reportlab` (apenas para gerar o PDF)
- Docker + Docker Compose (apenas para o Experimento 3)
