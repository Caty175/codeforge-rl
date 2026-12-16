FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app OPENBLAS_NUM_THREADS=1
WORKDIR /app
ADD https://github.com/networkx/networkx.git#2acf1590f82757c01a57b81b8c5dfb79e60aa416 /app/
RUN pip install --no-cache-dir numpy==2.2.6 pytest==8.3.5 pluggy==1.5.0 packaging==24.2 iniconfig==2.0.0 setuptools==75.8.0 wheel==0.45.1 && \
    pip install --no-build-isolation --no-deps -e . && pip check
COPY bridge.py /opt/bridge.py
RUN useradd -m -u 10001 candidate && mkdir -p /logs/verifier && chown candidate /logs/verifier
COPY --chown=10001:10001 challenge.py networkx/algorithms/shortest_paths/challenge.py
USER 10001:10001
RUN python -m pytest -p no:cacheprovider -q -rs networkx/algorithms/shortest_paths/tests
