import os



# Mandatory Configuration for Flask-SQLAlchemy
SECRET_KEY = 'a_very_secure_and_unique_secret_key_for_hms'

# CRITICAL: This is the missing or incorrect variable
SQLALCHEMY_DATABASE_URI = 'sqlite:///site.db'

SQLALCHEMY_TRACK_MODIFICATIONS = False

# Flask-Login Configuration
LOGIN_DISABLED = False