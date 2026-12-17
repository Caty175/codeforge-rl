FROM python:3.13-alpine@sha256:8451adc2cf05f2fb0c76ef80e3a9f9b6866b1d20137f6d39e9dc955c41cb7f56
RUN apk upgrade --no-cache && apk add --no-cache bash && python -m pip install --no-cache-dir --upgrade pip==26.3.1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY runtime.lock /opt/runtime.lock
RUN pip install --no-cache-dir -r /opt/runtime.lock && pip check
WORKDIR /app
ADD https://github.com/miguelgrinberg/microblog.git#a975ef64864354867c88e0ed3a17ba7d17dca752 /app/
COPY prepare.py /opt/
RUN python /opt/prepare.py && adduser -D -u 10001 candidate
COPY --chown=10001:10001 cursor.py app/api/cursor.py
RUN python -m pip uninstall -y pip
USER 10001:10001
RUN python tests.py
COPY bridge.py /app/bridge.py
