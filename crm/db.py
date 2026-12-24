"""SQLite connection handling and the schema loader."""
import sqlite3
from datetime import datetime

import click
from flask import current_app, g


def get_db():
    """One connection per request, closed when the request ends."""
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE"],
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf8"))
    db.commit()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def month_start():
    return datetime.now().replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    ).strftime("%Y-%m-%d %H:%M:%S")


@click.command("init-db")
def init_db_command():
    """Create the tables in a fresh database."""
    init_db()
    click.echo("Initialised the database.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
