FROM docker:29-cli AS docker-cli
FROM python:3.12-slim-bookworm
# A current CLI is needed for Docker 29 hosts; Debian's old CLI may use a
# daemon API version the host no longer accepts. No daemon runs in this image.
COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker
WORKDIR /app
# Explicit copies: never send SSH keys or .env into the application image.
COPY pyproject.toml ./
COPY twinrun ./twinrun
COPY cobol_rt ./cobol_rt
COPY config ./config
COPY samples ./samples
RUN pip install --no-cache-dir . 'uvicorn[standard]'
CMD ["python", "-m", "uvicorn", "twinrun.api:app", "--host", "0.0.0.0", "--port", "8000"]
