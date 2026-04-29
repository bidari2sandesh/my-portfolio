from pathlib import Path

from core.env import env, load_env


load_env(Path(__file__).resolve().parents[2] / ".env")

DJANGO_ENV = env("DJANGO_ENV", "development").strip().lower()

if DJANGO_ENV == "production":
    from .production import *  # noqa: F401,F403
else:
    from .development import *  # noqa: F401,F403
