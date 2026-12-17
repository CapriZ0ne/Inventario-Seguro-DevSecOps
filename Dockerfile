FROM python:3.12-slim

RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/app/data/inventario.db

WORKDIR /app
RUN groupadd --system inventario && useradd --system --gid inventario inventario \
    && mkdir -p /app/data && chown inventario:inventario /app/data

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=inventario:inventario app.py wsgi.py ./
COPY --chown=inventario:inventario templates ./templates
COPY --chown=inventario:inventario static ./static

USER inventario
EXPOSE 5000
VOLUME ["/app/data"]

CMD ["gunicorn", "--preload", "--no-control-socket", "--workers", "2", "--bind", "0.0.0.0:5000", "--access-logfile", "-", "wsgi:app"]
