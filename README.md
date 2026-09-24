# Actividad 1 - Sistema de Automatización DevSecOps

## Proyecto

**Inventario Seguro**: aplicación web CRUD desarrollada con Python, Flask y SQLite.
Inventario Seguro es una aplicación Flask para administrar productos.

Inventario Seguro es una aplicación web Flask para administrar y controlar productos.


Permite:
- Crear productos.
- Listar productos.
- Editar productos.
- Eliminar productos.

## Ejecución local

### 1. Crear entorno virtual
```bash
python -m venv .venv
```

### 2. Activar el entorno

Windows PowerShell:
```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 4. Definir una clave secreta
PowerShell:
```powershell
$env:SECRET_KEY="una-clave-larga-y-segura"
```

### 5. Ejecutar
```bash
python app.py
```

Abrir:
`http://127.0.0.1:5000`

## Controles de seguridad incluidos
- Consultas SQL parametrizadas.
- Validación de entradas.
- Protección CSRF.
- Cabeceras HTTP de seguridad.
- Secretos fuera del repositorio.
- Pruebas automáticas.
- Gitleaks.
- Trivy.
- OWASP ZAP.
- Pipeline CI/CD con GitHub Actions.

## Evidencias recomendadas
1. Pantalla principal de la aplicación.
2. Crear un producto.
3. Editar un producto.
4. Eliminar un producto.
5. Archivo `.gitignore`.
6. Archivo `.github/workflows/devsecops.yml`.
7. Ejecución exitosa de GitHub Actions.
8. Resultado de Gitleaks.
9. Resultado de Trivy.
10. Resultado de OWASP ZAP.

## Control de versiones

Este proyecto utiliza Git para gestionar y documentar los cambios realizados durante su desarrollo.

