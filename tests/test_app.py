import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path

import app as app_module
from werkzeug.security import generate_password_hash

CLAVE_PRUEBA = "clave-solo-para-test-2026"


class InventarioTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hash_prueba = generate_password_hash(CLAVE_PRUEBA)

    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.database_anterior = app_module.DATABASE
        app_module.DATABASE = Path(self.tempdir.name) / "test.db"
        self.config_anterior = app_module.app.config.copy()
        app_module.app.config.update(TESTING=True, SECRET_KEY="test-secret", SESSION_COOKIE_SECURE=False)
        self.client = app_module.app.test_client()
        with app_module.app.app_context():
            app_module.init_db()
            db = app_module.get_db()
            db.executemany("INSERT INTO usuarios (nombre, clave_hash, rol) VALUES (?, ?, ?)",
                           [("admin", self.hash_prueba, "admin"), ("lector", self.hash_prueba, "lector")])
            db.commit()

    def tearDown(self):
        app_module.DATABASE = self.database_anterior
        app_module.app.config.update(self.config_anterior)
        self.tempdir.cleanup()

    def _csrf(self, ruta="/login"):
        with self.client.session_transaction() as sesion:
            token = sesion.get("_csrf_token")
        if not token:
            self.client.get(ruta)
            with self.client.session_transaction() as sesion:
                token = sesion["_csrf_token"]
        return token

    def _login(self, usuario="admin"):
        respuesta = self.client.post("/login", data={
            "_csrf_token": self._csrf(), "usuario": usuario, "clave": CLAVE_PRUEBA
        })
        self.assertEqual(respuesta.status_code, 302)
        self.client.get("/")
        return respuesta

    def _crear(self, nombre="Teclado", cantidad="3", categoria="Periféricos"):
        return self.client.post("/crear", data={
            "_csrf_token": self._csrf(), "nombre": nombre, "descripcion": "Producto de prueba",
            "cantidad": cantidad, "categoria": categoria, "stock_minimo": "5",
        })

    def _producto_id(self):
        with app_module.app.app_context():
            return app_module.get_db().execute("SELECT id FROM productos LIMIT 1").fetchone()["id"]

    def test_salud(self):
        respuesta = self.client.get("/salud")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json, {"estado": "ok"})

    def test_index_requiere_login(self):
        respuesta = self.client.get("/")
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta.headers["Location"], "/login")

    def test_login_y_logout(self):
        self._login()
        self.assertEqual(self.client.get("/").status_code, 200)
        respuesta = self.client.post("/logout", data={"_csrf_token": self._csrf()})
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(self.client.get("/").headers["Location"], "/login")

    def test_clave_incorrecta(self):
        respuesta = self.client.post("/login", data={
            "_csrf_token": self._csrf(), "usuario": "admin", "clave": "equivocada"
        })
        self.assertEqual(respuesta.status_code, 401)

    def test_limite_de_intentos(self):
        token = self._csrf()
        for _ in range(5):
            respuesta = self.client.post("/login", data={
                "_csrf_token": token, "usuario": "admin", "clave": "incorrecta"
            })
            self.assertEqual(respuesta.status_code, 401)
        respuesta = self.client.post("/login", data={
            "_csrf_token": token, "usuario": "admin", "clave": CLAVE_PRUEBA
        })
        self.assertEqual(respuesta.status_code, 429)

    def test_rechaza_csrf_invalido_en_login(self):
        respuesta = self.client.post("/login", data={"usuario": "admin", "clave": CLAVE_PRUEBA})
        self.assertEqual(respuesta.status_code, 400)

    def test_rechaza_csrf_invalido_en_crear(self):
        self._login()
        respuesta = self.client.post("/crear", data={"_csrf_token": "incorrecto"})
        self.assertEqual(respuesta.status_code, 400)

    def test_rechaza_csrf_no_ascii(self):
        self._csrf()
        respuesta = self.client.post("/login", data={"_csrf_token": "inválido", "usuario": "admin", "clave": CLAVE_PRUEBA})
        self.assertEqual(respuesta.status_code, 400)

    def test_crud_y_bitacora(self):
        self._login()
        self.assertEqual(self._crear().status_code, 302)
        producto_id = self._producto_id()
        self.assertIn(b"Teclado", self.client.get("/").data)
        respuesta = self.client.post(f"/editar/{producto_id}", data={
            "_csrf_token": self._csrf(), "nombre": "Teclado editado", "descripcion": "Actualizado",
            "cantidad": "12", "categoria": "Periféricos", "stock_minimo": "5",
        })
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(b"Teclado editado", self.client.get("/").data)
        self.assertEqual(self.client.get(f"/eliminar/{producto_id}").status_code, 200)
        self.assertEqual(self.client.post(f"/eliminar/{producto_id}", data={"_csrf_token": self._csrf()}).status_code, 302)
        with app_module.app.app_context():
            db = app_module.get_db()
            self.assertEqual(db.execute("SELECT COUNT(*) FROM productos").fetchone()[0], 0)
            historial = db.execute("SELECT accion, usuario FROM movimientos ORDER BY id").fetchall()
            self.assertEqual([fila["accion"] for fila in historial], ["Creación", "Edición", "Eliminación"])
            self.assertTrue(all(fila["usuario"] == "admin" for fila in historial))
        self.assertEqual(self.client.get("/movimientos").status_code, 200)

    def test_lector_no_puede_modificar_ni_consultar_bitacora(self):
        self._login()
        self._crear()
        producto_id = self._producto_id()
        self.client.post("/logout", data={"_csrf_token": self._csrf()})
        self._login("lector")
        self.assertIn(b"Teclado", self.client.get("/").data)
        self.assertEqual(self.client.get("/crear").status_code, 403)
        self.assertEqual(self._crear().status_code, 403)
        self.assertEqual(self.client.post(f"/editar/{producto_id}", data={"_csrf_token": self._csrf()}).status_code, 403)
        self.assertEqual(self.client.post(f"/eliminar/{producto_id}", data={"_csrf_token": self._csrf()}).status_code, 403)
        self.assertEqual(self.client.get("/movimientos").status_code, 403)

    def test_validacion_cantidad_y_recurso_inexistente(self):
        self._login()
        self.assertEqual(self._crear(cantidad="-5").status_code, 400)
        self.assertEqual(self._crear(cantidad="100001").status_code, 400)
        self.assertEqual(self.client.get("/editar/9999").status_code, 404)
        self.assertEqual(self.client.post("/eliminar/9999", data={"_csrf_token": self._csrf()}).status_code, 404)

    def test_filtros_y_stock_bajo(self):
        self._login()
        self._crear()
        self._crear("Monitor", "20", "Pantallas")
        respuesta = self.client.get("/?stock=bajo")
        self.assertIn(b"Teclado", respuesta.data)
        self.assertNotIn(b"Monitor", respuesta.data)
        respuesta = self.client.get("/?q=Monitor")
        self.assertIn(b"Monitor", respuesta.data)
        self.assertNotIn(b"Teclado", respuesta.data)

    def test_texto_html_escapado(self):
        self._login()
        self._crear("<b>Producto</b>")
        respuesta = self.client.get("/")
        self.assertIn(b"&lt;b&gt;Producto&lt;/b&gt;", respuesta.data)
        self.assertNotIn(b"<b>Producto</b>", respuesta.data)

    def test_cabeceras_y_cookie(self):
        respuesta = self.client.get("/login")
        self.assertEqual(respuesta.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(respuesta.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertIn("default-src 'self'", respuesta.headers["Content-Security-Policy"])
        self.assertNotIn("unsafe-inline", respuesta.headers["Content-Security-Policy"])
        self.assertEqual(respuesta.headers.get("Cache-Control"), "no-store")
        cookie = respuesta.headers.get("Set-Cookie", "")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)

    def test_migracion_conserva_productos(self):
        anterior = app_module.DATABASE
        legado = Path(self.tempdir.name) / "legado.db"
        with closing(sqlite3.connect(legado)) as db, db:
            db.execute("CREATE TABLE productos (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, descripcion TEXT NOT NULL, cantidad INTEGER NOT NULL)")
            db.execute("INSERT INTO productos VALUES (1, 'Producto previo', 'Datos', 8)")
        try:
            app_module.DATABASE = legado
            with app_module.app.app_context():
                app_module.init_db()
                app_module.init_db()
                fila = app_module.get_db().execute("SELECT * FROM productos WHERE id = 1").fetchone()
                self.assertEqual(fila["nombre"], "Producto previo")
                self.assertEqual(fila["cantidad"], 8)
                self.assertEqual(fila["categoria"], "General")
                self.assertEqual(fila["stock_minimo"], 5)
        finally:
            app_module.DATABASE = anterior

    def test_cli_crea_usuario_con_hash(self):
        resultado = app_module.app.test_cli_runner().invoke(args=["crear-usuario", "--usuario", "nuevo", "--rol", "lector"],
                                                             input=CLAVE_PRUEBA + "\n" + CLAVE_PRUEBA + "\n")
        self.assertEqual(resultado.exit_code, 0, resultado.output)
        with app_module.app.app_context():
            fila = app_module.get_db().execute("SELECT * FROM usuarios WHERE nombre = 'nuevo'").fetchone()
            self.assertEqual(fila["rol"], "lector")
            self.assertNotEqual(fila["clave_hash"], CLAVE_PRUEBA)


if __name__ == "__main__":
    unittest.main()
