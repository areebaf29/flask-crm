"""Application factory for the CRM."""
import os
import secrets

from flask import Flask, render_template

from . import db


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))


def create_app(test_config=None):
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder=os.path.join(PROJECT_ROOT, "templates"),
        static_folder=os.path.join(PROJECT_ROOT, "static"),
    )
    app.config.from_mapping(
        DATABASE=os.path.join(app.instance_path, "crm.sqlite3"),
        CURRENCY="\u20b9",
    )

    if test_config is None:
        app.config.from_pyfile("config.py", silent=True)
    else:
        app.config.update(test_config)

    # A fixed secret key would let anyone forge a session cookie and the flash
    # messages in it. Use one from config.py or CRM_SECRET_KEY when given,
    # otherwise a fresh random key for this process.
    app.config["SECRET_KEY"] = (
        app.config.get("SECRET_KEY")
        or os.environ.get("CRM_SECRET_KEY")
        or secrets.token_hex(32)
    )

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)

    from .routes import bp

    app.register_blueprint(bp)

    @app.errorhandler(404)
    def not_found(error):
        return render_template("404.html"), 404

    return app
