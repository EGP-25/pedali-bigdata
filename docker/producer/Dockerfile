FROM python:3.11-slim

WORKDIR /app
RUN pip install --no-cache-dir --trusted-host pypi.org --trusted-host files.pythonhosted.org kafka-python==2.0.2
COPY producer/producer.py /app/producer.py
COPY data/stations.json /data/stations.json

ENV STATIONS_PATH=/data/stations.json \
    KAFKA_BOOTSTRAP=kafka:29092 \
    PYTHONUNBUFFERED=1

ENTRYPOINT ["python", "/app/producer.py"]
CMD ["--mode", "kafka", "--rate", "20"]
