FROM python:3.12-alpine@sha256:cacea6413405af7efdaae645a67f890109dc8a3b5f138162491a2e56e87306a8
RUN apk upgrade --no-cache && apk add --no-cache bash && python -m pip install --no-cache-dir --upgrade pip==26.3.1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
ADD https://github.com/theskumar/python-dotenv.git#d6c0b9638349a7dd605d60ee555ff60421c1a594 /app/
COPY runtime.lock /opt/runtime.lock
RUN pip install --no-cache-dir -r /opt/runtime.lock && pip check && \
    echo /app/src > /usr/local/lib/python3.12/site-packages/upstream.pth && \
    printf '#!/usr/local/bin/python\nfrom dotenv.cli import cli\ncli()\n' > /usr/local/bin/dotenv && \
    chmod +x /usr/local/bin/dotenv && adduser -D -u 10001 candidate && \
    cp src/dotenv/main.py /opt/original.py && chown candidate src/dotenv/main.py && \
    mkdir -p /logs/verifier && chown candidate /logs/verifier
RUN python -m pip uninstall -y pip
USER 10001:10001
RUN python -m pytest -p no:cacheprovider -q tests
