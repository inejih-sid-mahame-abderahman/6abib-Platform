# =========================================================
# naje7/settings.py
# =========================================================
import os
import dj_database_url
from pathlib import Path

# =========================================================
# 0. LOAD .env FILE (so DATABASE_URL is available)
# =========================================================
try:
    from decouple import config as env_config
    _DATABASE_URL = env_config('DATABASE_URL', default='')
    _SECRET_KEY   = env_config('DJANGO_SECRET_KEY', default='django-insecure-REPLACE-THIS-WITH-A-RANDOM-STRING')
    _DEBUG_RAW    = env_config('DJANGO_DEBUG', default='False')
    _DEBUG        = str(_DEBUG_RAW).strip().lower() in ('1', 'true', 'yes', 'on')
except ImportError:
    _DATABASE_URL = os.environ.get('DATABASE_URL', '')
    _SECRET_KEY   = os.environ.get('DJANGO_SECRET_KEY', 'django-insecure-REPLACE-THIS-WITH-A-RANDOM-STRING')
    _DEBUG        = os.environ.get('DJANGO_DEBUG', 'False') == 'True'

BASE_DIR = Path(__file__).resolve().parent.parent

# =========================================================
# 1. CORE
# =========================================================
SECRET_KEY = _SECRET_KEY
DEBUG = _DEBUG
ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'daphne',
    'channels',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'core',
]

AUTH_USER_MODEL = 'core.User'

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'naje7.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'naje7.wsgi.application'
ASGI_APPLICATION = 'naje7.asgi.application'

# =========================================================
# 2. DATABASE — Neon PostgreSQL (temhidi) ONLY.
#    No SQLite fallback. Missing DATABASE_URL = hard crash.
# =========================================================
if not _DATABASE_URL:
    raise RuntimeError(
        "\n\n"
        "============================================================\n"
        " DATABASE_URL is not set!\n"
        "============================================================\n"
        " Create a file named '.env' next to manage.py with:\n"
        "\n"
        "   DATABASE_URL=postgresql://neondb_owner:...@...neon.tech/neondb?sslmode=require\n"
        "   DJANGO_SECRET_KEY=your-random-string\n"
        "   DJANGO_DEBUG=True\n"
        "\n"
        " Refusing to start so we never accidentally touch the\n"
        " old naje7 / SQLite database.\n"
        "============================================================\n"
    )

DATABASES = {
    'default': dj_database_url.config(
        default=_DATABASE_URL,
        conn_max_age=600,
        ssl_require=True,
    )
}

# Preserve everything parsed from the URL (sslmode, channel_binding),
# only ADD connect_timeout — never overwrite.
DATABASES['default'].setdefault('OPTIONS', {})
DATABASES['default']['OPTIONS'].setdefault('connect_timeout', 10)

# =========================================================
# 3. AUTH PASSWORD VALIDATORS
# =========================================================
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# =========================================================
# 4. INTERNATIONALIZATION
# =========================================================
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# =========================================================
# 5. STATIC FILES
# =========================================================
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Only include static/ dir if it actually exists (avoids W004 warning)
_STATIC_DIR = BASE_DIR / "static"
if _STATIC_DIR.exists():
    STATICFILES_DIRS = [_STATIC_DIR]
else:
    STATICFILES_DIRS = []

# Create staticfiles directory if it doesn't exist
if not os.path.exists(BASE_DIR / 'staticfiles'):
    os.makedirs(BASE_DIR / 'staticfiles', exist_ok=True)

# =========================================================
# 6. DEFAULT AUTO FIELD
# =========================================================
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# =========================================================
# 7. LOGGING
# =========================================================
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {'class': 'logging.StreamHandler'},
    },
    'root': {
        'handlers': ['console'],
        'level': 'WARNING',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': os.environ.get('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
    },
}