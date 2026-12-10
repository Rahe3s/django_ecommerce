# Production-style image: gunicorn serves Django, WhiteNoise serves static files.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Build tools and libpq are needed to install psycopg2.
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# collectstatic needs some settings to load; these values are only used during the build.
RUN SECRET_KEY=build-only DB_PASSWORD=unused python manage.py collectstatic --noinput

RUN useradd --create-home appuser && mkdir -p /app/media && chown -R appuser /app/media
USER appuser

EXPOSE 8000
CMD ["gunicorn", "ecom_proj1.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
