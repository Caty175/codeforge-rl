FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
WORKDIR /app
RUN pip install --no-cache-dir httpx==0.28.1
RUN useradd -u 10001 -m candidate && install -d -o 10001 -g 10001 /logs/verifier
COPY --chown=10001:10001 gateway.py .
USER 10001:10001
