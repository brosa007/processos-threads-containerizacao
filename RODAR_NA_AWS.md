# Runbook — executar os experimentos na VM da AWS

Objetivo: gerar `results/resultados_nativo.csv`, `results/resultados_docker.csv`,
os gráficos e o `Relatorio.pdf` com dados limpos e defensáveis.

---

## 0. Escolha da instância — **isto decide se o trabalho faz sentido**

A conclusão central do relatório ("processos paralelizam, threads não") **só
aparece com múltiplos núcleos**. Numa instância de 1 vCPU o modo `processos`
não mostra ganho nenhum e o relatório passa a contradizer o próprio texto.

Além disso, as instâncias da família **`t` (t2/t3/t3a/t4g) são burstable**: elas
acumulam créditos de CPU e, sob carga sustentada, são **throttled**. Como o
experimento mede tempo de execução, o throttling corrompe as medições no meio
da suíte — e o efeito aparece justamente nas cargas de 1 milhão, as mais longas.

| | Recomendação |
|---|---|
| **Use** | `c6i.2xlarge` (8 vCPU) ou `m6i.2xlarge` (8 vCPU / 32 GB) |
| Alternativa mais barata | `c6i.xlarge` (4 vCPU) — ainda funciona |
| **Evite** | qualquer `t2.*` / `t3.*` / `t4g.*` (burstable) e qualquer 1–2 vCPU |
| AMI | **Ubuntu Server 24.04 LTS** (já vem com Python 3.12) |
| Disco | 20 GB gp3 |
| Security group | só SSH (porta 22) a partir do seu IP |

> `c6i.2xlarge` custa cerca de US$ 0,34/hora em us-east-1. A suíte inteira roda
> em ~15 min. **Termine a instância ao final** — não basta parar.

Se escolher 4 vCPU em vez de 8, use `NUCLEOS_HOST=4` no passo 6.

---

## 1. Conectar e preparar o sistema

```bash
ssh -i sua-chave.pem ubuntu@<IP-PUBLICO>

sudo apt update && sudo apt install -y python3-venv python3-pip unzip tmux
nproc          # confirme o número de vCPUs — anote, será usado no passo 6
```

**Abra um `tmux` antes de rodar qualquer coisa demorada.** Se o SSH cair no meio
da suíte, você perde a execução inteira:

```bash
tmux new -s exp
# (para voltar depois de uma queda: tmux attach -t exp)
```

---

## 2. Enviar o código

Do **seu computador**, não da VM:

```bash
scp -i sua-chave.pem Atividade2.zip ubuntu@<IP-PUBLICO>:~/
```

De volta na VM:

```bash
cd ~ && unzip -o Atividade2.zip && cd Atividade2
```

> Se o projeto estiver no GitHub do grupo, `git clone` também serve.

---

## 3. Ambiente Python

O Ubuntu 24.04 bloqueia `pip install` no Python do sistema (PEP 668). Use venv:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Confirme:

```bash
python -c "import psutil, matplotlib, reportlab; print('deps ok')"
python --version        # deve ser 3.12.x
```

---

## 4. Teste rápido (30 s) — antes de gastar tempo com a suíte cheia

```bash
python -m src.main --modo sequencial --operacoes 200000
python -m src.main --modo processos --threads 8 --operacoes 200000
python -m src.main --modo threads --threads 8 --operacoes 200000 --inseguro
python -m src.main --modo threads --threads 4 --operacoes 100000 --deadlock-demo
```

**Checklist do que você deve ver:**

- `processos` mais **rápido** que `sequencial` → o paralelismo está funcionando.
  Se não estiver, a instância tem poucos vCPUs: pare aqui e troque.
- `Uso de CPU (medio)` entre 0% e `100 × nproc`. Se passar disso, algo está errado.
- `--inseguro` → `Race condition : SIM`
- `--deadlock-demo` → `Deadlock : SIM` (leva ~5 s; é o timeout do watchdog, não travamento)

---

## 5. Suíte nativa

```bash
python -m experimentos.run_experiments
```

~8–12 min. Gera `results/resultados_nativo.csv` com as suítes A, B, C e D.

**Não use a máquina para mais nada enquanto isso roda.** Qualquer carga paralela
contamina as medições de tempo e CPU.

---

## 6. Docker

Instale (o pacote `docker.io` do apt **não** traz o `compose` v2):

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker            # aplica o grupo sem precisar deslogar
docker --version && docker compose version
```

Construa e rode a suíte dentro do container:

```bash
cd ~/Atividade2
docker build -t restaurante-concorrente .
docker compose run --rm experimentos
```

Se o Compose reclamar do `container_name`, use a forma direta (equivalente):

```bash
docker run --rm -v "$PWD/results:/app/results" \
  --entrypoint python restaurante-concorrente -m experimentos.run_experiments
```

O container escreve como root no volume. Devolva a posse dos arquivos:

```bash
sudo chown -R $USER:$USER results/
ls -la results/resultados_docker.csv
```

---

## 7. Gráficos e relatório

Agora que os **dois** CSVs existem:

```bash
source .venv/bin/activate
python -m graficos.gerar_graficos
python -m graficos.diagrama

NUCLEOS_HOST=8 SO_NATIVO="Ubuntu 24.04 (AWS EC2 c6i.2xlarge)" \
  python -m relatorio.gerar_relatorio
```

> Ajuste `NUCLEOS_HOST` para o valor real do `nproc` (passo 1) e o
> `SO_NATIVO` para a instância que você usou. Esses valores entram na
> descrição do ambiente (seção 5), na justificativa do número de threads
> (seção 7.1) **e** decidem qual texto o relatório usa na seção 5.6.

**Ganho importante de rodar tudo em Linux:** como o nativo e o container passam
a compartilhar o mesmo kernel, a comparação do Experimento 3 deixa de misturar
sistema operacional com containerização e passa a medir **de fato** o custo do
Docker. O relatório detecta isso automaticamente (pela variável `SO_NATIVO`) e
troca a ressalva metodológica por uma nota afirmando que a comparação agora é
válida. É um ponto forte para a apresentação — vale mencionar.

---

## 8. Conferir antes de baixar

```bash
column -s, -t results/resultados_nativo.csv | head -20
grep "^D," results/resultados_nativo.csv     # evidência de race e deadlock
```

O que precisa estar verdadeiro:

- coluna `cpu_medio` sempre entre `0` e `100 × nproc`
- suíte A com quatro linhas por carga: `sequencial`, `threads(1)`, `threads(8)`, `processos(8)`
- suíte D com `sem lock → race_condition=True` e `travas invertidas → deadlock=True`
- `processos` com tempo **menor** que `sequencial` nas cargas de 100 mil e 1 milhão

---

## 9. Trazer os resultados de volta

Do **seu computador**:

```bash
scp -i sua-chave.pem ubuntu@<IP-PUBLICO>:~/Atividade2/relatorio/Relatorio.pdf .
scp -i sua-chave.pem -r ubuntu@<IP-PUBLICO>:~/Atividade2/results .
```

---

## 10. Terminar a instância

```
Console EC2 → Instances → sua instância → Instance state → Terminate
```

Parar (*stop*) não zera a cobrança do disco EBS. **Terminate.**

---

## Atalho: tudo de uma vez (nativo)

`gerar_tudo.py` roda experimentos → diagrama → gráficos → PDF. Mas ele **não**
inclui a parte do Docker, então o PDF sairia sem a seção 5.6. Use assim:

```bash
python gerar_tudo.py                 # nativo
docker compose run --rm experimentos # docker
sudo chown -R $USER:$USER results/
NUCLEOS_HOST=8 SO_NATIVO="Ubuntu 24.04 (AWS EC2)" python -m relatorio.gerar_relatorio
```

---

## Se algo der errado

| Sintoma | Causa provável |
|---|---|
| `externally-managed-environment` no pip | esqueceu de ativar o venv (passo 3) |
| `processos` não é mais rápido que `sequencial` | instância com poucos vCPUs, ou família `t` sob throttling |
| CPU acima de `100 × nproc` | rodou uma versão antiga de `src/metrics.py` |
| `Race condition: NAO` com `--inseguro` | rodou uma versão antiga de `src/lista_pedidos.py` / `cozinha.py` |
| `permission denied` ao gerar gráficos | arquivos do container ficaram como root → `sudo chown -R $USER:$USER results/` |
| `docker: permission denied` | faltou `newgrp docker` |
| SSH caiu e a suíte morreu | não usou `tmux` |
| Tempos variando muito entre execuções | outra carga na VM, ou instância burstable |
