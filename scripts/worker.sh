#!/bin/bash

# Start script for Celery Worker

set -e

echo "Starting Celery Worker..."

# Wait for Redis to be ready
echo "Waiting for Redis to be ready..."
python -c "
import time
import redis
from app.config import get_settings
settings = get_settings()

# Wait for Redis
r = redis.from_url(settings.redis_url)
while True:
    try:
        r.ping()
        print('Redis is ready!')
        break
    except redis.ConnectionError:
        print('Redis not ready, waiting...')
        time.sleep(2)
"

# Start Celery worker
echo "Starting Celery worker..."
exec celery -A app.workers.celery_app worker --loglevel=info --concurrency=2