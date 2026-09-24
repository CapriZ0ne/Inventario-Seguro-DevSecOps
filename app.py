import os
import secrets
import sqlite3
from pathlib import Path
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "inventario.db"

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", secrets.token_hex(32))
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024  # 1 MB


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            cantidad INTEGER NOT NULL CHECK (cantidad >= 0)
        )
    """)
    db.commit()


def csrf_token():
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


app.jinja_env.globals["csrf_token"] = csrf_token


def validar_csrf():
    enviado = request.form.get("_csrf_token", "")
    esperado = session.get("_csrf_token", "")
    if not esperado or not secrets.compare_digest(enviado, esperado):
        abort(400, description="Token CSRF inválido.")


def validar_producto(nombre, descripcion, cantidad):
    errores = []

    nombre = (nombre or "").strip()
    descripcion = (descripcion or "").strip()

    if not 2 <= len(nombre) <= 80:
        errores.append("El nombre debe tener entre 2 y 80 caracteres.")

    if not 1 <= len(descripcion) <= 300:
        errores.append("La descripción debe tener entre 1 y 300 caracteres.")

    try:
        cantidad = int(cantidad)
        if cantidad < 0 or cantidad > 100000:
            errores.append("La cantidad debe estar entre 0 y 100000.")
    except (TypeError, ValueError):
        errores.append("La cantidad debe ser un número entero válido.")
        cantidad = 0

    return nombre, descripcion, cantidad, errores


@app.after_request
def security_headers(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.route("/")
def index():
    productos = get_db().execute(
        "SELECT id, nombre, descripcion, cantidad FROM productos ORDER BY id DESC"
    ).fetchall()
    return render_template("index.html", productos=productos)


@app.route("/crear", methods=["GET", "POST"])
def crear():
    if request.method == "POST":
        validar_csrf()
        nombre, descripcion, cantidad, errores = validar_producto(
            request.form.get("nombre"),
            request.form.get("descripcion"),
            request.form.get("cantidad"),
        )

        if errores:
            for error in errores:
                flash(error, "error")
            return render_template(
                "form.html",
                titulo="Crear producto",
                producto={"nombre": nombre, "descripcion": descripcion, "cantidad": cantidad},
            ), 400

        db = get_db()
        # Consulta parametrizada: evita concatenar datos del usuario en SQL.
        db.execute(
            "INSERT INTO productos (nombre, descripcion, cantidad) VALUES (?, ?, ?)",
            (nombre, descripcion, cantidad),
        )
        db.commit()
        flash("Producto creado correctamente.", "ok")
        return redirect(url_for("index"))

    return render_template("form.html", titulo="Crear producto", producto=None)


@app.route("/editar/<int:producto_id>", methods=["GET", "POST"])
def editar(producto_id):
    db = get_db()
    producto = db.execute(
        "SELECT id, nombre, descripcion, cantidad FROM productos WHERE id = ?",
        (producto_id,),
    ).fetchone()

    if producto is None:
        abort(404)

    if request.method == "POST":
        validar_csrf()
        nombre, descripcion, cantidad, errores = validar_producto(
            request.form.get("nombre"),
            request.form.get("descripcion"),
            request.form.get("cantidad"),
        )

        if errores:
            for error in errores:
                flash(error, "error")
            return render_template(
                "form.html",
                titulo="Editar producto",
                producto={
                    "id": producto_id,
                    "nombre": nombre,
                    "descripcion": descripcion,
                    "cantidad": cantidad,
                },
            ), 400

        db.execute(
            "UPDATE productos SET nombre = ?, descripcion = ?, cantidad = ? WHERE id = ?",
            (nombre, descripcion, cantidad, producto_id),
        )
        db.commit()
        flash("Producto actualizado correctamente.", "ok")
        return redirect(url_for("index"))

    return render_template("form.html", titulo="Editar producto", producto=producto)


@app.route("/eliminar/<int:producto_id>", methods=["POST"])
def eliminar(producto_id):
    validar_csrf()
    db = get_db()
    db.execute("DELETE FROM productos WHERE id = ?", (producto_id,))
    db.commit()
    flash("Producto eliminado.", "ok")
    return redirect(url_for("index"))


@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", codigo=400, mensaje=str(error.description)), 400


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", codigo=404, mensaje="Recurso no encontrado."), 404


if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
