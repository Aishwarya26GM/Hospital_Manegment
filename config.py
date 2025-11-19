import os




SECRET_KEY = 'a_very_secure_and_unique_secret_key_for_hms'


SQLALCHEMY_DATABASE_URI = 'sqlite:///site.db'

SQLALCHEMY_TRACK_MODIFICATIONS = False

# Flask-Login Configuration
LOGIN_DISABLED = False