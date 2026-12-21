FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py models.py storage.py source.py runner.py review.py worker.py remote_worker.py demo.py start.sh ./
COPY web/ ./web/

ENV HOST=0.0.0.0 \
    PORT=8000 \
    WORKERS=0 \
    SECURE_COOKIE=1 \
    REVIEW_DB=/app/data/review.db

RUN mkdir -p /app/data && chmod 700 /app/data

EXPOSE 8000
CMD ["sh", "-c", "python -c 'import storage; storage.init()' && exec uvicorn app:app --host ${HOST} --port ${PORT}"]
