FROM python:3.12-slim as compiler
ENV PYTHONUNBUFFERED=1

WORKDIR /qas/

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY ./requirements.txt /qas/requirements.txt
RUN pip install -Ur requirements.txt

# Установка системных зависимостей и sing-box
RUN apt-get update && apt-get install -y \
    wget \
    tar \
    && rm -rf /var/lib/apt/lists/*

RUN wget -q https://github.com/SagerNet/sing-box/releases/download/v1.8.4/sing-box-1.8.4-linux-amd64.tar.gz && \
    tar -xzf sing-box-1.8.4-linux-amd64.tar.gz && \
    cp sing-box-1.8.4-linux-amd64/sing-box /usr/local/bin/ && \
    chmod +x /usr/local/bin/sing-box && \
    rm -rf sing-box-1.8.4-linux-amd64* sing-box-1.8.4-linux-amd64.tar.gz

FROM python:3.12-slim as runner

WORKDIR /qas/
COPY --from=compiler /opt/venv /opt/venv
COPY --from=compiler /usr/local/bin/sing-box /usr/local/bin/sing-box

ENV PATH="/opt/venv/bin:$PATH"

# Создаем необходимые директории
RUN mkdir -p /var/log/qas csv_data csv_data/changes csv_data/csv_analytics

# Копируем исходный код и конфиги
COPY . .
COPY vless_configs.json /qas/vless_configs.json

# Проверяем установку
RUN sing-box version && \
    python -c "import socks; print('PySocks OK')" && \
    python -c "import requests; print('requests OK')"

CMD ["python", "new_parsing.py"]