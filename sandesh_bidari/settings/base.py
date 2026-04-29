from pathlib import Path

from core.env import database_config, env, env_bool, env_float, env_int, env_list, load_env


BASE_DIR = Path(__file__).resolve().parents[2]
load_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY", "django-insecure-change-me-before-production")
DEBUG = env_bool("DEBUG", True)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", ["*"] if DEBUG else [])
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", [])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "studio",
    "payments",
    "face_delivery",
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

ROOT_URLCONF = "sandesh_bidari.urls"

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
                "studio.context_processors.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "sandesh_bidari.wsgi.application"
ASGI_APPLICATION = "sandesh_bidari.asgi.application"

DATABASES = {
    "default": database_config(BASE_DIR / "db.sqlite3"),
}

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

LANGUAGE_CODE = env("LANGUAGE_CODE", "en-us")
TIME_ZONE = env("TIME_ZONE", "UTC")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

AUTH_USER_MODEL = "studio.User"

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/dashboard/"
LOGOUT_REDIRECT_URL = "/login/"
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "noreply@sandesh-bidari.local")

FACE_DELIVERY_BACKEND = env("FACE_DELIVERY_BACKEND", "opencv")
FACE_DELIVERY_TASK_MODE = env("FACE_DELIVERY_TASK_MODE", "inline")
FACE_DELIVERY_CELERY_DISPATCHER = env("FACE_DELIVERY_CELERY_DISPATCHER", "")
FACE_DELIVERY_SIMILARITY_THRESHOLD = env_float("FACE_DELIVERY_SIMILARITY_THRESHOLD", 0.42)
FACE_DELIVERY_DETECTION_SCORE = env_float("FACE_DELIVERY_DETECTION_SCORE", 0.85)
FACE_DELIVERY_NMS_THRESHOLD = env_float("FACE_DELIVERY_NMS_THRESHOLD", 0.3)
FACE_DELIVERY_TOP_K = env_int("FACE_DELIVERY_TOP_K", 5000)
FACE_DELIVERY_MAX_UPLOAD_BYTES = env_int("FACE_DELIVERY_MAX_UPLOAD_BYTES", 12 * 1024 * 1024)
FACE_DELIVERY_DETECTION_MODEL = Path(
    env(
        "FACE_DELIVERY_DETECTION_MODEL",
        str(BASE_DIR / "face_delivery" / "assets" / "models" / "face_detection_yunet_2023mar.onnx"),
    )
)
FACE_DELIVERY_RECOGNITION_MODEL = Path(
    env(
        "FACE_DELIVERY_RECOGNITION_MODEL",
        str(BASE_DIR / "face_delivery" / "assets" / "models" / "face_recognition_sface_2021dec.onnx"),
    )
)
