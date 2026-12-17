import os

from app import app, init_db

if not os.environ.get("SECRET_KEY") or len(os.environ["SECRET_KEY"]) < 32:
    raise RuntimeError("Configura SECRET_KEY con al menos 32 caracteres antes del despliegue.")

with app.app_context():
    init_db()
