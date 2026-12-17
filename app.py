import os
import secrets
import sqlite3
from datetime import timedelta
from functools import wraps
from pathlib import Path

import click
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("DATABASE_PATH", BASE_DIR / "inventario.db"))
app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    MAX_CONTENT_LENGTH=1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
)
HASH_FALSO = generate_password_hash(secrets.token_hex(32))


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE, timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = get_db()
    db.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            cantidad INTEGER NOT NULL CHECK (cantidad >= 0),
            categoria TEXT NOT NULL DEFAULT 'General',
            stock_minimo INTEGER NOT NULL DEFAULT 5 CHECK (stock_minimo >= 0)
        )
    """)
    # conserva los productos creados en la version anterior
    columnas = {fila["name"] for fila in db.execute("PRAGMA table_info(productos)")}
    if "categoria" not in columnas:
        db.execute("ALTER TABLE productos ADD COLUMN categoria TEXT NOT NULL DEFAULT 'General'")
    if "stock_minimo" not in columnas:
        db.execute("ALTER TABLE productos ADD COLUMN stock_minimo INTEGER NOT NULL DEFAULT 5 CHECK (stock_minimo >= 0)")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE,
            clave_hash TEXT NOT NULL,
            rol TEXT NOT NULL CHECK (rol IN ('admin', 'lector'))
        );
        CREATE TABLE IF NOT EXISTS movimientos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL,
            accion TEXT NOT NULL,
            producto_id INTEGER NOT NULL,
            producto TEXT NOT NULL,
            detalle TEXT NOT NULL,
            fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS intentos_login (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            origen TEXT NOT NULL,
            usuario TEXT NOT NULL,
            fecha INTEGER NOT NULL DEFAULT (unixepoch())
        );
        CREATE INDEX IF NOT EXISTS idx_intentos_login ON intentos_login(origen, fecha);
    """)
    db.commit()


@app.cli.command("crear-usuario")
@click.option("--usuario", prompt="Usuario")
@click.option("--rol", type=click.Choice(["admin", "lector"]), default="lector", show_default=True)
@click.password_option("--clave", confirmation_prompt=True)
def crear_usuario(usuario, rol, clave):
    """Crea una cuenta local sin publicar contraseñas."""
    usuario = usuario.strip().lower()
    if not 3 <= len(usuario) <= 50 or not all(c.isalnum() or c in "._-" for c in usuario):
        raise click.ClickException("Usuario inválido. Usa entre 3 y 50 caracteres alfanuméricos, punto, guion o guion bajo.")
    if not 12 <= len(clave) <= 128:
        raise click.ClickException("Usa una contraseña de entre 12 y 128 caracteres.")
    init_db()
    db = get_db()
    try:
        db.execute("INSERT INTO usuarios (nombre, clave_hash, rol) VALUES (?, ?, ?)",
                   (usuario, generate_password_hash(clave), rol))
        db.commit()
    except sqlite3.IntegrityError:
        raise click.ClickException("El usuario ya existe.") from None
    click.echo(f"Usuario {usuario} creado con rol {rol}.")


def csrf_token():
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def preparar_peticion():
    g.usuario = None
    if session.get("usuario_id") is not None:
        g.usuario = get_db().execute(
            "SELECT id, nombre, rol FROM usuarios WHERE id = ?", (session["usuario_id"],)
        ).fetchone()
        if g.usuario is None:
            session.clear()
    if request.method == "POST":
        enviado = request.form.get("_csrf_token", "")
        esperado = session.get("_csrf_token", "")
        if not esperado or not enviado.isascii() or not secrets.compare_digest(enviado, esperado):
            abort(400, description="Token CSRF inválido. Recarga la página.")


def requiere_login(funcion):
    @wraps(funcion)
    def verificar(*args, **kwargs):
        if g.usuario is None:
            return redirect(url_for("login"))
        return funcion(*args, **kwargs)
    return verificar


def requiere_admin(funcion):
    @wraps(funcion)
    @requiere_login
    def verificar(*args, **kwargs):
        if g.usuario["rol"] != "admin":
            abort(403)
        return funcion(*args, **kwargs)
    return verificar


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.usuario is not None:
        return redirect(url_for("index"))
    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip().lower()[:50]
        clave = request.form.get("clave", "")
        origen = request.remote_addr or "desconocido"
        db = get_db()
        db.execute("DELETE FROM intentos_login WHERE fecha < unixepoch() - 300")
        intentos = db.execute("""
            SELECT COUNT(*) AS total, COALESCE(SUM(usuario = ?), 0) AS cuenta
            FROM intentos_login WHERE origen = ?
        """, (usuario, origen)).fetchone()
        if intentos["total"] >= 30 or intentos["cuenta"] >= 5:
            db.commit()
            flash("Demasiados intentos. Espera cinco minutos.", "error")
            return render_template("login.html"), 429
        cuenta = db.execute("SELECT * FROM usuarios WHERE nombre = ?", (usuario,)).fetchone()
        hash_clave = cuenta["clave_hash"] if cuenta else HASH_FALSO
        valida = len(clave) <= 128 and check_password_hash(hash_clave, clave)
        if cuenta is None or not valida:
            db.execute("INSERT INTO intentos_login (origen, usuario) VALUES (?, ?)", (origen, usuario))
            db.commit()
            flash("Usuario o contraseña incorrectos.", "error")
            return render_template("login.html"), 401
        db.execute("DELETE FROM intentos_login WHERE origen = ? AND usuario = ?", (origen, usuario))
        db.commit()
        session.clear()
        session["usuario_id"] = cuenta["id"]
        session.permanent = True
        return redirect(url_for("index"))
    return render_template("login.html")


@app.post("/logout")
@requiere_login
def logout():
    session.clear()
    return redirect(url_for("login"))


def validar_producto(datos):
    errores = []
    producto = {
        "nombre": datos.get("nombre", "").strip(),
        "descripcion": datos.get("descripcion", "").strip(),
        "categoria": datos.get("categoria", "General").strip(),
        "cantidad": 0,
        "stock_minimo": 0,
    }
    if not 2 <= len(producto["nombre"]) <= 80:
        errores.append("El nombre debe tener entre 2 y 80 caracteres.")
    if not 1 <= len(producto["descripcion"]) <= 300:
        errores.append("La descripción debe tener entre 1 y 300 caracteres.")
    if not 1 <= len(producto["categoria"]) <= 40:
        errores.append("La categoría debe tener entre 1 y 40 caracteres.")
    for campo, etiqueta in (("cantidad", "Cantidad"), ("stock_minimo", "Stock mínimo")):
        valor = datos.get(campo, "5" if campo == "stock_minimo" else "")
        try:
            numero = int(valor)
            if not 0 <= numero <= 100000:
                raise ValueError
            producto[campo] = numero
        except (ValueError, TypeError):
            producto[campo] = valor
            errores.append(f"{etiqueta}: ingresa un entero entre 0 y 100000.")
    return producto, errores


def registrar_movimiento(db, accion, producto_id, nombre, detalle):
    db.execute("""
        INSERT INTO movimientos (usuario, accion, producto_id, producto, detalle)
        VALUES (?, ?, ?, ?, ?)
    """, (g.usuario["nombre"], accion, producto_id, nombre, detalle))


@app.after_request
def security_headers(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; img-src 'self'; "
        "object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    if app.config["SESSION_COOKIE_SECURE"]:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


@app.get("/salud")
def salud():
    get_db().execute("SELECT 1").fetchone()
    return {"estado": "ok"}


@app.get("/")
@requiere_login
def index():
    db = get_db()
    resumen = db.execute("""
        SELECT COUNT(*) AS productos, COALESCE(SUM(cantidad), 0) AS unidades,
            COALESCE(SUM(cantidad <= stock_minimo), 0) AS stock_bajo,
            COUNT(DISTINCT categoria) AS categorias
        FROM productos
    """).fetchone()
    categorias = db.execute("SELECT DISTINCT categoria FROM productos ORDER BY categoria").fetchall()
    busqueda = request.args.get("q", "").strip()[:80]
    categoria = request.args.get("categoria", "").strip()[:40]
    stock = request.args.get("stock", "")
    condiciones = []
    valores = []
    if busqueda:
        condiciones.append("(nombre LIKE ? OR descripcion LIKE ?)")
        valores.extend([f"%{busqueda}%", f"%{busqueda}%"])
    if categoria:
        condiciones.append("categoria = ?")
        valores.append(categoria)
    if stock == "bajo":
        condiciones.append("cantidad <= stock_minimo")
    consulta = "SELECT * FROM productos"
    if condiciones:
        consulta += " WHERE " + " AND ".join(condiciones)
    consulta += " ORDER BY id DESC"
    productos = db.execute(consulta, valores).fetchall()
    return render_template("index.html", productos=productos, resumen=resumen,
                           categorias=categorias, busqueda=busqueda, categoria=categoria, stock=stock)


@app.route("/crear", methods=["GET", "POST"])
@requiere_admin
def crear():
    if request.method == "POST":
        producto, errores = validar_producto(request.form)
        if errores:
            for error in errores:
                flash(error, "error")
            return render_template("form.html", titulo="Crear producto", producto=producto), 400
        db = get_db()
        cursor = db.execute("""
            INSERT INTO productos (nombre, descripcion, cantidad, categoria, stock_minimo)
            VALUES (?, ?, ?, ?, ?)
        """, tuple(producto[campo] for campo in ("nombre", "descripcion", "cantidad", "categoria", "stock_minimo")))
        registrar_movimiento(db, "Creación", cursor.lastrowid, producto["nombre"], f"Stock inicial: {producto['cantidad']}")
        db.commit()
        flash("Producto creado correctamente.", "ok")
        return redirect(url_for("index"))
    return render_template("form.html", titulo="Crear producto", producto=None)


@app.route("/editar/<int:producto_id>", methods=["GET", "POST"])
@requiere_admin
def editar(producto_id):
    db = get_db()
    anterior = db.execute("SELECT * FROM productos WHERE id = ?", (producto_id,)).fetchone()
    if anterior is None:
        abort(404)
    if request.method == "POST":
        producto, errores = validar_producto(request.form)
        if errores:
            for error in errores:
                flash(error, "error")
            return render_template("form.html", titulo="Editar producto", producto=producto), 400
        db.execute("""
            UPDATE productos SET nombre = ?, descripcion = ?, cantidad = ?, categoria = ?, stock_minimo = ?
            WHERE id = ?
        """, (*tuple(producto[campo] for campo in ("nombre", "descripcion", "cantidad", "categoria", "stock_minimo")), producto_id))
        registrar_movimiento(db, "Edición", producto_id, producto["nombre"],
                             f"Stock: {anterior['cantidad']} → {producto['cantidad']}")
        db.commit()
        flash("Producto actualizado correctamente.", "ok")
        return redirect(url_for("index"))
    return render_template("form.html", titulo="Editar producto", producto=anterior)


@app.route("/eliminar/<int:producto_id>", methods=["GET", "POST"])
@requiere_admin
def eliminar(producto_id):
    db = get_db()
    producto = db.execute("SELECT * FROM productos WHERE id = ?", (producto_id,)).fetchone()
    if producto is None:
        abort(404)
    if request.method == "GET":
        return render_template("confirmar.html", producto=producto)
    db.execute("DELETE FROM productos WHERE id = ?", (producto_id,))
    registrar_movimiento(db, "Eliminación", producto_id, producto["nombre"],
                         f"Stock al eliminar: {producto['cantidad']}")
    db.commit()
    flash("Producto eliminado.", "ok")
    return redirect(url_for("index"))


@app.get("/movimientos")
@requiere_admin
def movimientos():
    historial = get_db().execute("SELECT * FROM movimientos ORDER BY id DESC LIMIT 100").fetchall()
    return render_template("movimientos.html", historial=historial)


@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", codigo=400, mensaje=str(error.description)), 400


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", codigo=403, mensaje="No tienes permiso para realizar esta acción."), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", codigo=404, mensaje="Recurso no encontrado."), 404


@app.errorhandler(413)
def too_large(_error):
    return render_template("error.html", codigo=413, mensaje="Solicitud demasiado grande."), 413


if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
