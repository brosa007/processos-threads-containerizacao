#!/usr/bin/env bash
# =====================================================================
# Executa a atividade INTEIRA numa instancia EC2, sem intervencao.
#
#   scp -i labsuser.pem rodar_tudo_aws.sh Atividade2.zip ubuntu@<IP>:~/
#   ssh -i labsuser.pem ubuntu@<IP>
#   bash rodar_tudo_aws.sh
#
# Ao final gera ~/entrega.tar.gz com relatorio, graficos e CSVs.
#
# Opcional: bash rodar_tudo_aws.sh --rapido   (matriz reduzida, ~1/3 do tempo)
# =====================================================================
set -uo pipefail

RAPIDO=""
[ "${1:-}" = "--rapido" ] && RAPIDO="--rapido"

PROJ="$HOME/Atividade2"
LOG="$HOME/execucao.log"
exec > >(tee -a "$LOG") 2>&1

passo() { printf '\n\033[1;32m==> [%s] %s\033[0m\n' "$(date +%H:%M:%S)" "$1"; }
falha() { printf '\n\033[1;31m!!! FALHA: %s\033[0m\n' "$1"; exit 1; }

T_INICIO=$(date +%s)

# --- guarda: estamos na EC2? -----------------------------------------
TOKEN=$(curl -s --max-time 3 -X PUT "http://169.254.169.254/latest/api/token" \
        -H "X-aws-ec2-metadata-token-ttl-seconds: 300" 2>/dev/null)
TIPO=$(curl -s --max-time 3 -H "X-aws-ec2-metadata-token: $TOKEN" \
       "http://169.254.169.254/latest/meta-data/instance-type" 2>/dev/null)
printf '%s' "$TIPO" | grep -qE '^[a-z][a-z0-9-]*\.[a-z0-9]+$' \
  || falha "isto nao e uma instancia EC2 (CloudShell? sua maquina?)"

NUCLEOS=$(nproc)
echo "instancia: $TIPO | vCPUs: $NUCLEOS | $(. /etc/os-release && echo "$PRETTY_NAME")"

# --- rede: forcar IPv4 -----------------------------------------------
# Sem isto o apt fica minutos em "Waiting for headers" esperando timeout
# de IPv6 antes de cair para IPv4.
passo "configurando apt (IPv4)"
echo 'Acquire::ForceIPv4 "true";' | sudo tee /etc/apt/apt.conf.d/99force-ipv4 >/dev/null
sudo apt-get update -qq || falha "apt update"

# --- dependencias ----------------------------------------------------
# --no-install-recommends e essencial: sem ele o python3-pip arrasta
# gcc/binutils/cpp-13 (~150 MB) que nao sao usados para nada aqui.
passo "instalando dependencias do sistema"
sudo apt-get install -y -qq --no-install-recommends unzip python3.12-venv \
  || falha "instalacao de pacotes"

passo "descompactando projeto"
cd "$HOME"
[ -f Atividade2.zip ] || falha "Atividade2.zip nao encontrado em $HOME"
unzip -oq Atividade2.zip
cd "$PROJ" || falha "diretorio do projeto"

passo "ambiente Python"
rm -rf .venv
if python3 -m venv .venv 2>/dev/null && . .venv/bin/activate \
   && pip install -q -r requirements.txt 2>/dev/null; then
  PY="python"
  echo "venv criado, dependencias via pip"
else
  # Plano B: pacotes do Ubuntu. Mais rapido quando o PyPI esta lento.
  echo "pip indisponivel/lento -> usando pacotes do sistema"
  deactivate 2>/dev/null || true
  rm -rf .venv
  sudo apt-get install -y -qq --no-install-recommends \
    python3-psutil python3-matplotlib python3-reportlab || falha "deps Python"
  PY="python3"
fi
$PY -c "import psutil, matplotlib, reportlab" || falha "dependencias Python ausentes"

# --- validacao rapida ------------------------------------------------
passo "validando comportamento (race / deadlock)"
$PY -m src.main --modo threads --threads 8 --operacoes 200000 --inseguro --json \
  | grep -q '"race_condition": true' \
  && echo "  race condition: reproduz OK" \
  || echo "  AVISO: race condition NAO reproduziu - versao antiga do codigo?"

$PY -m src.main --modo threads --threads 4 --operacoes 100000 --deadlock-demo --json \
  | grep -q '"deadlock": true' \
  && echo "  deadlock: detecta OK" \
  || echo "  AVISO: deadlock NAO detectado"

# --- suite nativa ----------------------------------------------------
passo "SUITE NATIVA (a parte longa - pode levar 15-30 min)"
$PY -m experimentos.run_experiments $RAPIDO || falha "suite nativa"

# Salvaguarda: empacota o que ja existe ANTES de arriscar a etapa Docker.
# Se a sessao do lab morrer no meio do Docker, o resultado nativo esta salvo.
passo "checkpoint - empacotando resultados parciais"
tar czf "$HOME/entrega-parcial.tar.gz" results/ 2>/dev/null
echo "  salvo em ~/entrega-parcial.tar.gz"

# --- docker ----------------------------------------------------------
passo "instalando Docker"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh >/dev/null 2>&1 || falha "instalacao do Docker"
fi
sudo systemctl start docker 2>/dev/null || true

passo "construindo imagem"
sudo docker build -q -t restaurante-concorrente . || falha "docker build"

passo "SUITE DOCKER"
sudo docker run --rm -v "$PROJ/results:/app/results" \
  --entrypoint python restaurante-concorrente \
  -m experimentos.run_experiments $RAPIDO || falha "suite docker"
sudo chown -R "$USER:$USER" results/

# --- saidas ----------------------------------------------------------
passo "gerando graficos e relatorio"
$PY -m graficos.gerar_graficos || echo "  AVISO: graficos falharam"
$PY -m graficos.diagrama       || echo "  AVISO: diagrama falhou"

BURSTABLE=1 NUCLEOS_HOST="$NUCLEOS" \
  SO_NATIVO="Ubuntu 24.04 (AWS EC2 $TIPO)" \
  $PY -m relatorio.gerar_relatorio || falha "geracao do relatorio"

passo "empacotando entrega"
cd "$PROJ"
tar czf "$HOME/entrega.tar.gz" results/ relatorio/Relatorio.pdf
rm -f "$HOME/entrega-parcial.tar.gz"

MIN=$(( ($(date +%s) - T_INICIO) / 60 ))
passo "CONCLUIDO em ${MIN} min"
cat <<EOF

  Arquivo pronto: ~/entrega.tar.gz

  BAIXE AGORA, antes de encerrar o lab. Do seu PowerShell:

      scp -i .\\labsuser.pem ubuntu@$(curl -s --max-time 3 \
          -H "X-aws-ec2-metadata-token: $TOKEN" \
          http://169.254.169.254/latest/meta-data/public-ipv4):~/entrega.tar.gz .

  Confira antes de sair:
EOF
column -s, -t results/resultados_nativo.csv 2>/dev/null | head -20
