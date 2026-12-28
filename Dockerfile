# 1. Base image: Python 3.12 on a small Debian
FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a

# 2. No .pyc files, and unbuffered output so logs appear instantly in `docker compose logs`
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 3. All following commands run inside /app
WORKDIR /app

# 4. Install dependencies first. This layer is cached until requirements.txt changes,
#    so rebuilding after a code change is fast
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy the project code
COPY . .

# 6. Run as a normal user (safer than root) and create the folder for the SQLite file
RUN useradd --create-home appuser \
    && mkdir /data \
    && chown appuser:appuser /data
USER appuser

# 7. Default database location (compose mounts a volume here)
ENV DB_PATH=/data/db.sqlite3

# 8. Document the port, then start: apply migrations, then run the production server
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 1 --threads 4"]