FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY runtime.lock /opt/runtime.lock
RUN pip install --no-cache-dir -r /opt/runtime.lock && pip check
WORKDIR /app
ADD https://github.com/miguelgrinberg/microblog.git#a975ef64864354867c88e0ed3a17ba7d17dca752 /app/
COPY prepare.py /opt/
RUN python /opt/prepare.py && useradd -u 10001 -m candidate
COPY --chown=10001:10001 cursor.py app/api/cursor.py
USER 10001:10001
RUN python tests.py
COPY bridge.py /app/bridge.py
