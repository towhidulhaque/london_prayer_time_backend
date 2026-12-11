# Official slim Python 3.12 runtime for small image size and low memory footprint
FROM python:3.12-slim

# Prevent Python from writing .pyc files and enable unbuffered stdout/stderr logs
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install Python dependencies first to leverage Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code into the container
COPY . .

# Create a writable directory for persistent SQLite storage when running locally
RUN mkdir -p /app/data && chmod 777 /app/data

EXPOSE 8000

# Apply database migrations automatically on startup and launch Gunicorn (1 worker fits 512MB free tiers)
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn prayer_project.wsgi:application --bind 0.0.0.0:8000 --workers 1 --threads 2"]

CMD ["gunicorn", "prayer_project.wsgi:application", "-c", "gunicorn.conf.py"]