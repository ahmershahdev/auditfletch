FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements-linux.txt .
RUN pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements-linux.txt
COPY server.py .
USER 65534:65534
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1", "--timeout", "25", "--max-requests", "100", "server:app"]
