"""
WSGI config for eNIT project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.1/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'eNIT.settings')

application = get_wsgi_application()

app = application  # For compatibility with some WSGI servers that expect 'app' instead of 'application'