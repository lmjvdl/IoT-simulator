"""
Django settings for the IoT Simulator.

Supports two runtime modes (auto-detected, overridable via env):

- development — normal ``manage.py runserver`` workflow
- desktop     — packaged / Tauri-wrapped local server

Django does not know about Tauri. Desktop mode is activated only via
environment variables or a frozen (PyInstaller) binary.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from django.contrib.messages import constants as message_constants


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False)) and hasattr(sys, "_MEIPASS")


if _is_frozen():
    # PyInstaller extracts the bundle here (templates, static, config, …).
    BASE_DIR = Path(sys._MEIPASS)
else:
    BASE_DIR = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Runtime mode
# ---------------------------------------------------------------------------

def _detect_mode() -> str:
    explicit = os.environ.get("IOT_SIMULATOR_MODE", "").strip().lower()
    if explicit in ("desktop", "development"):
        return explicit
    if os.environ.get("IOT_SIMULATOR_DESKTOP", "").strip() in ("1", "true", "yes"):
        return "desktop"
    if _is_frozen():
        return "desktop"
    return "development"


MODE = _detect_mode()
DESKTOP_MODE = MODE == "desktop"


def _default_data_dir() -> Path:
    """User-writable data directory (DB, logs, secret key)."""
    if not DESKTOP_MODE:
        return BASE_DIR

    override = os.environ.get("IOT_SIMULATOR_DATA_DIR", "").strip()
    if override:
        return Path(override)

    app_name = "IoT Simulator"
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return root / app_name
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / app_name
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    root = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return root / "iot-simulator"


DATA_DIR = Path(
    os.environ.get("IOT_SIMULATOR_DATA_DIR", "").strip() or _default_data_dir()
)
DATA_DIR.mkdir(parents=True, exist_ok=True)

LOG_DIR = DATA_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Security / hosts
# ---------------------------------------------------------------------------

def _load_or_create_secret_key() -> str:
    env_key = os.environ.get("DJANGO_SECRET_KEY", "").strip()
    if env_key:
        return env_key

    if DESKTOP_MODE:
        key_file = DATA_DIR / "secret_key.txt"
        if key_file.exists():
            return key_file.read_text(encoding="utf-8").strip()
        import secrets

        key = secrets.token_urlsafe(50)
        key_file.write_text(key, encoding="utf-8")
        return key

    # Development default (matches prior project key for continuity).
    return "django-insecure-_r%xa)@^hqmsutv_i-ji8%au1@j5$^-x5&g)9i77-r06o7#&l#"


SECRET_KEY = _load_or_create_secret_key()

# Desktop binds to loopback only; DEBUG keeps runserver static serving simple.
DEBUG = os.environ.get("DJANGO_DEBUG", "1" if not DESKTOP_MODE else "1").strip() not in (
    "0",
    "false",
    "False",
    "no",
)

_allowed = os.environ.get("DJANGO_ALLOWED_HOSTS", "").strip()
if _allowed:
    ALLOWED_HOSTS = [h.strip() for h in _allowed.split(",") if h.strip()]
elif DESKTOP_MODE:
    ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
else:
    ALLOWED_HOSTS = []


# ---------------------------------------------------------------------------
# Application definition
# ---------------------------------------------------------------------------

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "sender.apps.SenderConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# WhiteNoise serves collected static files in desktop / packaged mode.
if DESKTOP_MODE:
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# ---------------------------------------------------------------------------
# Database — SQLite in DATA_DIR so desktop updates keep user data
# ---------------------------------------------------------------------------

# Prefer WAL so background simulation threads and request threads coexist on SQLite.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "db.sqlite3",
        "OPTIONS": {
            "timeout": 20,
        },
    }
}


# ---------------------------------------------------------------------------
# Password validation
# ---------------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# ---------------------------------------------------------------------------
# Internationalization
# ---------------------------------------------------------------------------

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True


# ---------------------------------------------------------------------------
# Static files
# ---------------------------------------------------------------------------

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = DATA_DIR / "staticfiles"

# Let WhiteNoise use Django finders as a fallback when collectstatic is incomplete.
WHITENOISE_USE_FINDERS = DESKTOP_MODE
WHITENOISE_AUTOREFRESH = DESKTOP_MODE

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage.CompressedStaticFilesStorage"
            if DESKTOP_MODE
            else "django.contrib.staticfiles.storage.StaticFilesStorage"
        ),
    },
}


# ---------------------------------------------------------------------------
# Logging — app / Django / desktop-oriented handlers under LOG_DIR
# ---------------------------------------------------------------------------

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
        "app_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "application.log"),
            "maxBytes": 2_000_000,
            "backupCount": 5,
            "formatter": "standard",
        },
        "django_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "django.log"),
            "maxBytes": 2_000_000,
            "backupCount": 5,
            "formatter": "standard",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console", "django_file"],
            "level": "INFO",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console", "django_file"],
            "level": "WARNING",
            "propagate": False,
        },
        "iot_simulator": {
            "handlers": ["console", "app_file"],
            "level": "INFO",
            "propagate": False,
        },
        "iot_simulator.desktop": {
            "handlers": ["console", "app_file"],
            "level": "INFO",
            "propagate": False,
        },
    },
    "root": {
        "handlers": ["console", "app_file"],
        "level": "INFO",
    },
}


# ---------------------------------------------------------------------------
# Misc
# ---------------------------------------------------------------------------

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

MESSAGE_TAGS = {
    message_constants.DEBUG: "secondary",
    message_constants.INFO: "info",
    message_constants.SUCCESS: "success",
    message_constants.WARNING: "warning",
    message_constants.ERROR: "danger",
}

# Prefer preferred port from env; desktop launcher may override via argv.
IOT_SIMULATOR_PREFERRED_PORT = int(
    os.environ.get("IOT_SIMULATOR_PREFERRED_PORT", "8765")
)
IOT_SIMULATOR_HOST = os.environ.get("IOT_SIMULATOR_HOST", "127.0.0.1")
