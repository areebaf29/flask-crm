"""Fill the database with a few demo rows so the app does not open empty.

    python seed.py            add demo data if the database is empty
    python seed.py --reset    wipe the tables first
"""
import argparse
from datetime import datetime, timedelta

from crm import create_app
from crm.db import get_db, init_db

COMPANIES = [
    ("Brightline Analytics", "Analytics", "brightline.example"),
    ("Northwind Logistics", "Logistics", "northwind.example"),
    ("Copperleaf Studio", "Design", "copperleaf.example"),
    ("Harborline Foods", "Packaged food", "harborline.example"),
]

CONTACTS = [
    ("Priya", "Raman", "priya.raman@brightline.example", "+91 98200 41122", 1,
     "Heads analytics. Wants the dashboard before their board review."),
    ("Meera", "Iyer", "meera.iyer@brightline.example", "+91 98670 22190", 1,
     "Data engineer, will own the handover."),
    ("Arjun", "Mehta", "arjun.mehta@northwind.example", "+91 99300 55871", 2,
     "Ops manager. Cares about route cost per delivery."),
    ("Sofia", "D'Souza", "sofia@copperleaf.example", "+91 90040 77315", 3,
     "Founder. Prefers a short call over email."),
    ("Daniel", "Okafor", "daniel.okafor@harborline.example", "+91 98111 63420", 4,
     "Category lead for retail."),
    ("Rohan", "Kapoor", "rohan.kapoor@example.com", "+91 97020 31245", None,
     "Freelance designer, referred by Sofia."),
]

# (title, company, stage, value, close date offset in days, won days ago or None)
DEALS = [
    ("Analytics dashboard rollout", 1, "proposal", 480000, 18, None),
    ("Data warehouse audit", 1, "qualified", 220000, 32, None),
    ("Quarterly BI training", 1, "won", 60000, -35, 35),
    ("Route optimisation pilot", 2, "lead", 150000, 45, None),
    ("Fleet reporting retainer", 2, "won", 360000, -6, 6),
    ("Brand site rebuild", 3, "proposal", 275000, 25, None),
    ("Packaging artwork system", 3, "lost", 90000, -12, None),
    ("Retail sales dashboard", 4, "won", 520000, -3, 3),
    ("Distributor scorecards", 4, "qualified", 180000, 40, None),
]


def stamp(days_ago=0):
    moment = datetime.now() - timedelta(days=days_ago)
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def main():
    parser = argparse.ArgumentParser(description="Add demo rows to the CRM database.")
    parser.add_argument("--reset", action="store_true", help="delete existing rows first")
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        db = get_db()
        init_db()

        if args.reset:
            db.executescript(
                "DELETE FROM activities; DELETE FROM deals;"
                " DELETE FROM contacts; DELETE FROM companies;"
            )

        existing = db.execute("SELECT COUNT(*) AS n FROM companies").fetchone()["n"]
        if existing:
            print("The database already has {} companies. Use --reset to start clean.".format(existing))
            return

        for index, (name, industry, website) in enumerate(COMPANIES):
            db.execute(
                "INSERT INTO companies (name, industry, website, created_at) VALUES (?, ?, ?, ?)",
                (name, industry, website, stamp(30 - index)),
            )

        for index, (first, last, email, phone, company_id, notes) in enumerate(CONTACTS):
            cursor = db.execute(
                "INSERT INTO contacts (first_name, last_name, email, phone, company_id, notes,"
                " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (first, last, email, phone, company_id, notes, stamp(24 - index), stamp(24 - index)),
            )
            db.execute(
                "INSERT INTO activities (ts, entity_type, entity_id, action, summary)"
                " VALUES (?, 'contact', ?, 'created', ?)",
                (stamp(24 - index), cursor.lastrowid, "Added contact {} {}".format(first, last)),
            )

        for index, (title, company_id, stage, value, close_offset, won_days) in enumerate(DEALS):
            close_date = (datetime.now() + timedelta(days=close_offset)).strftime("%Y-%m-%d")
            won_at = stamp(won_days) if won_days is not None else None
            cursor = db.execute(
                "INSERT INTO deals (title, company_id, stage, value, close_date, won_at,"
                " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (title, company_id, stage, value, close_date, won_at, stamp(20 - index), stamp(20 - index)),
            )
            db.execute(
                "INSERT INTO activities (ts, entity_type, entity_id, action, summary)"
                " VALUES (?, 'deal', ?, 'created', ?)",
                (stamp(20 - index), cursor.lastrowid, "Added deal {} at {} stage".format(title, stage)),
            )

        db.execute(
            "INSERT INTO activities (ts, entity_type, entity_id, action, summary)"
            " VALUES (?, 'deal', 1, 'updated', 'Moved deal Analytics dashboard rollout from qualified to proposal')",
            (stamp(2),),
        )
        db.execute(
            "INSERT INTO activities (ts, entity_type, entity_id, action, summary)"
            " VALUES (?, 'contact', 3, 'updated', 'Updated contact Arjun Mehta')",
            (stamp(1),),
        )
        db.commit()

        counts = db.execute(
            "SELECT (SELECT COUNT(*) FROM companies) AS companies,"
            "       (SELECT COUNT(*) FROM contacts) AS contacts,"
            "       (SELECT COUNT(*) FROM deals) AS deals"
        ).fetchone()
        print(
            "Seeded {} companies, {} contacts and {} deals.".format(
                counts["companies"], counts["contacts"], counts["deals"]
            )
        )


if __name__ == "__main__":
    main()
