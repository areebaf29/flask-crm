"""Form checks for contacts, companies and deals.

Each validator returns ``(cleaned_data, errors)`` and writes nothing. The
routes decide what to do with the result.
"""
import math
import re
from datetime import datetime

STAGES = ["lead", "qualified", "proposal", "won", "lost"]
OPEN_STAGES = ("lead", "qualified", "proposal")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PHONE_CHARS = set("0123456789 +-().")


def _text(form, key):
    return (form.get(key) or "").strip()


def _number(value):
    """Turn '1,20,000' or '1200.50' into a float, or None when it is not a number."""
    cleaned = value.replace(",", "").replace(" ", "")
    if cleaned == "":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def validate_contact(form, db, contact_id=None):
    errors = {}
    data = {
        "first_name": _text(form, "first_name"),
        "last_name": _text(form, "last_name"),
        "email": _text(form, "email").lower(),
        "phone": _text(form, "phone"),
        "company_id": _text(form, "company_id"),
        "notes": _text(form, "notes"),
    }

    if not data["first_name"]:
        errors["first_name"] = "First name is required."
    elif len(data["first_name"]) > 80:
        errors["first_name"] = "First name must be 80 characters or fewer."

    if not data["last_name"]:
        errors["last_name"] = "Last name is required."
    elif len(data["last_name"]) > 80:
        errors["last_name"] = "Last name must be 80 characters or fewer."

    if data["email"]:
        if not EMAIL_RE.match(data["email"]):
            errors["email"] = "Enter a valid email address, like name@company.com."
        else:
            if contact_id is None:
                clash = db.execute(
                    "SELECT id FROM contacts WHERE lower(email) = ?", (data["email"],)
                ).fetchone()
            else:
                clash = db.execute(
                    "SELECT id FROM contacts WHERE lower(email) = ? AND id != ?",
                    (data["email"], contact_id),
                ).fetchone()
            if clash:
                errors["email"] = "Another contact already uses this email."

    if data["phone"]:
        if any(ch not in PHONE_CHARS for ch in data["phone"]):
            errors["phone"] = "Phone can only contain digits, spaces and + - ( )."
        elif sum(ch.isdigit() for ch in data["phone"]) < 6:
            errors["phone"] = "That phone number looks too short."

    if data["company_id"]:
        try:
            company_id = int(data["company_id"])
        except ValueError:
            errors["company_id"] = "Pick a company from the list."
        else:
            exists = db.execute(
                "SELECT id FROM companies WHERE id = ?", (company_id,)
            ).fetchone()
            if exists is None:
                errors["company_id"] = "Pick a company from the list."
            else:
                data["company_id"] = company_id
    else:
        data["company_id"] = None

    if len(data["notes"]) > 2000:
        errors["notes"] = "Notes must be 2000 characters or fewer."

    return data, errors


def validate_company(form, db):
    errors = {}
    data = {
        "name": _text(form, "name"),
        "industry": _text(form, "industry"),
        "website": _text(form, "website"),
    }

    if not data["name"]:
        errors["name"] = "Company name is required."
    elif len(data["name"]) > 120:
        errors["name"] = "Company name must be 120 characters or fewer."
    else:
        clash = db.execute(
            "SELECT id FROM companies WHERE lower(name) = ?", (data["name"].lower(),)
        ).fetchone()
        if clash:
            errors["name"] = "A company with this name already exists."

    if len(data["industry"]) > 80:
        errors["industry"] = "Industry must be 80 characters or fewer."

    if data["website"]:
        if " " in data["website"] or "." not in data["website"]:
            errors["website"] = "Enter a website like example.com."
        elif len(data["website"]) > 200:
            errors["website"] = "That website is too long."

    return data, errors


def validate_deal(form, db):
    errors = {}
    data = {
        "title": _text(form, "title"),
        "company_id": _text(form, "company_id"),
        "stage": _text(form, "stage") or "lead",
        "value": _text(form, "value"),
        "close_date": _text(form, "close_date"),
    }

    if not data["title"]:
        errors["title"] = "Deal title is required."
    elif len(data["title"]) > 120:
        errors["title"] = "Deal title must be 120 characters or fewer."

    if not data["company_id"]:
        errors["company_id"] = "Choose the company this deal belongs to."
    else:
        try:
            company_id = int(data["company_id"])
        except ValueError:
            errors["company_id"] = "Choose a company from the list."
        else:
            exists = db.execute(
                "SELECT id FROM companies WHERE id = ?", (company_id,)
            ).fetchone()
            if exists is None:
                errors["company_id"] = "Choose a company from the list."
            else:
                data["company_id"] = company_id

    if data["stage"] not in STAGES:
        errors["stage"] = "Choose one of the five stages."

    if data["value"] == "":
        errors["value"] = "Deal value is required."
    else:
        amount = _number(data["value"])
        if amount is None or math.isnan(amount):
            # "nan" parses as a float, but sqlite stores it as NULL, so the INSERT
            # would fail on the NOT NULL column instead of showing a form error.
            errors["value"] = "Enter the value as a number, like 25000."
        elif amount < 0:
            errors["value"] = "Deal value cannot be negative."
        elif amount > 1_000_000_000:
            errors["value"] = "That value is too large for this app."
        else:
            data["value"] = round(amount, 2)

    if data["close_date"]:
        try:
            datetime.strptime(data["close_date"], "%Y-%m-%d")
        except ValueError:
            errors["close_date"] = "Enter the close date as YYYY-MM-DD."
    else:
        data["close_date"] = None

    return data, errors
