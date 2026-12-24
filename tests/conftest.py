import os
import tempfile

import pytest

from crm import create_app
from crm.db import get_db, init_db


@pytest.fixture
def app():
    handle, path = tempfile.mkstemp(suffix=".sqlite3")
    os.close(handle)
    application = create_app(
        {
            "TESTING": True,
            "DATABASE": path,
            "SECRET_KEY": "test-secret",
            "CURRENCY": "$",
        }
    )
    with application.app_context():
        init_db()
    yield application
    os.unlink(path)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    with app.app_context():
        yield get_db()


@pytest.fixture
def add_company(db):
    def _add(name="Brightline Analytics", industry="Analytics", website="brightline.example"):
        cursor = db.execute(
            "INSERT INTO companies (name, industry, website, created_at)"
            " VALUES (?, ?, ?, ?)",
            (name, industry, website, "2026-12-01 09:00:00"),
        )
        db.commit()
        return cursor.lastrowid

    return _add


@pytest.fixture
def add_deal(db):
    def _add(
        company_id,
        title="Analytics dashboard rollout",
        stage="lead",
        value=1000,
        close_date="2026-12-30",
        won_at=None,
    ):
        cursor = db.execute(
            "INSERT INTO deals (title, company_id, stage, value, close_date, won_at,"
            " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (title, company_id, stage, value, close_date, won_at, "2026-12-01 09:00:00", "2026-12-01 09:00:00"),
        )
        db.commit()
        return cursor.lastrowid

    return _add
