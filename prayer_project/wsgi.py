"""WSGI entrypoint for Gunicorn and production web servers."""

import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "prayer_project.settings")
application = get_wsgi_application()
