"""Application configuration for the Tabulatuurit Flask app."""

import os

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-change-this-key")
