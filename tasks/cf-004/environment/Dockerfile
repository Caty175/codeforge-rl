FROM python:3.12-alpine@sha256:cacea6413405af7efdaae645a67f890109dc8a3b5f138162491a2e56e87306a8
RUN apk upgrade --no-cache && apk add --no-cache bash && python -m pip install --no-cache-dir --upgrade pip==26.3.1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app OPENBLAS_NUM_THREADS=1
WORKDIR /app
ADD https://github.com/networkx/networkx.git#2acf1590f82757c01a57b81b8c5dfb79e60aa416 /app/
RUN pip install --no-cache-dir numpy==2.2.6 pytest==9.0.3 pluggy==1.7.0 packaging==26.4 iniconfig==2.3.1 Pygments==2.21.0 setuptools==84.1.0 wheel==0.46.2 && \
    pip install --no-build-isolation --no-deps -e . && pip check
COPY bridge.py /opt/bridge.py
RUN adduser -D -u 10001 candidate && mkdir -p /logs/verifier && chown candidate /logs/verifier
COPY --chown=10001:10001 challenge.py networkx/algorithms/shortest_paths/challenge.py
RUN python -m pip uninstall -y pip setuptools wheel
USER 10001:10001
RUN python -m pytest -p no:cacheprovider -q -rs networkx/algorithms/shortest_paths/tests
