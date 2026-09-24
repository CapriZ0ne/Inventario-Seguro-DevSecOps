import sqlite3
import hashlib
import os


# La contraseña ya no queda escrita directamente en el código.
PASSWORD = os.getenv("APP_PASSWORD")


def buscar_producto(nombre):
    conexion = sqlite3.connect("inventario.db")

    # Consulta parametrizada para evitar inyección SQL.
    consulta = "SELECT * FROM productos WHERE nombre = ?"

    resultado = conexion.execute(consulta, (nombre,)).fetchall()
    conexion.close()

    return resultado


def generar_hash(clave):
    # SHA-256 reemplaza el algoritmo MD5 utilizado anteriormente.
    return hashlib.sha256(clave.encode()).hexdigest()