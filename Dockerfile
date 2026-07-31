# ---------------------------------------------------------------------------
# Imagem da aplicacao "Restaurante Concorrente"
# Base enxuta (slim) para reduzir o tamanho da imagem.
# ---------------------------------------------------------------------------
FROM python:3.12-slim

# AMBIENTE=docker faz a aplicacao rotular automaticamente os resultados como
# executados dentro de um container (usado na comparacao nativo x Docker).
ENV AMBIENTE=docker \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Instala as dependencias primeiro (aproveita o cache de camadas do Docker).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia o restante do codigo.
COPY . .

# Por padrao, executa a aplicacao no modo concorrente (threads).
# Pode ser sobrescrito na linha de comando, por exemplo:
#   docker run --rm restaurante-concorrente --modo processos --operacoes 1000000
ENTRYPOINT ["python", "-m", "src.main"]
CMD ["--modo", "threads", "--threads", "8", "--operacoes", "100000"]
