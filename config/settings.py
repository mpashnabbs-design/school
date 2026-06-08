import sys
from pathlib import Path
import os

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-dev-key-change-in-production')
DEBUG = os.getenv('DEBUG', 'True').lower() == 'true'
ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

REDIS_URL = os.getenv('REDIS_URL', 'redis://127.0.0.1:6379/0')
# redis-py 5+ defaults to RESP3 (HELLO) — سرورهای قدیمی Windows/Memurai نمی‌فهمند
REDIS_PROTOCOL = int(os.getenv('REDIS_PROTOCOL', '2'))
USE_REDIS = os.getenv('USE_REDIS', 'True').lower() == 'true'

def _redis_channel_hosts(url: str) -> list[dict]:
    # socket_timeout=None — BZPOPMIN تا ۵ ثانیه block می‌کند؛ timeout پیش‌فرض redis-py=5s باعث خطا می‌شود
    return [{
        'address': url,
        'protocol': REDIS_PROTOCOL,
        'socket_timeout': None,
        'socket_connect_timeout': 5,
    }]

INSTALLED_APPS = [
    'daphne',
    'unfold',
    'unfold.contrib.filters',
    'unfold.contrib.forms',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'channels',
    'rest_framework',
    'django_celery_results',
    'accounts',
    'schools',
    'imports',
    'communications',
    'ai_engine',
    'games',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'accounts.context_processors.import_access',
                'ai_engine.context_processors.ai_engine_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_USER_MODEL = 'accounts.User'

AUTHENTICATION_BACKENDS = [
    'accounts.backends.SchoolAiAuthBackend',
    'django.contrib.auth.backends.ModelBackend',
]

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'fa-ir'
TIME_ZONE = 'Asia/Tehran'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'accounts:login'

if USE_REDIS:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {
                'hosts': _redis_channel_hosts(REDIS_URL),
            },
        },
    }
    CACHES = {
        'default': {
            'BACKEND': 'django_redis.cache.RedisCache',
            'LOCATION': REDIS_URL,
            'OPTIONS': {
                'CLIENT_CLASS': 'django_redis.client.DefaultClient',
                'CONNECTION_POOL_KWARGS': {'protocol': REDIS_PROTOCOL},
            },
            'KEY_PREFIX': 'schoolai',
        },
    }
else:
    CHANNEL_LAYERS = {
        'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'},
    }
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'schoolai',
        },
    }

# Session در DB — پایدار؛ Redis برای cache و WebSocket
SESSION_ENGINE = 'django.contrib.sessions.backends.db'

CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://127.0.0.1:6379/1')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'django-db')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_BROKER_TRANSPORT_OPTIONS = {
    'global_keyprefix': 'schoolai',
    'connection_pool_kwargs': {'protocol': REDIS_PROTOCOL},
}
CELERY_RESULT_BACKEND_TRANSPORT_OPTIONS = {
    'connection_pool_kwargs': {'protocol': REDIS_PROTOCOL},
}
# Windows: prefork/spawn → WinError 6؛ solo یا threads
CELERY_WORKER_POOL = os.getenv(
    'CELERY_WORKER_POOL',
    'solo' if sys.platform == 'win32' else 'prefork',
)
CELERY_WORKER_CONCURRENCY = int(os.getenv(
    'CELERY_WORKER_CONCURRENCY',
    '1' if sys.platform == 'win32' else '4',
))

# --- AI ---
# apifreellm | openrouter | openai | puter
AI_PROVIDER = os.getenv('AI_PROVIDER', 'apifreellm')
AI_API_KEY = os.getenv('AI_API_KEY', '')
_default_base = {
    'apifreellm': 'https://apifreellm.com/api/v1',
    'openrouter': 'https://openrouter.ai/api/v1',
    'puter': 'https://api.puter.com/puterai/openai/v1',
    'openai': 'https://api.openai.com/v1',
}.get(AI_PROVIDER, 'https://api.openai.com/v1')
_default_model = {
    'apifreellm': 'apifreellm',
    'openrouter': 'cognitivecomputations/dolphin-mistral-24b-venice-edition:free',
    'puter': 'claude-sonnet-4-6',
    'openai': 'gpt-4o-mini',
}.get(AI_PROVIDER, 'gpt-4o-mini')
AI_BASE_URL = os.getenv('AI_BASE_URL', _default_base)
AI_MODEL = os.getenv('AI_MODEL', _default_model)
AI_TIMEOUT = int(os.getenv('AI_TIMEOUT', '120'))
AI_OPENROUTER_REFERER = os.getenv('AI_OPENROUTER_REFERER', 'http://localhost:8000')
AI_OPENROUTER_TITLE = os.getenv('AI_OPENROUTER_TITLE', 'School-Ai')

# بکاپ AI — primary خطا (429 و …) → AI_BACKUP_* یا AI_BACKUP_CHAIN
# AI_BACKUP_1_PROVIDER=apifreellm
# AI_BACKUP_CHAIN=apifreellm|||;openrouter|key||model

# AI دوم — اعتبارسنجی سوالات (اختیاری API جدا)
AI_VALIDATION_ENABLED = os.getenv('AI_VALIDATION_ENABLED', 'true').lower() == 'true'
AI_VALIDATION_FALLBACK = os.getenv('AI_VALIDATION_FALLBACK', 'true').lower() == 'true'
AI_VALIDATOR_API_KEY = os.getenv('AI_VALIDATOR_API_KEY', '')
AI_VALIDATOR_PROVIDER = os.getenv('AI_VALIDATOR_PROVIDER', '')
AI_VALIDATOR_BASE_URL = os.getenv('AI_VALIDATOR_BASE_URL', '')
AI_VALIDATOR_MODEL = os.getenv('AI_VALIDATOR_MODEL', '')
AI_VALIDATOR_TIMEOUT = os.getenv('AI_VALIDATOR_TIMEOUT', '')

# حداکثر حجم PDF کتاب درسی (مگابایت)
TEXTBOOK_PDF_MAX_MB = int(os.getenv('TEXTBOOK_PDF_MAX_MB', '100'))
# True = همیشه sync (بدون Celery worker)
TEXTBOOK_EXTRACT_SYNC = os.getenv('TEXTBOOK_EXTRACT_SYNC', 'False').lower() == 'true'
DATA_UPLOAD_MAX_MEMORY_SIZE = TEXTBOOK_PDF_MAX_MB * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = TEXTBOOK_PDF_MAX_MB * 1024 * 1024

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
}

UNFOLD = {
    'SITE_TITLE': 'School-Ai',
    'SITE_HEADER': 'School-Ai Admin',
    'SITE_SYMBOL': 'school',
}
