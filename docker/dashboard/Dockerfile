FROM python:3.11-slim

WORKDIR /app
COPY dashboard/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --trusted-host pypi.org --trusted-host files.pythonhosted.org -r /app/requirements.txt
COPY dashboard /app

ENV PYTHONUNBUFFERED=1 \
    MINIO_ENDPOINT=minio:9000 \
    MINIO_BUCKET=lake

EXPOSE 8050
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8050"]
