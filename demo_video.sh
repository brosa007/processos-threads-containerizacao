#!/usr/bin/env bash
# =====================================================================
# Roteiro executavel para o video de demonstracao (maximo 1 minuto).
#
#   bash demo_video.sh            # padrao: 250.000 operacoes
#   bash demo_video.sh 500000     # mais carga (maquinas rapidas)
#
# Cobre os cinco itens exigidos pelo enunciado, nesta ordem:
#   execucao da aplicacao -> concorrencia -> logs -> Docker -> resultados
#
# As pausas sao propositais: sem elas a saida passa rapido demais para
# ser lida no video. Ajuste PAUSA se o seu ritmo de narracao for outro.
# =====================================================================
set -u

OPS="${1:-250000}"
PAUSA="${PAUSA:-3}"
PY="${PY:-python}"
command -v python >/dev/null || PY="python3"

titulo() {
  printf '\n\033[1;36m%s\033[0m\n' "════════════════════════════════════════════════"
  printf '\033[1;36m  %s\033[0m\n' "$1"
  printf '\033[1;36m%s\033[0m\n' "════════════════════════════════════════════════"
}

# --- 1. Execucao sequencial: a linha de base ------------------------
titulo "1/5  SEQUENCIAL - linha de base"
$PY -m src.main --modo sequencial --operacoes "$OPS"
sleep "$PAUSA"

# --- 2. Concorrencia: multiplas threads no recurso compartilhado ----
titulo "2/5  CONCORRENTE - 8 threads na lista de pedidos"
$PY -m src.main --modo threads --threads 8 --operacoes "$OPS"
sleep "$PAUSA"

# --- 3. Race condition: o mesmo codigo, sem o lock ------------------
titulo "3/5  SEM SINCRONIZACAO - race condition"
$PY -m src.main --modo threads --threads 8 --operacoes "$OPS" --inseguro
sleep $((PAUSA + 1))

# --- 4. Deadlock: ordem de aquisicao invertida ----------------------
titulo "4/5  TRAVAS INVERTIDAS - deadlock detectado"
$PY -m src.main --modo threads --threads 4 --operacoes "$OPS" --deadlock-demo
sleep "$PAUSA"

# --- 5. Docker: a mesma aplicacao, containerizada -------------------
titulo "5/5  DOCKER - mesma aplicacao no container"
DOCKER="docker"
docker info >/dev/null 2>&1 || DOCKER="sudo docker"
$DOCKER run --rm --entrypoint python restaurante-concorrente \
  -m src.main --modo threads --threads 8 --operacoes "$OPS"
sleep "$PAUSA"

# --- Resultados -----------------------------------------------------
titulo "RESULTADOS - graficos e relatorio gerados"
ls -1 results/ | sed 's/^/  /'
echo
echo "  relatorio/Relatorio.pdf"
sleep 2
