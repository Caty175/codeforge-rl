FROM python:3.13-alpine@sha256:8451adc2cf05f2fb0c76ef80e3a9f9b6866b1d20137f6d39e9dc955c41cb7f56
RUN apk upgrade --no-cache && apk add --no-cache bash && python -m pip install --no-cache-dir --upgrade pip==26.3.1
WORKDIR /app
RUN pip install --no-cache-dir httpx==0.28.1
RUN adduser -D -u 10001 candidate && install -d -o 10001 -g 10001 /logs/verifier
COPY --chown=10001:10001 gateway.py .
RUN python -m pip uninstall -y pip
USER 10001:10001
