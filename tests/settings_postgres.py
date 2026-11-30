import os

from .settings import *

INSTALLED_APPS = [
    *INSTALLED_APPS,  # noqa: F405
    "django.contrib.postgres",
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get(
            "POSTGRES_DB",
            "wagtail_jira_support",
        ),
        "USER": os.environ.get(
            "POSTGRES_USER",
            "postgres",
        ),
        "PASSWORD": os.environ.get(
            "POSTGRES_PASSWORD",
            "",
        ),
        "HOST": os.environ.get(
            "POSTGRES_HOST",
            "127.0.0.1",
        ),
        "PORT": os.environ.get(
            "POSTGRES_PORT",
            "5432",
        ),
        "ATOMIC_REQUESTS": True,
        "TEST": {
            "NAME": "test_wagtail_jira_support",
        },
    },
}
