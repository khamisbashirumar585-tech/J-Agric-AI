"""Test setup.

By default the tests run on a throw-away SQLite file. To run them against PostgreSQL
(recommended before a release, because production uses it), point TEST_DATABASE_URL at an
empty database that has had the migrations applied:

    TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/jagric_test pytest
"""
import os
import tempfile
from pathlib import Path

_default_db = Path(tempfile.gettempdir()) / "jagric_pytest.db"
if "TEST_DATABASE_URL" not in os.environ and _default_db.exists():
    _default_db.unlink()

os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_default_db}")
os.environ["APP_ENV"] = "development"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256-signing"
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["AUTH_RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["TRACK_RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["AI_RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["AI_PROVIDER"] = "stub"
os.environ["BOOTSTRAP_ADMIN_PHONE"] = ""
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = ""

from app.core.database import engine  # noqa: E402
from app.models import Base  # noqa: E402

Base.metadata.create_all(bind=engine)
