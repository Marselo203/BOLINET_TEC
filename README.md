# BOLINET_TEC — Sistema de Gestión Interna

> **Plataforma web interna** desarrollada en Django 5.2 para la gestión de inventario de equipos IT, mantenimientos técnicos, monitoreo de SIMs y streaming de señales.

---

## Tabla de Contenidos

1. [Descripción General](#descripción-general)
2. [Arquitectura del Proyecto](#arquitectura-del-proyecto)
3. [Módulos del Sistema](#módulos-del-sistema)
4. [Modelos de Base de Datos](#modelos-de-base-de-datos)
5. [Sistema de Roles y Permisos](#sistema-de-roles-y-permisos)
6. [Requisitos del Sistema](#requisitos-del-sistema)
7. [Instalación y Configuración](#instalación-y-configuración)
8. [Variables de Entorno (.env)](#variables-de-entorno-env)
9. [Base de Datos](#base-de-datos)
10. [Librerías y Dependencias](#librerías-y-dependencias)
11. [Ejecución del Servidor](#ejecución-del-servidor)
12. [Despliegue en Producción](#despliegue-en-producción)
13. [Jobs Programados (Cron)](#jobs-programados-cron)
14. [API REST](#api-rest)
15. [Estructura de Carpetas](#estructura-de-carpetas)
16. [Flujo de Autenticación](#flujo-de-autenticación)

---

## Descripción General

BOLINET_TEC es una plataforma web interna de Bolivia's Bolivisión construida con **Django 5.2** y **PostgreSQL**. Centraliza:

- 📦 **Inventario IT** — PCs, monitores, tablets, routers, switches, impresoras, toners, accesorios.
- 🔧 **Mantenimientos Técnicos y Reportes** — Gestión de mantenimientos (preventivos/correctivos), generación de informes de turno con operadores dinámicos y reportes exportables en PDF.
- 📡 **SIMs y Consumos** — Scrapers automáticos para consumo de datos de proveedores Entel y Tigo.
- 📺 **Monitores de Streaming y VNC** — Monitoreo en tiempo real de señales RTMP y visualización interactiva de scrapers Selenium vía VNC/noVNC.
- 🔐 **Control de Acceso (Hub)** — Portal dinámico de entrada (Hub) con sistema de tokens de sesión y acceso basado en roles por grupos de Django.

---

## Arquitectura del Proyecto

```
BOLINET_TEC/
├── core/               # App principal: configuración, modelos base, middleware
├── tecnica/            # Módulo de técnica: mantenimientos e inventario técnico
├── SISTEMAS/
│   ├── sims/           # Módulo de SIMs: scrapers Entel y Tigo, consumos
│   ├── mantenimiento/  # Módulo de mantenimiento de sistemas (SISTEMAS)
│   ├── impresoras/     # Módulo de gestión de impresoras y toners
│   ├── pages/          # Hub de módulos y dashboard
│   └── Monitores/      # Monitoreo de streaming RTMP y VNC Scrapers
├── templates/          # Templates base del proyecto
├── static/             # Archivos estáticos globales
├── media/              # Archivos subidos (fotos de equipos, mantenimientos)
└── logs/               # Logs del servidor Django
```

---

## Módulos del Sistema

### 1. `core` — Motor Central
- **Modelos base** para todo el sistema (ver sección de Modelos).
- **Middleware personalizado**: token de sesión, redirección por roles, no-cache, cambio forzado de contraseña.
- **Decoradores de acceso**: `@role_required()`, `RoleRequiredMixin`.
- **Sistema de tokens**: genera tokens de permisos al login, guardados en sesión.
- **Admin personalizado**: panel de administración Django con modelos registrados.

### 2. `tecnica` — Módulo de Técnica
Accesible desde el Hub principal en modo agrupado. Maneja dos vistas principales:

| Funcionalidad | URL | Rol |
|---|---|---|
| Dashboard del jefe | `/tecnica/jefe/dashboard/` | Jefe de Técnica |
| Dashboard del técnico | `/tecnica/tecnico/dashboard/` | Técnicos |
| Gestión de Informes de Turno | `/tecnica/jefe/informes/` | Jefe de Técnica |
| Crear Informe/Mantenimiento | `/tecnica/tecnico/informes/crear/` | Técnicos |
| Generación de PDF | `/tecnica/jefe/informes/<id>/pdf/` | Jefe de Técnica |
| Configurar Cargos/Op. por defecto | `/tecnica/admin/` | Jefe de Técnica |
| Ubicaciones CRUD | `/tecnica/ubicaciones/` | Jefe de Técnica |

**Novedades:** Generación de informes en PDF detallado con control de ingresos/salidas, operadores configurables por sistema (Selector de BD o Texto libre para pasantes), y flujo consolidado de mantenimiento preventivo y correctivo sin creación de registros fantasma.

### 3. `sims` — Consumos de SIMs
Accesible en `/reportes/sims/`. Gestiona SIMs de los proveedores **Entel** y **Tigo**.

- **Scrapers con Selenium**: `scraperENTEL.py`, `scraperTIGO.py`
- **Jobs automáticos (cron)**: se ejecutan a las 19:30 cada día.
- **Permisos especiales**: `core.run_entel`, `core.run_tigo`.
- Vista de reporte con tabla de consumos, filtros por región y mes.

### 4. `mantenimiento` — Mantenimiento SISTEMAS
Accesible en `/mantenimiento/`. Módulo interno del área de SISTEMAS (no confundir con `tecnica`).

### 5. `pages` — Dashboard y Hub
- `/` → Hub de módulos (entrada principal, redirige según tokens y roles).
- `/sistemas/` → Dashboard principal antiguo de sistemas.
- Página 403 personalizada para restricciones de acceso.

### 6. `Monitores` — Monitoreo RTMP y VNC
Accesible en `/monitor/`. Monitoreo en tiempo real de señales de streaming (servicios RTMP). Incluye integración con Xvfb y noVNC para poder ver interactivamente y en tiempo real el comportamiento de los scrapers automatizados creados con Selenium.

### 7. `impresoras` — Gestión de Impresoras
Accesible en `/impresoras/`. Manejo automatizado de entradas y salidas de toners y tintas, importaciones masivas por Excel y relación automática con los equipos en el inventario general.

---

## Modelos de Base de Datos

### `core` — Modelos de Inventario

| Modelo | Tabla BD | Descripción |
|---|---|---|
| `UserProfile` | *(sin tabla propia)* | Extensión del User con `force_password_change` |
| `Regiones` | `regiones` | Regiones/ciudades del país |
| `Area` | `area` | Áreas/departamentos de la organización |
| `Responsables` | `responsables` | Responsables de equipos |
| `Proveedor` | `proveedores` | Proveedores de SIMs y equipos |
| `Sims` | `sims` | SIMs con asignación a dispositivos |
| `Consumos` | `consumos` | Registro de consumo de datos por SIM |
| `Cuenta` | `cuentas` | Cuentas de proveedores (Tigo) |
| `CuentasTigoSims` | `cuentas_tigosims` | Relación Cuenta ↔ SIM |
| `PC` | `pcs` | Computadoras (con soft delete, QR) |
| `Tablet` | `tablets` | Tablets (con soft delete, QR) |
| `Switch` | `switches` | Switches de red (con soft delete, QR) |
| `Router` | `routers` | Routers de red (con soft delete, QR) |
| `Accesorio` | `accesorio` | Accesorios IT (con soft delete, QR) |
| `LectorLTO` | `lector_lto` | Lectores de cinta LTO |
| `EnDeCoder` | `en_de_coder` | Encoders/Decoders de video |
| `Impresora` | `impresoras` | Impresoras |
| `MemoriasRam` | `memorias_ram` | Memorias RAM |
| `MemoriasRom` | `memorias_rom` | Discos/almacenamiento |
| `Monitores` | `monitores` | Monitores de escritorio |
| `Motherboards` | `motherboards` | Placas madre |
| `Procesadores` | `procesadores` | CPUs |
| `TarjetaVideo` | `tarjetas_videos` | GPUs |
| `DispositivoTecnica` | `dispositivos_tecnica` | Dispositivos técnicos (base) |
| `MochilasUm` | `mochilas_um` | Mochilas UM (hereda DispositivoTecnica) |
| `Roumod` | `roumod` | Routers/módems técnicos |
| `Camaras` | `camaras` | Cámaras con SIM |
| `CelularesR` | `celulares_r` | Celulares de reporte |
| `CelularesCamco` | `celulares_camco` | Celulares CAMCO |

> **Mixins:**
> - `AuditFieldsMixin` → agrega `created_at`, `updated_at`, `created_by`, `updated_by`.
> - `TimeStampedSoftDelete` → hereda de `AuditFieldsMixin` + agrega `is_deleted` (soft delete).

### `tecnica` — Modelos de Técnica

| Modelo | Descripción |
|---|---|
| `UbicacionTecnica` | Ubicaciones físicas de equipos técnicos |
| `EquipoTecnica` | Equipos en el área técnica (con foto, región, área, responsable) |
| `InformeTurno` | Informes de turno, que fungen como mantenimientos preventivos o correctivos |
| `DetalleSenal` / `DetallePrograma` | Detalles de reportes sobre señales y programas |
| `CargoOperador` | Tipos de cargo técnico en el informe (con boolean de `usar_texto_libre`) |
| `DetalleOperador` | Asignación de responsables al informe (FK o Texto Libre para pasantes) |
| `AsignacionOperadorDefault` | Precarga de responsables por defecto según región y turno |
| `Mantenimiento` | (Legado/Alternativo) Órdenes de mantenimiento |

**Estados del Mantenimiento:**
```
PENDIENTE → EN CURSO → COMPLETADO / COMPLETADO_CON_RETRASO / EXPIRADO
```

**Flujo de Aprobación del Jefe:**
```
PENDIENTE_REVISION → APROBADO / RECHAZADO
```

---

## Sistema de Roles y Permisos

### Grupos de Django

| Grupo | Acceso |
|---|---|
| `Jefe de Técnica` | Módulo Técnica completo (dashboard jefe, programar, revisar, inventario) |
| `Técnicos` | Dashboard técnico, llenar mantenimientos asignados |
| `Jefe_de_Sistemas` | Acceso a TODOS los módulos (Sistemas + Técnica + Admin) |
| `Sistemas` | Solo módulos de SISTEMAS (mantenimiento, SIMs, monitores) |
| `Admin` | Sistemas + Técnica + Admin |

### Decoradores de Acceso

```python
from core.decorators import role_required, is_sistemas

# Para vistas de función
@role_required(is_sistemas)
def mi_vista(request): ...

# Para CBVs
class MiVista(LoginRequiredMixin, RoleRequiredMixin, ListView):
    def test_func(self):
        return can_view_informes_turno(self.request.user)
```

### Token de Sesión

Al iniciar sesión, el middleware `TokenMiddleware` genera automáticamente un token con:
- `user_id`, `username`, `groups`, `permissions`
- `is_staff`, `is_superuser`
- `modules` (lista de módulos accesibles)
- `generated_at` (expira en 8 horas)

El token se regenera automáticamente si los grupos del usuario cambian.

---

## Requisitos del Sistema

### Software requerido

| Software | Versión mínima | Uso |
|---|---|---|
| Python | 3.11+ | Runtime principal |
| PostgreSQL | 14+ | Base de datos principal |
| Redis | 6+ | Cache y sesiones |
| Tesseract OCR | 5+ | Lectura de imágenes (scrapers) |
| Firefox (headless) | 100+ | Selenium para scrapers |
| GeckoDriver | compatible | Driver para Selenium/Firefox |

### Python (librerías principales)

Ver `requirements.txt` para versiones exactas. Resumen por categoría:

**Django y extensiones:**
```
Django==5.2.7
djangorestframework==3.16.1
django-crontab==0.7.1
django-htmx==1.26.0
django-select2==8.4.1
django-appconf==1.1.0
```

**Base de datos:**
```
psycopg==3.2.10
psycopg-binary==3.2.10
```

**Servidor web:**
```
gunicorn==23.0.0
whitenoise==6.8.2
```

**Scraping y automatización:**
```
selenium==4.36.0
webdriver-manager==4.0.2
playwright (playwright_adapter.py)
```

**Procesamiento de imágenes:**
```
pillow==11.3.0
opencv-python-headless==4.12.0.88
pytesseract==0.3.13
```

**Generación de PDFs y reportes:**
```
reportlab==4.4.4
openpyxl==3.1.5
```

**Datos y análisis:**
```
pandas==2.3.3
numpy==2.2.6
scipy==1.16.2
```

**Utilidades:**
```
python-dotenv==1.1.1
qrcode==8.2
requests==2.32.5
Flask==3.1.2
```

---

## Instalación y Configuración

### 1. Clonar el repositorio

```bash
git clone <url-del-repositorio>
cd BOLINET_TEC
```

### 2. Crear y activar entorno virtual

```bash
python3 -m venv .venv
source .venv/bin/activate   # Linux/Mac
# .venv\Scripts\activate    # Windows
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Copiar y configurar variables de entorno

```bash
cp .env.example .env
# Editar .env con los valores correctos (ver sección Variables de Entorno)
```

### 5. Configurar PostgreSQL

```bash
sudo -u postgres psql
CREATE DATABASE "Bolinet" ENCODING 'UTF8';
CREATE USER postgres WITH PASSWORD 'tu_password';
GRANT ALL PRIVILEGES ON DATABASE "Bolinet" TO postgres;
\q
```

### 6. Aplicar migraciones

```bash
python manage.py migrate
```

### 7. Crear superusuario

```bash
python manage.py createsuperuser
```

### 8. Recolectar archivos estáticos

```bash
python manage.py collectstatic --noinput
```

### 9. Crear grupos de usuarios (desde el Admin)

Acceder a `/admin/` → **Grupos** y crear:
- `Jefe de Técnica`
- `Técnicos`
- `Jefe_de_Sistemas`
- `Sistemas`
- `Admin`

---

## Variables de Entorno (.env)

Crear archivo `.env` en la raíz del proyecto con:

```env
# Django
DJANGO_SECRET_KEY=tu-clave-secreta-muy-larga-y-segura
DJANGO_DEBUG=0

# PostgreSQL
POSTGRES_DB=Bolinet
POSTGRES_USER=postgres
POSTGRES_PASSWORD=tu_password
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432

# APIs externas
UPTIMEROBOT_API_KEY=tu_api_key
TELEGRAM_BOT_TOKEN=tu_bot_token
```

> ⚠️ **ADVERTENCIA**: Nunca subas el archivo `.env` al repositorio. Asegúrate que está en `.gitignore`.

---

## Base de Datos

El proyecto usa **PostgreSQL** con el backend `django.db.backends.postgresql`.

### Extensiones PostgreSQL requeridas

```sql
-- Extensión para índices GIN (usados en modelos PC, Accesorio)
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

### Estructura de Migraciones

Cada app tiene su propia carpeta `migrations/`:
- `core/migrations/` — Modelos de inventario IT
- `tecnica/migrations/` — EquipoTecnica, Mantenimiento, FotoMantenimiento
- `pages/migrations/` — Modelos del dashboard

### Soft Delete

Los modelos `PC`, `Tablet`, `Switch`, `Router`, `Accesorio`, `LectorLTO`, `EnDeCoder`, `Impresora` usan **soft delete** (campo `is_deleted`). Al "eliminar" un registro, se marca como `is_deleted=True` en lugar de borrarlo físicamente.

---

## Librerías y Dependencias

### Descripción detallada de cada librería principal

| Librería | Versión | Para qué se usa |
|---|---|---|
| `Django` | 5.2.7 | Framework web principal |
| `djangorestframework` | 3.16.1 | API REST (endpoints `/api/`) |
| `django-crontab` | 0.7.1 | Tareas programadas (scrapers SIM) |
| `django-htmx` | 1.26.0 | Peticiones AJAX/HTMX en templates |
| `django-select2` | 8.4.1 | Campos de selección mejorados en forms |
| `psycopg` | 3.2.10 | Driver PostgreSQL (async-compatible) |
| `gunicorn` | 23.0.0 | Servidor WSGI para producción |
| `whitenoise` | 6.8.2 | Servir archivos estáticos sin Nginx |
| `python-dotenv` | 1.1.1 | Leer variables de entorno desde `.env` |
| `reportlab` | 4.4.4 | Generación de PDFs programáticos |
| `openpyxl` | 3.1.5 | Lectura/escritura de archivos Excel |
| `pandas` | 2.3.3 | Análisis y manipulación de datos |
| `numpy` | 2.2.6 | Cálculos numéricos y arrays |
| `scipy` | 1.16.2 | Algoritmos científicos |
| `pillow` | 11.3.0 | Manejo de imágenes (fotos de equipos) |
| `opencv-python-headless` | 4.12.0.88 | Procesamiento de imágenes (scrapers) |
| `pytesseract` | 0.3.13 | OCR — lectura de texto en imágenes |
| `selenium` | 4.36.0 | Automatización web (scrapers) |
| `webdriver-manager` | 4.0.2 | Gestión automática de WebDrivers |
| `qrcode` | 8.2 | Generación de códigos QR para equipos |
| `requests` | 2.32.5 | Peticiones HTTP (APIs externas) |
| `Flask` | 3.1.2 | Servidor auxiliar para algunos servicios |

---

## Ejecución del Servidor

### Desarrollo local

```bash
source .venv/bin/activate
python manage.py runserver 0.0.0.0:8000
```

### Verificar estado del sistema

```bash
python manage.py check
python manage.py showmigrations
```

---

## Despliegue en Producción

El proyecto incluye configuración para despliegue con **systemd** y **Gunicorn**.

### Servicio systemd

El archivo `bolinet-django.service` configura el servicio del sistema:

```bash
# Copiar el servicio
sudo cp bolinet-django.service /etc/systemd/system/

# Recargar systemd
sudo systemctl daemon-reload

# Habilitar e iniciar
sudo systemctl enable bolinet-django
sudo systemctl start bolinet-django

# Ver estado
sudo systemctl status bolinet-django
```

### Configuración de Gunicorn

```bash
# Ejecución manual (para pruebas)
gunicorn core.wsgi:application --bind 0.0.0.0:8000 --workers 4
```

### Configuración de Nginx (recomendado)

```nginx
server {
    listen 80;
    server_name tu-dominio.com;

    location /static/ {
        alias /srv/django/BOLINET_TEC/staticfiles/;
    }

    location /media/ {
        alias /srv/django/BOLINET_TEC/media/;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### Variables de producción críticas

```env
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=clave-muy-larga-y-aleatoria-de-50-chars-minimo
ALLOWED_HOSTS=tu-dominio.com,www.tu-dominio.com
```

---

## Jobs Programados (Cron)

Los scrapers de SIM se ejecutan automáticamente mediante `django-crontab`.

### Configuración en `settings.py`

```python
CRONJOBS = [
    ('30 19 * * *', 'sims.cron.job_entel'),  # 19:30 todos los días
    ('30 19 * * *', 'sims.cron.job_tigo'),   # 19:30 todos los días
]
```

### Gestión de cron jobs

```bash
# Agregar los jobs al crontab del sistema
python manage.py crontab add

# Ver jobs instalados
python manage.py crontab show

# Quitar los jobs
python manage.py crontab remove
```

### Logs del cron

```bash
tail -f /var/log/django-cron.log
```

---

## API REST

El sistema expone endpoints REST usando **Django REST Framework**.

### Endpoint Principal

```
GET /api/sims/
```

### Endpoints AJAX (Técnica)

| Endpoint | Descripción |
|---|---|
| `GET /tecnica/api/search/ubicacion/?q=...` | Búsqueda de ubicaciones |
| `GET /tecnica/api/search/equipo/?q=...` | Búsqueda de equipos técnicos |
| `GET /tecnica/api/search/tecnico/?q=...` | Búsqueda de técnicos |
| `GET /tecnica/api/search/region/?q=...` | Búsqueda de regiones |
| `GET /tecnica/api/search/area/?q=...` | Búsqueda de áreas |
| `GET /tecnica/api/search/responsable/?q=...` | Búsqueda de responsables |
| `GET/POST /tecnica/api/modal/ubicacion/` | Form modal de ubicación |
| `GET/POST /tecnica/api/modal/region/` | Form modal de región |
| `GET/POST /tecnica/api/modal/area/` | Form modal de área |
| `GET/POST /tecnica/api/modal/responsable/` | Form modal de responsable |
| `GET/POST /tecnica/api/modal/equipo/` | Form modal de equipo |

### Configuración DRF

```python
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
}
```

---

## Estructura de Carpetas

```
BOLINET_TEC/
│
├── core/                           # App principal Django
│   ├── models.py                   # 22 modelos de inventario IT
│   ├── settings.py                 # Configuración global del proyecto
│   ├── urls.py                     # URLs raíz
│   ├── middleware.py               # TokenMiddleware, NoCacheMiddleware, etc.
│   ├── auth_token.py               # Sistema de tokens de sesión
│   ├── decorators.py               # @role_required, RoleRequiredMixin
│   ├── admin.py                    # Admin Django personalizado
│   ├── context_processors.py       # Procesadores de contexto de templates
│   ├── api.py                      # Configuración del router DRF
│   ├── migrations/                 # Migraciones de la BD
│   └── management/                 # Comandos de gestión personalizados
│
├── tecnica/                        # Módulo técnica
│   ├── models.py                   # EquipoTecnica, Mantenimiento, etc.
│   ├── views.py                    # Vistas principales
│   ├── views_api.py                # Endpoints AJAX
│   ├── views_pdf.py                # Exportación a PDF
│   ├── forms.py                    # Formularios Django
│   ├── urls.py                     # URLs del módulo
│   ├── templates/tecnica/          # Templates HTML del módulo
│   └── migrations/
│
├── SISTEMAS/
│   ├── sims/                       # Módulo SIMs
│   │   ├── scraperENTEL.py         # Scraper para consumos Entel
│   │   ├── scraperTIGO.py          # Scraper para consumos Tigo
│   │   ├── views.py                # Vistas de reportes SIM
│   │   ├── cron.py                 # Entry points para cron
│   │   ├── tasks.py                # Tareas asíncronas
│   │   └── urls.py
│   │
│   ├── mantenimiento/              # Módulo mantenimiento SISTEMAS
│   │   ├── views.py
│   │   └── urls.py
│   │
│   ├── pages/                      # Dashboard y hub de módulos
│   │   ├── views.py                # Dashboard, hub, 403
│   │   ├── models.py
│   │   └── urls.py
│   │
│   └── Monitores/                  # Monitoreo RTMP
│       └── urls.py
│
├── templates/                      # Templates base globales
│   ├── base.html
│   ├── base_sistemas.html
│   └── registration/               # Login, password change
│
├── static/                         # CSS, JS, imágenes estáticos
├── staticfiles/                    # collectstatic output
├── media/                          # Fotos subidas por usuarios
│   ├── equipos/                    # Fotos de EquipoTecnica
│   └── mantenimientos/             # Fotos de FotoMantenimiento
│
├── logs/                           # Logs del servidor
│   └── django.log
│
├── .env                            # Variables de entorno (NO subir a Git)
├── requirements.txt                # Dependencias Python
├── manage.py                       # CLI de Django
├── bolinet-django.service          # Servicio systemd
└── generador_qr.py                 # Script para generación de QRs
```

---

## Flujo de Autenticación

```
Usuario accede → Login (/accounts/login/)
       ↓
Django autentica credenciales
       ↓
TokenMiddleware genera token de sesión con:
  - grupos, permisos, módulos accesibles
       ↓
Redirección según rol:
  ├── Jefe de Técnica → /tecnica/jefe/dashboard/
  ├── Técnicos        → /tecnica/tecnico/dashboard/
  ├── Jefe_Sistemas   → /hub/ (todos los módulos)
  ├── Sistemas        → / (dashboard SISTEMAS)
  └── Staff/Admin     → /hub/
       ↓
Cada vista protegida verifica rol via @role_required
  ├── Sin autenticación → /accounts/login/?next=...
  └── Autenticado sin rol → su propio dashboard (evita bucle)
       ↓
Al cerrar sesión:
  - Token eliminado de la sesión
  - NoCacheMiddleware fuerza reautenticación (no-store)
```

---

## Comandos de Gestión Útiles

```bash
# Revisar migraciones pendientes
python manage.py showmigrations

# Crear migraciones nuevas
python manage.py makemigrations

# Shell interactivo con contexto Django
python manage.py shell

# Ver URLs registradas
python manage.py show_urls   # requiere django-extensions

# Limpiar jobs de cron
python manage.py crontab remove

# Instalar jobs de cron
python manage.py crontab add
```

---

## Contacto y Mantenimiento

**Proyecto:** BOLINET_TEC  
**Organización:** Bolivisión  
**Framework:** Django 5.2.7  
**Base de Datos:** PostgreSQL 14+  
**Lenguaje:** Python 3.11+  

> Para reportar bugs o solicitar nuevas funcionalidades, contactar al equipo de sistemas de Bolivisión.
