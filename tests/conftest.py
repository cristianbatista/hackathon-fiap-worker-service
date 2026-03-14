"""Test configuration: set required environment variables before any imports."""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./test.db")
