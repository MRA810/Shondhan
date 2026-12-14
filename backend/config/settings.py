from datetime import timedelta
from pathlib import Path
from urllib.parse import unquote, urlparse
import os

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_list(name, default=""):
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]


SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-insecure-key")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
if not DEBUG and SECRET_KEY == "dev-only-insecure-key":
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY (a long random string) when DJANGO_DEBUG=0.")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "")

# Railway (and similar hosts) tell the app its public address; trust it without extra setup.
# healthcheck.railway.app is the host Railway's health check uses.
RAILWAY_DOMAIN = os.getenv("RAILWAY_PUBLIC_DOMAIN", "")
if RAILWAY_DOMAIN:
    ALLOWED_HOSTS += [RAILWAY_DOMAIN]
    CSRF_TRUSTED_ORIGINS += [f"https://{RAILWAY_DOMAIN}"]
if os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_ENVIRONMENT_NAME"):
    ALLOWED_HOSTS += ["healthcheck.railway.app"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "accounts",
    "cases",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # serves the built website (frontend/dist) and /static/
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"

# PostgreSQL is the real database. DATABASE_URL (set by Railway, Docker Compose, Heroku-style hosts) wins over
# the DB_* values. DB_ENGINE=sqlite is only for quick tests without PostgreSQL.
DATABASE_URL = os.getenv("DATABASE_URL", "")
if DATABASE_URL:
    _u = urlparse(DATABASE_URL)
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(_u.path.lstrip("/")),
        "USER": unquote(_u.username or ""),
        "PASSWORD": unquote(_u.password or ""),
        "HOST": _u.hostname or "",
        "PORT": str(_u.port or 5432),
        "CONN_MAX_AGE": 60,              # reuse connections between requests
        "CONN_HEALTH_CHECKS": True,
    }}
elif os.getenv("DB_ENGINE", "postgres") == "sqlite":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "dev.sqlite3"}}
else:
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME", "shondhan"),
        "USER": os.getenv("DB_USER", "shondhan"),
        "PASSWORD": os.getenv("DB_PASSWORD", ""),
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": os.getenv("DB_PORT", "5432"),
    }}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Production: the built React site (npm run build) is served by Django itself, so one address serves
# both the website and /api/. In development Vite serves it instead.
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
WHITENOISE_ROOT = FRONTEND_DIST if FRONTEND_DIST.exists() else None
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Private photos: never served from a public URL, only through permission-checked API views.
PRIVATE_MEDIA_ROOT = BASE_DIR / os.getenv("PRIVATE_MEDIA_ROOT", "private_media")
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_THROTTLE_RATES": {"login": "20/min", "register": "10/min", "otp": "10/min"},
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# Face matching (cases/faces.py). FACE_MATCHING=off turns it off. Models live in backend/face_models/.
FACE_MATCHING = os.getenv("FACE_MATCHING", "on")
# buffalo_l = InsightFace (stronger; model files are NON-COMMERCIAL research only, see README) | sface = OpenCV (Apache-2.0)
FACE_MODEL = os.getenv("FACE_MODEL", "buffalo_l")
FACE_MODEL_DIR = Path(os.getenv("FACE_MODEL_DIR", BASE_DIR / "face_models"))
FACE_THREADS = int(os.getenv("FACE_THREADS", "0"))  # CPU threads for the face AI; 0 = all cores
FACE_PRELOAD = os.getenv("FACE_PRELOAD", "0") == "1"  # load the face models when the server starts, not on the first photo
FACE_ASYNC = os.getenv("FACE_ASYNC", "1") == "1"  # find faces in a background thread after upload

# SMS for phone-number codes (signup, forgot password). See accounts/sms.py.
SMS_BACKEND = os.getenv("SMS_BACKEND", "console")
SMS_API_KEY = os.getenv("SMS_API_KEY", "")
SMS_SENDER_ID = os.getenv("SMS_SENDER_ID", "")

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")

# Demo only: show the SMS code on screen even in production (no SMS provider yet). Never for real users.
OTP_DEMO_MODE = os.getenv("OTP_DEMO_MODE", "0") == "1"

if not DEBUG:
    SECURE_CONTENT_TYPE_NOSNIFF = True
    # behind Cloudflare Tunnel / a proxy the site is HTTPS even though Django sees plain HTTP
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    HTTPS_ONLY = os.getenv("DJANGO_HTTPS", "1") == "1"  # set 0 to test the production build on http://localhost
    SESSION_COOKIE_SECURE = HTTPS_ONLY
    CSRF_COOKIE_SECURE = HTTPS_ONLY

# Logs go to the console, so `docker logs` / the Railway log viewer show errors even with DEBUG off.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "django": {"handlers": ["console"], "level": os.getenv("DJANGO_LOG_LEVEL", "INFO"), "propagate": False},
        "shondhan": {"handlers": ["console"], "level": "INFO", "propagate": False},
        # bots probing the public address with other host names: rejected with 400, not worth a traceback each
        "django.security.DisallowedHost": {"handlers": [], "level": "CRITICAL", "propagate": False},
    },
}
