FROM python:3.12-slim as compiler
ENV PYTHONUNBUFFERED=1
ENV TZ=Asia/Dubai

WORKDIR /qas/

RUN python -m venv /opt/venv
# Enable venv
ENV PATH="/opt/venv/bin:$PATH"

COPY ./requirements.txt /qas/requirements.txt
RUN pip install -Ur requirements.txt

FROM python:3.12-slim as runner
ENV TZ=Asia/Dubai

WORKDIR /qas/
COPY --from=compiler /opt/venv /opt/venv

# Enable venv
ENV PATH="/opt/venv/bin:$PATH"
ENV SHMUR_HOME="/qas/"
CMD ["python", "backend.py"]
