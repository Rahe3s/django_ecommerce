"""
Settings for running the test suite:

    python manage.py test --settings=ecom_proj1.settings_test

Uses a throwaway SQLite database and dummy third-party keys, so tests need
no PostgreSQL server, no .env file and never call Twilio or Stripe.
"""
import os

for _key, _value in {
    'SECRET_KEY': 'test-only-secret-key-not-for-production',
    'DB_PASSWORD': 'unused-in-tests',
    'TWILIO_ACCOUNT_SID': 'test',
    'TWILIO_AUTH_TOKEN': 'test',
    'TWILIO_PHONE_NUMBER': '+10000000000',
    'STRIPE_SECRET_KEY': 'sk_test_dummy',
    'STRIPE_PUBLISHABLE_KEY': 'pk_test_dummy',
}.items():
    os.environ.setdefault(_key, _value)

from .settings import *  # noqa: E402,F401,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

# Fast password hashing keeps the tests quick.
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

# Uploaded files from tests go to a temp folder, never to the real media/.
import tempfile  # noqa: E402
MEDIA_ROOT = tempfile.mkdtemp(prefix='ecom_test_media_')

# Build test tables directly from the current models instead of replaying
# every historical migration (some early migrations are PostgreSQL-only).
DATABASES['default']['TEST'] = {'MIGRATE': False}

# The test client talks plain HTTP.
SECURE_SSL_REDIRECT = False
