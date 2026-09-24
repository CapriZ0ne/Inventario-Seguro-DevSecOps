import sqlite3
import subprocess
import hashlib

# Vulnerabilidad intencional:
# contraseña escrita directamente dentro del código.
PASSWORD = "admin123"


def buscar_producto(nombre):
    conexion = sqlite3.connect("inventario.db")

    # Vulnerabilidad intencional:
    # entrada del usuario concatenada directamente en SQL.
    consulta = "SELECT * FROM productos WHERE nombre = '" + nombre + "'"

    return conexion.execute(consulta).fetchall()


def ejecutar_comando(comando):
    # Vulnerabilidad intencional:
    # shell=True puede permitir ejecutar comandos peligrosos.
    subprocess.run(comando, shell=True)


def generar_hash(clave):
    # Vulnerabilidad intencional:
    # MD5 es un algoritmo débil.
    return hashlib.md5(clave.encode()).hexdigest()