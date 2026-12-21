from datetime import timedelta
from pathlib import Path

from decouple import Csv, config

# -------------------------
# Paths
# -------------------------
BASE_DIR = Path(__file__).resolve().parent.parent


# -------------------------
# Security / Core
# -------------------------
SECRET_KEY = config("SECRET_KEY")
DEBUG = config("DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="127.0.0.1,localhost", cast=Csv())


# -------------------------
# Installed Apps
# -------------------------
INSTALLED_APPS = [
    "daphne",
    "django_eventstream",
    # Admin templates and widget styles resolve in app order.
    "super_admin.apps.SuperAdminConfig",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "axes",
    "health_check",
    "simple_history",
    "accounts",
    "orders",
    "support",
]


# -------------------------
# Middleware
# -------------------------
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "accounts.backends.BrightcartBackend",
]
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=15)
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_LOCKOUT_CALLABLE = "accounts.backends.lockout_response"
AXES_HTTP_RESPONSE_CODE = 429

HEALTH_CHECK_AUTH_TOKEN = config("HEALTH_CHECK_AUTH_TOKEN", default="")
SIMPLE_HISTORY_REVERT_DISABLED = True

# Restrict SQL capture to the local order list. Keep credentials and chats out.
ENABLE_SILK = DEBUG and config("ENABLE_SILK", default=False, cast=bool)
if ENABLE_SILK:
    INSTALLED_APPS.append("silk")
    MIDDLEWARE.insert(1, "silk.middleware.SilkyMiddleware")
    LOGIN_URL = "admin:login"
    SILKY_AUTHENTICATION = True
    SILKY_AUTHORISATION = True
    SILKY_MAX_RECORDED_REQUESTS = 100
    SILKY_MAX_REQUEST_BODY_SIZE = 0
    SILKY_MAX_RESPONSE_BODY_SIZE = 0

    def SILKY_PERMISSIONS(user):
        return user.is_superuser

    def SILKY_INTERCEPT_FUNC(request):
        return request.method == "GET" and request.path_info == "/admin/orders/order/"


# -------------------------
# Django REST Framework
# -------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PAGINATION_CLASS": "ai_employee.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": config("PAGE_SIZE", default=5, cast=int),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Brightcart API",
    "DESCRIPTION": (
        "Manage orders, review dashboard data, and chat with support about an order. "
        "To try an authenticated endpoint, run **Sign in and get JWTs**, then open "
        "**Authorize** and paste the `access` token. Choose **Try it out** on an endpoint "
        "to send a real request. Use a test account for requests that change data."
    ),
    "COMPONENT_SPLIT_REQUEST": True,
}

# -------------------------
# JWT Auth
# -------------------------
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        days=config("JWT_ACCESS_DAYS", default=1, cast=int)
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=config("JWT_REFRESH_DAYS", default=7, cast=int)
    ),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}


# -------------------------
# Logging
# -------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {
            "format": "[{levelname}] {asctime} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
    },
    "loggers": {
        "orders": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "support": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}


# -------------------------
# CORS
# -------------------------
CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS",
    default="http://127.0.0.1:3000,http://localhost:3000",
    cast=Csv(),
)
# Frontend is often opened via a Docker/LAN address (for example 172.19.0.4:3000).
CORS_ALLOWED_ORIGIN_REGEXES = [
    r"^http://("
    r"localhost|127\.0\.0\.1|"
    r"192\.168\.\d{1,3}\.\d{1,3}|"
    r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
    r"):3000$",
]


# -------------------------
# URLs / Templates / WSGI
# -------------------------
ROOT_URLCONF = "ai_employee.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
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

# WSGI_APPLICATION = "ai_employee.wsgi.application"
ASGI_APPLICATION = "ai_employee.asgi.application"

# Docker sets REDIS_HOST. Without it, EventStream uses in-process delivery.
REDIS_HOST = config("REDIS_HOST", default="")
if REDIS_HOST:
    EVENTSTREAM_REDIS = {"host": REDIS_HOST, "port": 6379, "db": 0}

# -------------------------
# Database
# -------------------------
DATABASES = {
    "default": {
        "ENGINE": config("DB_ENGINE", default="django.db.backends.mysql"),
        "NAME": config("DB_NAME"),
        "USER": config("DB_USER"),
        "PASSWORD": config("DB_PASSWORD"),
        "HOST": config("DB_HOST", default="127.0.0.1"),
        "PORT": config("DB_PORT", default="3306"),
    }
}


# -------------------------
# Password Validation
# -------------------------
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


# -------------------------
# Internationalization
# -------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = config("TIME_ZONE", default="Asia/Karachi")
USE_I18N = True
USE_TZ = True


# -------------------------
# Static Files
# -------------------------
STATIC_URL = "static/"


# -------------------------
# Email
# -------------------------
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.console.EmailBackend",
    },
}

# -------------------------
# Gemini / AI (optional / tests)
# -------------------------
GEMINI_API_KEY = config("GEMINI_API_KEY", default="")
GEMINI_MODEL = config("GEMINI_MODEL", default="gemini-3.1-flash-lite")

# -------------------------
# Legacy chat uses OpenRouter unless an OpenAI model is selected.
# -------------------------
OPENAI_MODEL = config("OPENAI_MODEL", default="")
OPENAI_API_KEY = config("OPENAI_API_KEY", default="")
LANDING_CHAT_SUPPORT_API_KEY = config("LANDING_CHAT_SUPPORT_API_KEY", default="")
LANDING_CHAT_MODELS = config(
    "LANDING_CHAT_MODELS",
    default=(
        "nvidia/nemotron-3.5-super-vl:free,"
        "nvidia/nemotron-3-ultra-550b-a55b:free"
    ),
)
OPENROUTER_BASE_URL = config(
    "OPENROUTER_BASE_URL",
    default="https://openrouter.ai/api/v1",
)

# -------------------------
# Anthropic API key
# -------------------------
ANTHROPIC_API_KEY = config("ANTHROPIC_API_KEY", default="")
CLAUDE_MODEL_HAIKU = config("CLAUDE_MODEL_HAIKU", default="claude-haiku-5-5")
CLAUDE_MODEL_SONNET = config("CLAUDE_MODEL_SONNET", default="claude-sonnet-5-5")
