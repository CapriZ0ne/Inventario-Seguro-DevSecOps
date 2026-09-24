# Actividad 1 — DevSecOps

## 1. Aplicación elegida

Se desarrolló **Inventario Seguro**, una aplicación web que administra productos mediante operaciones CRUD.

CRUD:
- **Create:** crear productos.
- **Read:** visualizar el listado.
- **Update:** modificar productos.
- **Delete:** eliminar productos.

Tecnologías:
- Python
- Flask
- SQLite
- GitHub
- GitHub Actions
- Docker

---

## 2. Ciclo DevSecOps propuesto

### Planificación
Se definen requisitos funcionales y de seguridad.

### Desarrollo
Se implementa el CRUD con validación de datos, consultas parametrizadas y protección CSRF.

### Integración continua
Cada `push` o `pull request` ejecuta pruebas automáticas y controles de seguridad.

### Seguridad automatizada
Se ejecutan escaneos de secretos, vulnerabilidades y pruebas dinámicas.

### Build
Se construye una imagen Docker solamente si las validaciones anteriores son satisfactorias.

### Entrega continua
La imagen queda preparada para ser desplegada después de superar los controles de calidad y seguridad.

### Operación
En un entorno real se agregarían monitoreo, actualización de dependencias y gestión centralizada de secretos.

---

## 3. Cinco riesgos de seguridad y su mitigación

| Riesgo | Impacto | Mitigación aplicada | Herramienta asociada |
|---|---|---|---|
| Inyección SQL | Lectura/modificación no autorizada de datos | Consultas parametrizadas | SonarQube / SAST |
| XSS | Ejecución de código malicioso en el navegador | Autoescape de Jinja, validación y CSP | OWASP ZAP |
| Secretos expuestos | Robo de credenciales o claves | Variables de entorno y `.gitignore` | Gitleaks |
| Dependencias vulnerables | Explotación de fallos conocidos | Escaneo periódico de dependencias | Trivy / Snyk |
| Peticiones falsificadas (CSRF) | Acciones realizadas sin consentimiento | Token CSRF en operaciones de escritura | OWASP ZAP + pruebas automáticas |

---

## 4. Cinco reglas de seguridad automáticas

1. **No permitir secretos en el repositorio.**  
   Gitleaks analiza cada `push` y `pull request`. Si encuentra una credencial, el pipeline falla.

2. **No permitir vulnerabilidades HIGH o CRITICAL.**  
   Trivy inspecciona archivos y dependencias. Si detecta vulnerabilidades de severidad alta o crítica, el pipeline falla.

3. **No construir la aplicación si las pruebas fallan.**  
   Se ejecuta la suite de pruebas antes del build. Un fallo impide continuar.

4. **No entregar una imagen Docker si no supera los controles anteriores.**  
   La construcción se ejecuta después de pruebas, Gitleaks y Trivy.

5. **Ejecutar DAST antes de considerar aprobada la entrega.**  
   OWASP ZAP realiza un análisis dinámico contra la aplicación en ejecución. Si encuentra fallos configurados como bloqueantes, el pipeline falla.

---

## 5. Herramientas investigadas

### Gitleaks
Detecta contraseñas, tokens, claves API y otros secretos que hayan sido incorporados accidentalmente al repositorio.

### SonarQube
Realiza análisis estático del código y permite detectar problemas de calidad, vulnerabilidades y patrones inseguros.

### Snyk
Analiza dependencias y ayuda a detectar vulnerabilidades conocidas en paquetes de terceros.

### Trivy
Escanea dependencias, sistema de archivos e imágenes de contenedores, identificando vulnerabilidades conocidas.

### OWASP ZAP
Realiza pruebas dinámicas sobre una aplicación en ejecución, simulando peticiones maliciosas y detectando problemas de seguridad web.

---

## 6. CI/CD

Flujo utilizado:

`Código → Pruebas → Gitleaks → Trivy → Build Docker → OWASP ZAP → Entrega`

**CI (Integración Continua):**
- descarga del código;
- instalación de dependencias;
- ejecución de pruebas;
- validaciones automáticas de seguridad.

**CD (Entrega Continua):**
- construcción de una imagen Docker preparada para despliegue después de superar todos los controles.

---

## 7. Evidencias para la presentación

Capturar:
1. Código de `app.py`.
2. Aplicación ejecutándose.
3. Crear producto.
4. Listar productos.
5. Editar producto.
6. Eliminar producto.
7. Repositorio GitHub.
8. Workflow de GitHub Actions.
9. Ejecución satisfactoria del pipeline.
10. Resultados de Gitleaks, Trivy y OWASP ZAP.

---

## 8. Estructura sugerida de la presentación

1. Portada.
2. Objetivo del proyecto.
3. Descripción de la aplicación.
4. CRUD implementado.
5. Ciclo DevSecOps.
6. Ciclo CI/CD.
7. Cinco riesgos de seguridad.
8. Mitigaciones.
9. Cinco reglas automáticas.
10. Herramientas utilizadas.
11. Evidencia de código.
12. Evidencia de ejecución.
13. Evidencia del pipeline.
14. Conclusiones.
