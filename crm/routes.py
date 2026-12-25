"""All the pages and form handlers."""
from datetime import datetime

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from .db import get_db, month_start, now
from .validators import OPEN_STAGES, STAGES, validate_company, validate_contact, validate_deal

bp = Blueprint("main", __name__)


@bp.app_template_filter("money")
def money(value):
    try:
        amount = float(value or 0)
    except (TypeError, ValueError):
        amount = 0
    return "{}{:,.0f}".format(current_app.config["CURRENCY"], amount)


@bp.app_template_filter("date")
def short_date(value):
    """'2026-12-04' -> '4 Dec 2026'. Anything unparsable is shown as it came in."""
    if not value:
        return ""
    text = str(value)
    try:
        parsed = datetime.strptime(text[:10], "%Y-%m-%d")
    except ValueError:
        return text
    return "{} {}".format(parsed.day, parsed.strftime("%b %Y"))


def log_activity(db, entity_type, entity_id, action, summary):
    db.execute(
        "INSERT INTO activities (ts, entity_type, entity_id, action, summary)"
        " VALUES (?, ?, ?, ?, ?)",
        (now(), entity_type, entity_id, action, summary),
    )


def stage_totals(db):
    rows = db.execute(
        "SELECT stage, COUNT(*) AS deals, COALESCE(SUM(value), 0) AS total"
        " FROM deals GROUP BY stage"
    ).fetchall()
    found = {row["stage"]: row for row in rows}
    out = []
    for stage in STAGES:
        row = found.get(stage)
        out.append(
            {
                "name": stage,
                "deals": row["deals"] if row else 0,
                "total": row["total"] if row else 0,
            }
        )
    return out


@bp.route("/")
def dashboard():
    db = get_db()
    stages = stage_totals(db)

    open_row = db.execute(
        "SELECT COUNT(*) AS deals, COALESCE(SUM(value), 0) AS total FROM deals"
        " WHERE stage IN ('lead', 'qualified', 'proposal')"
    ).fetchone()
    won_row = db.execute(
        "SELECT COUNT(*) AS deals, COALESCE(SUM(value), 0) AS total FROM deals"
        " WHERE stage = 'won' AND won_at >= ?",
        (month_start(),),
    ).fetchone()
    counts = db.execute(
        "SELECT (SELECT COUNT(*) FROM contacts) AS contacts,"
        "       (SELECT COUNT(*) FROM companies) AS companies"
    ).fetchone()
    recent = db.execute(
        "SELECT * FROM activities ORDER BY ts DESC, id DESC LIMIT 8"
    ).fetchall()

    biggest = max([s["total"] for s in stages] + [0]) or 1
    return render_template(
        "dashboard.html",
        stages=stages,
        open_deals=open_row,
        won=won_row,
        counts=counts,
        recent=recent,
        biggest=biggest,
    )


# Contacts -----------------------------------------------------------------


@bp.route("/contacts")
def contacts():
    db = get_db()
    q = request.args.get("q", "").strip()
    sql = (
        "SELECT c.*, co.name AS company_name FROM contacts c"
        " LEFT JOIN companies co ON co.id = c.company_id"
    )
    params = ()
    if q:
        # A search for "50%" or "a_b" is a literal search, so the LIKE wildcards in
        # the typed text are escaped rather than matching everything.
        like = "%{}%".format(q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_"))
        sql += (
            " WHERE c.first_name LIKE ? ESCAPE '\\' OR c.last_name LIKE ? ESCAPE '\\'"
            " OR c.email LIKE ? ESCAPE '\\' OR c.phone LIKE ? ESCAPE '\\'"
            " OR co.name LIKE ? ESCAPE '\\' OR c.notes LIKE ? ESCAPE '\\'"
        )
        params = (like, like, like, like, like, like)
    sql += " ORDER BY c.first_name COLLATE NOCASE, c.last_name COLLATE NOCASE"
    rows = db.execute(sql, params).fetchall()
    return render_template("contacts/list.html", contacts=rows, q=q)


def company_options(db):
    return db.execute(
        "SELECT id, name FROM companies ORDER BY name COLLATE NOCASE"
    ).fetchall()


@bp.route("/contacts/new", methods=["GET", "POST"])
def contact_new():
    db = get_db()
    form = {"first_name": "", "last_name": "", "email": "", "phone": "", "company_id": "", "notes": ""}
    errors = {}

    if request.method == "POST":
        form = {key: request.form.get(key, "") for key in form}
        data, errors = validate_contact(form, db)
        if not errors:
            cursor = db.execute(
                "INSERT INTO contacts (first_name, last_name, email, phone, company_id, notes,"
                " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    data["first_name"],
                    data["last_name"],
                    data["email"] or None,
                    data["phone"] or None,
                    data["company_id"],
                    data["notes"] or None,
                    now(),
                    now(),
                ),
            )
            log_activity(
                db,
                "contact",
                cursor.lastrowid,
                "created",
                "Added contact {} {}".format(data["first_name"], data["last_name"]),
            )
            db.commit()
            flash("Contact added.", "success")
            return redirect(url_for("main.contact_detail", contact_id=cursor.lastrowid))

    return render_template(
        "contacts/form.html",
        form=form,
        errors=errors,
        companies=company_options(db),
        contact=None,
    )


@bp.route("/contacts/<int:contact_id>")
def contact_detail(contact_id):
    db = get_db()
    contact = db.execute(
        "SELECT c.*, co.name AS company_name FROM contacts c"
        " LEFT JOIN companies co ON co.id = c.company_id WHERE c.id = ?",
        (contact_id,),
    ).fetchone()
    if contact is None:
        abort(404)
    deals = db.execute(
        "SELECT * FROM deals WHERE company_id = ? ORDER BY value DESC", (contact["company_id"],)
    ).fetchall() if contact["company_id"] else []
    history = db.execute(
        "SELECT * FROM activities WHERE entity_type = 'contact' AND entity_id = ?"
        " ORDER BY ts DESC, id DESC LIMIT 20",
        (contact_id,),
    ).fetchall()
    return render_template("contacts/detail.html", contact=contact, deals=deals, history=history)


@bp.route("/contacts/<int:contact_id>/edit", methods=["GET", "POST"])
def contact_edit(contact_id):
    db = get_db()
    contact = db.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,)).fetchone()
    if contact is None:
        abort(404)

    form = {
        "first_name": contact["first_name"],
        "last_name": contact["last_name"],
        "email": contact["email"] or "",
        "phone": contact["phone"] or "",
        "company_id": str(contact["company_id"]) if contact["company_id"] else "",
        "notes": contact["notes"] or "",
    }
    errors = {}

    if request.method == "POST":
        form = {key: request.form.get(key, "") for key in form}
        data, errors = validate_contact(form, db, contact_id=contact_id)
        if not errors:
            db.execute(
                "UPDATE contacts SET first_name = ?, last_name = ?, email = ?, phone = ?,"
                " company_id = ?, notes = ?, updated_at = ? WHERE id = ?",
                (
                    data["first_name"],
                    data["last_name"],
                    data["email"] or None,
                    data["phone"] or None,
                    data["company_id"],
                    data["notes"] or None,
                    now(),
                    contact_id,
                ),
            )
            log_activity(
                db,
                "contact",
                contact_id,
                "updated",
                "Updated contact {} {}".format(data["first_name"], data["last_name"]),
            )
            db.commit()
            flash("Contact saved.", "success")
            return redirect(url_for("main.contact_detail", contact_id=contact_id))

    return render_template(
        "contacts/form.html",
        form=form,
        errors=errors,
        companies=company_options(db),
        contact=contact,
    )


# Companies ----------------------------------------------------------------


@bp.route("/companies")
def companies():
    db = get_db()
    rows = db.execute(
        "SELECT co.*, COUNT(DISTINCT c.id) AS contact_count,"
        " COUNT(DISTINCT d.id) AS deal_count"
        " FROM companies co"
        " LEFT JOIN contacts c ON c.company_id = co.id"
        " LEFT JOIN deals d ON d.company_id = co.id"
        " GROUP BY co.id ORDER BY co.name COLLATE NOCASE"
    ).fetchall()
    return render_template("companies/list.html", companies=rows)


@bp.route("/companies/new", methods=["GET", "POST"])
def company_new():
    db = get_db()
    form = {"name": "", "industry": "", "website": ""}
    errors = {}

    if request.method == "POST":
        form = {key: request.form.get(key, "") for key in form}
        data, errors = validate_company(form, db)
        if not errors:
            cursor = db.execute(
                "INSERT INTO companies (name, industry, website, created_at) VALUES (?, ?, ?, ?)",
                (data["name"], data["industry"] or None, data["website"] or None, now()),
            )
            log_activity(
                db, "company", cursor.lastrowid, "created", "Added company {}".format(data["name"])
            )
            db.commit()
            flash("Company added.", "success")
            return redirect(url_for("main.companies"))

    return render_template("companies/form.html", form=form, errors=errors)


# Deals --------------------------------------------------------------------


@bp.route("/deals/new", methods=["GET", "POST"])
def deal_new():
    db = get_db()
    form = {"title": "", "company_id": request.args.get("company_id", ""), "stage": "lead", "value": "", "close_date": ""}
    errors = {}

    if request.method == "POST":
        form = {key: request.form.get(key, "") for key in form}
        data, errors = validate_deal(form, db)
        if not errors:
            won_at = now() if data["stage"] == "won" else None
            cursor = db.execute(
                "INSERT INTO deals (title, company_id, stage, value, close_date, won_at,"
                " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    data["title"],
                    data["company_id"],
                    data["stage"],
                    data["value"],
                    data["close_date"],
                    won_at,
                    now(),
                    now(),
                ),
            )
            log_activity(
                db,
                "deal",
                cursor.lastrowid,
                "created",
                "Added deal {} at {} stage".format(data["title"], data["stage"]),
            )
            db.commit()
            flash("Deal added.", "success")
            return redirect(url_for("main.pipeline"))

    return render_template(
        "deals/form.html", form=form, errors=errors, companies=company_options(db), deal=None
    )


@bp.route("/deals/<int:deal_id>/edit", methods=["GET", "POST"])
def deal_edit(deal_id):
    db = get_db()
    deal = db.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
    if deal is None:
        abort(404)

    form = {
        "title": deal["title"],
        "company_id": str(deal["company_id"]),
        "stage": deal["stage"],
        "value": "{:g}".format(deal["value"]),
        "close_date": deal["close_date"] or "",
    }
    errors = {}

    if request.method == "POST":
        form = {key: request.form.get(key, "") for key in form}
        data, errors = validate_deal(form, db)
        if not errors:
            won_at = deal["won_at"]
            if data["stage"] == "won" and not won_at:
                won_at = now()
            elif data["stage"] != "won":
                won_at = None
            db.execute(
                "UPDATE deals SET title = ?, company_id = ?, stage = ?, value = ?,"
                " close_date = ?, won_at = ?, updated_at = ? WHERE id = ?",
                (
                    data["title"],
                    data["company_id"],
                    data["stage"],
                    data["value"],
                    data["close_date"],
                    won_at,
                    now(),
                    deal_id,
                ),
            )
            if data["stage"] != deal["stage"]:
                summary = "Moved deal {} from {} to {}".format(
                    data["title"], deal["stage"], data["stage"]
                )
            else:
                summary = "Updated deal {}".format(data["title"])
            log_activity(db, "deal", deal_id, "updated", summary)
            db.commit()
            flash("Deal saved.", "success")
            return redirect(url_for("main.pipeline"))

    return render_template(
        "deals/form.html", form=form, errors=errors, companies=company_options(db), deal=deal
    )


@bp.route("/pipeline")
def pipeline():
    db = get_db()
    rows = db.execute(
        "SELECT d.*, co.name AS company_name FROM deals d"
        " JOIN companies co ON co.id = d.company_id"
        " ORDER BY d.value DESC"
    ).fetchall()
    columns = []
    for stage in stage_totals(db):
        deals = [row for row in rows if row["stage"] == stage["name"]]
        columns.append({"stage": stage["name"], "deals": deals, "count": len(deals), "total": stage["total"]})
    return render_template("pipeline.html", columns=columns)


@bp.route("/activities")
def activities():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM activities ORDER BY ts DESC, id DESC LIMIT 100"
    ).fetchall()
    return render_template("activities.html", activities=rows)
