# Inventario Seguro — DevSecOps

Sistema web de gestión de inventario desarrollado con **Python, Flask y SQLite**. Nació como un proyecto académico de automatización DevSecOps y evolucionó a una aplicación con control de acceso, registro de operaciones y un pipeline de seguridad.

![Vista previa del dashboard con datos ficticios](docs/dashboard.png)

*Vista estática generada a partir de la plantilla de la aplicación con datos de demostración; no contiene información de un inventario real.*

## Funcionalidades

- Dashboard con cantidad de productos, unidades, categorías y alertas de stock bajo.
- Gestión de productos (crear, consultar, editar y eliminar), categorías y stock mínimo.
- Búsqueda y filtros.
- Autenticación con contraseñas almacenadas mediante hashing scrypt, protección CSRF y sesiones.
- Roles de administrador (gestión y movimientos) y lector (consulta).
- Bitácora de creación, modificación y eliminación de productos.
- Migración automática que conserva los productos de la versión inicial.

## Tecnologías

| Aplicación | DevSecOps |
|---|---|
| Python 3.12, Flask, Jinja2 | Git y GitHub Actions |
| SQLite, HTML y CSS | Gitleaks y Trivy |
| Werkzeug, unittest | Docker y OWASP ZAP |
| Gunicorn | Integración continua |

## Arquitectura

```mermaid
flowchart LR
    U[Usuario] --> F[Flask / Jinja2]
    F --> A[Autenticación y roles]
    A --> I[Gestión de inventario]
    I --> B[(SQLite)]
    I --> R[Bitácora]
    R --> B
    G[GitHub Actions] --> T[Pruebas unittest]
    T --> S[Gitleaks y Trivy]
    S --> D[Imagen Docker]
    D --> Z[OWASP ZAP baseline]
```

## Ejecutar localmente

Requisitos: Python 3.12 y Git. Clona el repositorio:

```bash
git clone https://github.com/CapriZ0ne/Inventario-Seguro-DevSecOps.git
cd Inventario-Seguro-DevSecOps
python -m venv .venv
```

Activa el entorno:

- Windows PowerShell: ` .\.venv\Scripts\Activate.ps1 `
- macOS/Linux: `source .venv/bin/activate`

Instala las dependencias:

```bash
python -m pip install -r requirements.txt
```

En Windows PowerShell, genera una clave de sesión en el entorno:

```powershell
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```

En macOS/Linux:

```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
```

Conserva la clave de forma privada y estable si deseas mantener las sesiones entre reinicios. Para la primera ejecución, crea una cuenta de administrador. La aplicación pedirá una contraseña de al menos 12 caracteres sin mostrarla en pantalla.

```bash
python -m flask --app app crear-usuario --usuario admin --rol admin
python app.py
```

Abre **http://127.0.0.1:5000** e inicia sesión con tu cuenta. Para crear un usuario de solo lectura:

```bash
python -m flask --app app crear-usuario --usuario consulta --rol lector
```

No existen usuarios ni contraseñas por defecto en el repositorio.

### Docker

Crea un archivo `.env` local (utiliza `.env.example` como referencia) con una clave aleatoria propia de al menos 32 caracteres y `COOKIE_SECURE=0` para la prueba en HTTP local. No subas ese archivo a Git.

```bash
docker build -t inventario-seguro .
docker volume create inventario_data
docker run --rm -it --env-file .env -v inventario_data:/app/data inventario-seguro python -m flask --app app crear-usuario --usuario admin --rol admin
docker run --rm --name inventario --env-file .env -p 127.0.0.1:5000:5000 -v inventario_data:/app/data inventario-seguro
```

La imagen usa Gunicorn y un usuario del sistema sin privilegios de administrador. El volumen mantiene los datos cuando se recrea el contenedor. Si ya usabas SQLite en la versión anterior, conserva una copia de `inventario.db` antes de actualizar y deja que la aplicación migre el esquema al iniciar.

## Seguridad y pruebas

Ejecuta las pruebas locales con:

```bash
python -m unittest discover -s tests -v
```

La suite contiene 16 pruebas: autenticación, cierre de sesión, limitación de intentos, permisos por rol, CSRF, CRUD y bitácora, validación, filtros, escape HTML, cabeceras HTTP, creación de usuarios y migración de datos.

### Pipeline de integración continua

El [workflow de GitHub Actions](.github/workflows/devsecops.yml) se ejecuta al actualizar `main` o `develop`, abrir una solicitud de cambios a `main` o iniciarlo manualmente:

1. Instala dependencias y ejecuta las pruebas.
2. Gitleaks analiza el historial en busca de secretos.
3. Trivy revisa las dependencias y bloquea vulnerabilidades HIGH/CRITICAL.
4. Construye y analiza la imagen Docker con Trivy. Se bloquean hallazgos HIGH/CRITICAL con corrección disponible; los no corregibles requieren revisión adicional.
5. Inicia un contenedor de prueba aislado y ejecuta un análisis pasivo OWASP ZAP sobre el acceso público. Las reglas críticas definidas en `.zap/reglas.tsv` bloquean el flujo; las advertencias se conservan en el informe.

Las acciones de terceros se fijan a commits identificados de sus versiones oficiales. Consulta los resultados reales en [Actions](https://github.com/CapriZ0ne/Inventario-Seguro-DevSecOps/actions).

## Alcance y límites

Es un proyecto educativo y de portafolio, no una certificación de seguridad ni un producto auditado para producción. ZAP baseline revisa únicamente las rutas accesibles sin autenticación; los permisos y los flujos privados se comprueban mediante la suite de pruebas. Para un despliegue público se requiere HTTPS con `COOKIE_SECURE=1`, gestión segura de secretos, respaldos, monitoreo, revisión de seguridad adicional y configuración de límites de acceso adecuada al proxy utilizado. La bitácora está en SQLite y no es inmutable.

El informe histórico de la actividad original se conserva en [docs/Actividad_1_Informe.md](docs/Actividad_1_Informe.md).
