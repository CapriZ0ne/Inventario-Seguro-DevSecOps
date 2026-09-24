import os
import tempfile
import unittest
from pathlib import Path

import app as app_module


class InventarioTestCase(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        app_module.DATABASE = Path(self.tempdir.name) / "test.db"
        app_module.app.config.update(TESTING=True, SECRET_KEY="test-secret")
        self.client = app_module.app.test_client()
        with app_module.app.app_context():
            app_module.init_db()

    def tearDown(self):
        self.tempdir.cleanup()

    def _csrf(self):
        with self.client.session_transaction() as sess:
            token = sess.get("_csrf_token")
        if not token:
            self.client.get("/crear")
            with self.client.session_transaction() as sess:
                token = sess["_csrf_token"]
        return token

    def test_index_responde_200(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Inventario Seguro", response.data)

    def test_crud_basico(self):
        token = self._csrf()
        response = self.client.post(
            "/crear",
            data={
                "_csrf_token": token,
                "nombre": "Teclado",
                "descripcion": "Teclado mecanico",
                "cantidad": "3",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Teclado", response.data)

    def test_rechaza_csrf_invalido(self):
        response = self.client.post(
            "/crear",
            data={
                "_csrf_token": "incorrecto",
                "nombre": "Mouse",
                "descripcion": "Mouse gamer",
                "cantidad": "1",
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_validacion_cantidad(self):
        token = self._csrf()
        response = self.client.post(
            "/crear",
            data={
                "_csrf_token": token,
                "nombre": "Monitor",
                "descripcion": "Monitor 24 pulgadas",
                "cantidad": "-5",
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_cabeceras_seguridad(self):
        response = self.client.get("/")
        self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertIn("default-src 'self'", response.headers.get("Content-Security-Policy", ""))


if __name__ == "__main__":
    unittest.main()
