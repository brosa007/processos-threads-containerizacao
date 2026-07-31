# 🎙️ Roteiro de fala — gravação da demo (≤ 1 min)

> Antes de gravar: rode `python -m pip install -r requirements.txt` para o
> psutil funcionar (senão CPU/memória saem zeradas no vídeo).
>
> Deixe este arquivo aberto do lado do terminal. Fale a frase correspondente
> assim que o bloco daquele número aparecer na tela, enquanto o
> `bash demo_video.sh` está rodando.

---

## Antes de rodar o script (0:00–0:08) — Apresentação

Abra o diagrama já antes de começar a gravar, para não perder tempo:

```bash
start results/diagrama_arquitetura.png
```

Com o diagrama na tela, fale:

> "Restaurante Concorrente: um problema clássico de produtor/consumidor com
> semáforos, em Python. Clientes geram pedidos, e cozinheiros — que são
> threads ou processos — os preparam a partir de uma lista compartilhada,
> protegida por semáforos de vazio, cheio e mutex."

Agora rode:

```bash
bash demo_video.sh
```

---

## 1/5 — SEQUENCIAL (linha de base)

> "Primeiro, o modo sequencial: nenhuma concorrência, só um laço processando
> os pedidos um a um. Essa é a nossa linha de base de tempo e ops por
> segundo."

## 2/5 — CONCORRENTE (8 threads)

> "Agora com 8 threads no mesmo recurso compartilhado. Para trabalho de CPU,
> as threads sofrem com o GIL do Python — repare que o tempo não melhora, e
> pode até piorar em relação ao sequencial. Processos, que rodam em núcleos
> separados, é que trariam ganho real aqui."

## 3/5 — SEM SINCRONIZAÇÃO (race condition)

> "Aqui desligamos a trava do contador de propósito. O programa detecta a
> race condition sozinho — Race condition: SIM — porque várias threads
> escrevem no mesmo contador ao mesmo tempo e atualizações se perdem."

## 4/5 — TRAVAS INVERTIDAS (deadlock)

> "Agora invertemos a ordem de aquisição das travas de propósito. Um monitor
> watchdog detecta que as threads pararam de progredir e reporta
> Deadlock: SIM. A espera de alguns segundos é o timeout do watchdog, não é
> travamento."

## 5/5 — DOCKER

> "Por fim, a mesma aplicação rodando dentro de um container Docker — repare
> que o campo Ambiente agora aparece como docker."

## RESULTADOS (gráficos e relatório)

Abra também estas duas imagens **antes** de começar a gravar (deixe as
janelas minimizadas e só alterne com Alt+Tab na hora):

```bash
start results/grafico_escala_threads.png
```

```bash
start results/grafico_io.png
```

Quando chegar nessa parte do vídeo, alterne (Alt+Tab) para essas janelas e
fale:

> "Os gráficos de desempenho são gerados automaticamente a partir dos
> experimentos, e o relatório em PDF consolida todos os resultados.
> Obrigado!"
