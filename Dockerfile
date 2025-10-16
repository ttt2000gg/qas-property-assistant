FROM python:3.12-slim as compiler
ENV PYTHONUNBUFFERED=1
#ENV TZ=Asia/Dubai

WORKDIR /qas/

RUN python -m venv /opt/venv
# Enable venv
ENV PATH="/opt/venv/bin:$PATH"

COPY ./requirements.txt /qas/requirements.txt
RUN pip install -Ur requirements.txt

# Установка sing-box на этапе compiler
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
#ENV TZ=Asia/Dubai

WORKDIR /qas/
COPY --from=compiler /opt/venv /opt/venv
# Копируем sing-box из compiler stage
COPY --from=compiler /usr/local/bin/sing-box /usr/local/bin/sing-box
COPY vless_configs.json /qas/vless_configs.json
# Enable venv
ENV PATH="/opt/venv/bin:$PATH"

# Создаем необходимые директории
RUN mkdir -p /var/log/qas csv_data csv_data/changes csv_data/csv_analytics

# Копируем исходный код
COPY . .

# Проверяем что sing-box работает
RUN sing-box version

CMD ["python", "new_parsing.py"]