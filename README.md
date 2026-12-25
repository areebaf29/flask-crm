# Flask CRM

![tests](https://github.com/areebaf29/flask-crm/actions/workflows/tests.yml/badge.svg)

A small CRM you run on your own machine. It keeps contacts, companies and deals in one SQLite file and shows where a sales pipeline actually stands. No accounts, no API keys, no services to sign up for.

![Dashboard](docs/screenshots/dashboard-overview.png)

## What it does

- **Contacts.** Add, edit and search people. Each contact can hold a company, email, phone and notes. Search looks at name, email, phone, company and notes.
- **Companies.** Add companies and see how many contacts and deals each one has.
- **Deals.** Every deal belongs to one company and sits in one of five stages: lead, qualified, proposal, won, lost. Each deal has a value and a close date.
- **Pipeline.** All deals laid out in stage columns, with a deal count and a money total per stage.
- **Activity log.** Every create and edit is written down with a timestamp, so you can see what changed and when.
- **Dashboard.** Open deals, value by stage, deals won this month, plus the latest activity.

![Pipeline](docs/screenshots/pipeline-board.png)

## Who it is for

One person or a small team tracking a handful of deals. It is the kind of thing a freelance developer, a student running placement outreach, or a tiny sales team would use instead of a spreadsheet. It is not built for a company with hundreds of users, and the limitations below say why.

## How it works

The app is a Flask application factory (`crm/__init__.py`) with one blueprint of routes (`crm/routes.py`), Jinja templates for every page, and plain CSS. There is no JavaScript framework and no build step.

Every form goes through `crm/validators.py` before it touches the database. The validator returns cleaned data plus a dict of field errors, the route re-renders the form with those errors if there are any, and only writes when the dict is empty. Each write also adds a row to `activities` in the same transaction, which is what makes the log trustworthy.

```
browser form ──▶ route ──▶ validators ──▶ SQLite (contacts, companies, deals, activities)
                    │                            │
                    └──── field errors ───┐      ▼
                                          └─ Jinja template ──▶ browser
```

The data model:

```mermaid
erDiagram
    COMPANIES ||--o{ CONTACTS : employs
    COMPANIES ||--o{ DEALS : owns
    COMPANIES {
        int id PK
        text name
        text industry
        text website
    }
    CONTACTS {
        int id PK
        text first_name
        text last_name
        text email
        text phone
        int company_id FK
        text notes
    }
    DEALS {
        int id PK
        text title
        int company_id FK
        text stage
        real value
        text close_date
        text won_at
    }
    ACTIVITIES {
        int id PK
        text ts
        text entity_type
        int entity_id
        text action
        text summary
    }
```

A deal gets a `won_at` timestamp when its stage becomes won, and loses it if the deal moves back out of won. "Won this month" counts deals whose `won_at` falls in the current month, so the number means something you can check rather than a guess.

## Run it

```bash
git clone https://github.com/areebaf29/flask-crm.git
cd flask-crm
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python seed.py                   # optional: a few demo rows so the pages are not empty
python app.py                    # http://127.0.0.1:5000
```

Debug mode is off by default. To turn it on while developing, set `CRM_DEBUG=1`
before running `app.py`; the Werkzeug debugger it enables can run code, so leave
it off when the port is reachable from another machine.

To start with an empty database instead, skip `seed.py` and run:

```bash
flask --app app init-db
```

The database lives at `instance/crm.sqlite3`. Delete that file to start over. `python seed.py --reset` wipes the tables and reloads the demo rows.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

53 tests run against a throwaway SQLite file created per test. They cover each route, the validation rules (required fields, email format, duplicate emails, phone format, unknown companies, stage names, deal values, close dates), the pipeline totals, the activity log, the 404 page, the literal handling of
LIKE wildcards in the contact search, and non-finite deal values being refused. GitHub Actions runs the same suite on every push.

## Limitations

- **No login.** Anyone who can open the app can edit everything. It is meant for local use or a trusted network.
- **One currency.** Amounts are plain numbers, formatted with one symbol set in `crm/__init__.py` (`CURRENCY`). There is no conversion.
- **SQLite.** Fine for one user at a time. Concurrent writers will lock the file.
- **No pagination.** Lists render everything. Fine for hundreds of rows, not for tens of thousands.
- **Search is a `LIKE` query.** It matches text, not meaning, and it is not ranked.
- **The activity log only sees changes made through the app.** Editing the database by hand leaves no trace.
- **The tests cover routes and validation, not layout.** Nothing checks that the pages look right in a real browser.
- **No import or export.** There is no CSV upload, and nothing sends email.

## Project layout

```
app.py                  entry point, `python app.py`
seed.py                 demo data
crm/__init__.py         app factory, 404 handler
crm/db.py               SQLite connection, schema loader
crm/schema.sql          tables
crm/validators.py       form checks
crm/routes.py           every route
templates/              Jinja templates, one folder per section
static/style.css        all the styling
tests/                  pytest suite
docs/screenshots/       the images in this README
```
