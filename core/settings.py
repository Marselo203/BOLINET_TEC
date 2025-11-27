#core/settings.py
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "tecnica:portal"
LOGOUT_REDIRECT_URL = "login"
UPTIMEROBOT_API_KEY = os.environ.get("UPTIMEROBOT_API_KEY", "u3011488-36da749fa459a9ea5a815f0d")

# Cookies y sesión (ajusta en prod)
SESSION_COOKIE_AGE = 60*60*8
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
LANGUAGE_CODE = "es"        # o "es-es"
TIME_ZONE = "America/La_Paz"  
USE_TZ = True
USE_I18N = True

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "qwerty123")
DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"
# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-x7=e_2o7a8x3#bi86q^b1_ks4zn-!t@%1=*_(*!34%adr$iha+'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = ["*"]

# Application definition

INSTALLED_APPS = [
    'django_crontab',
    "pages.apps.PagesConfig",
    "sims.apps.SimsConfig",
    "core.apps.CoreConfig",          
    "rest_framework",
    "django_select2",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "mantenimiento.apps.MantenimientoConfig",
    "tecnica.apps.TecnicaConfig",
]
CRONJOBS = [
    # formato: (minuto, hora, día, mes, día_semana, comando)
    ('30 19 * * *', 'sims.cron.job_entel'),
    ('30 19 * * *', 'sims.cron.job_tigo'),
]
CRONTAB_COMMAND_PREFIX = f'PATH=/usr/local/bin:/usr/bin:/bin; cd {BASE_DIR}'
# Loggea stdout/stderr de los cron a un archivo
CRONTAB_COMMAND_SUFFIX = '>> /var/log/django-cron.log 2>&1'
MIDDLEWARE = [
    "whitenoise.middleware.WhiteNoiseMiddleware", 
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",   # ← AÑADE, justo después de SessionMiddleware
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],  # ← carpeta de templates del proyecto
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": [
            "django.template.context_processors.debug",
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
        ]},
    },
]

WSGI_APPLICATION = 'core.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

DATABASES = {
   "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "ReportesDB"),
        "USER": os.getenv("POSTGRES_USER", "ROOT"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", "QWERTY123"),
        "HOST": os.getenv("POSTGRES_HOST", "db"),
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
    }
}


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
}
# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
# Cache simple para progreso (dev)
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "local-cache"}
}
STATICFILES_DIRS = [
    BASE_DIR / "static",   # opcional; quítala si no tienes esa carpeta
]
STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"
# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
