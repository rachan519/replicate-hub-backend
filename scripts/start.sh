#!/bin/bash

# Start script for Replicate Hub Backend

set -e

echo "Starting Replicate Hub Backend..."

# Wait for database to be ready
echo "Waiting for database to be ready..."
python -c "
import time
import psycopg2
from app.config import get_settings
settings = get_settings()

# Parse database URL
db_url = settings.database_url
# Extract components (simplified)
if 'postgresql://' in db_url:
    # Wait for PostgreSQL
    while True:
        try:
            conn = psycopg2.connect(db_url)
            conn.close()
            print('Database is ready!')
            break
        except psycopg2.OperationalError:
            print('Database not ready, waiting...')
            time.sleep(2)
"

# Run database migrations
echo "Running database migrations..."
alembic upgrade head

# Start the application
echo "Starting FastAPI application..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000