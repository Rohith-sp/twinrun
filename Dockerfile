FROM python:3.12.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends gnucobol3=3.1.2-5+b1 gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir coverage==7.13.0
WORKDIR /work
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/work
USER 65534:65534
