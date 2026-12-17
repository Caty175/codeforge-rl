FROM python:3.13-alpine@sha256:8451adc2cf05f2fb0c76ef80e3a9f9b6866b1d20137f6d39e9dc955c41cb7f56
RUN apk upgrade --no-cache && apk add --no-cache bash && python -m pip install --no-cache-dir --upgrade pip==26.3.1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src:/app
WORKDIR /app
ADD https://github.com/tkem/cachetools.git#c403f9f4185e58090b904c1915345b9ba46d5a08 /app/
RUN adduser -D -u 10001 candidate && install -d -o 10001 -g 10001 /logs/verifier && python -m unittest discover -s tests -t .
COPY --chown=10001:10001 challenge.py /app/challenge.py
RUN python -m pip uninstall -y pip
USER 10001:10001
