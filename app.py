"""Run the app with `python app.py`."""
import os

from crm import create_app

app = create_app()

if __name__ == "__main__":
    # Debug is opt-in: it turns on the Werkzeug debugger, which is remote code
    # execution if the port is ever reachable from another machine.
    app.run(debug=os.environ.get("CRM_DEBUG") == "1")
