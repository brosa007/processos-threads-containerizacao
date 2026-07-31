> ## ⚡ Forma recomendada de gravar
>
> Não digite os comandos durante a gravação — em 60 segundos não dá tempo,
> e qualquer erro de digitação queima a tomada. Use o script pronto:
>
> ```bash
> bash demo_video.sh          # ~40 s, cobre os 5 itens exigidos
> bash demo_video.sh 500000   # mais carga, se a máquina for rápida
> PAUSA=2 bash demo_video.sh  # ritmo mais acelerado
> ```
>
> Ele executa, nesta ordem: sequencial → 8 threads no recurso compartilhado
> → race condition → deadlock → Docker → listagem dos resultados.
> É exatamente a sequência que o enunciado pede.
>
> **Pré-requisito:** a imagem já construída (`docker build -t restaurante-concorrente .`).
>
> **Gravação:** Windows → `Win+G` (Xbox Game Bar). macOS → `Cmd+Shift+5`.
> Maximize o terminal e aumente a fonte antes de começar.

# 🎬 Roteiro do vídeo de demonstração (máximo 1 minuto)

Grave a tela (ex.: OBS, Xbox Game Bar `Win+G`, ou ScreenToGif) executando os
comandos abaixo. O tempo total cabe em **60 segundos**. Fale ou legende cada etapa.

> Dica: deixe um terminal já aberto na pasta do projeto e os comandos prontos
> para colar. Prepare também o Docker Desktop já iniciado.

---

## ⏱️ 0:00–0:08 — Apresentação (tela + fala)
> "Restaurante Concorrente: produtor/consumidor com semáforos, em Python.
> Clientes geram pedidos, cozinheiros (threads) os preparam a partir de uma
> lista compartilhada."

Mostre rapidamente o diagrama: `results/diagrama_arquitetura.png`.

---

## ⏱️ 0:08–0:20 — Execução sequencial × concorrente (mostra a concorrência)
```bash
python -m src.main --modo sequencial --operacoes 1000000
python -m src.main --modo threads --threads 8 --operacoes 1000000
python -m src.main --modo processos --threads 8 --operacoes 1000000
```
> "Para trabalho de CPU, as threads sofrem com o GIL; os **processos** são
> várias vezes mais rápidos." (Aponte o campo **Tempo total** e **Ops/s**.)

---

## ⏱️ 0:20–0:32 — Ganho real das threads (E/S) + logs
```bash
python -m src.main --modo sequencial --operacoes 4000 --trabalho 0 --io 0.001
python -m src.main --modo threads --threads 16 --operacoes 4000 --trabalho 0 --io 0.001
```
> "Em tarefas de **E/S**, as threads escalam: aqui, ~15× mais rápido."

---

## ⏱️ 0:32–0:42 — Race condition e Deadlock (detecção)
```bash
python -m src.main --modo threads --threads 8 --operacoes 200000 --inseguro
python -m src.main --modo threads --threads 4 --operacoes 100000 --deadlock-demo
```
> "Sem sincronização, o programa **detecta a race condition** (Race: SIM) —
> das 200 mil operações, só ~25 mil são contabilizadas: as demais atualizações
> se perderam. Com a ordem de travas invertida, o monitor **detecta o deadlock**
> (Deadlock: SIM)."

> ⚠️ **Ensaie estes dois comandos antes de gravar.** O de deadlock leva ~5 s
> (é o timeout do watchdog) — não é travamento. Ambos foram verificados como
> reprodutíveis, mas confirme na sua máquina.

---

## ⏱️ 0:42–0:54 — Execução em Docker
```bash
docker build -t restaurante-concorrente .
docker run --rm restaurante-concorrente --modo threads --threads 8 --operacoes 100000
```
> "A mesma aplicação roda em container, rotulada como **Ambiente: docker**."

---

## ⏱️ 0:54–1:00 — Resultados (gráficos)
Abra `results/grafico_escala_threads.png` e `results/grafico_io.png`.
> "Os gráficos de desempenho são gerados automaticamente e o relatório em PDF
> consolida todos os resultados. Obrigado!"

---

## ✅ Checklist do que o vídeo deve mostrar (exigência da atividade)
- [x] Execução da aplicação
- [x] Concorrência em funcionamento (threads/processos)
- [x] Logs / saída com as métricas
- [x] Execução em Docker
- [x] Resultados obtidos (métricas e gráficos)
