FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src:/app
WORKDIR /app
ADD https://github.com/tkem/cachetools.git#c403f9f4185e58090b904c1915345b9ba46d5a08 /app/
RUN useradd -u 10001 -m candidate && install -d -o 10001 -g 10001 /logs/verifier && python -m unittest discover -s tests -t .
COPY --chown=10001:10001 challenge.py /app/challenge.py
USER 10001:10001
