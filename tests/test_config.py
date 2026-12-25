"""App configuration: the secret key and the database path."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from crm import create_app


def test_each_app_gets_its_own_random_secret_key(monkeypatch):
    # A fixed key would let anyone forge a session cookie, and the flash messages
    # travel in it.
    monkeypatch.delenv("CRM_SECRET_KEY", raising=False)
    first = create_app({"TESTING": True})
    second = create_app({"TESTING": True})
    assert first.config["SECRET_KEY"] != second.config["SECRET_KEY"]
    assert len(first.config["SECRET_KEY"]) == 64


def test_the_environment_can_supply_the_key(monkeypatch):
    monkeypatch.setenv("CRM_SECRET_KEY", "from-the-environment")
    assert create_app({"TESTING": True}).config["SECRET_KEY"] == "from-the-environment"


def test_an_explicit_test_config_wins(monkeypatch):
    monkeypatch.setenv("CRM_SECRET_KEY", "from-the-environment")
    app = create_app({"TESTING": True, "SECRET_KEY": "explicit"})
    assert app.config["SECRET_KEY"] == "explicit"


def test_the_database_defaults_to_the_instance_folder(monkeypatch, tmp_path):
    monkeypatch.delenv("CRM_SECRET_KEY", raising=False)
    app = create_app({"TESTING": True})
    assert app.config["DATABASE"].endswith("crm.sqlite3")
    assert app.instance_path in app.config["DATABASE"]
