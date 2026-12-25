from crm.db import get_db


def contact_form(**overrides):
    data = {
        "first_name": "Priya",
        "last_name": "Raman",
        "email": "priya.raman@brightline.example",
        "phone": "+91 98200 41122",
        "company_id": "",
        "notes": "Heads analytics.",
    }
    data.update(overrides)
    return data


def test_contact_list_is_empty(client):
    body = client.get("/contacts").get_data(as_text=True)
    assert "No contacts yet" in body


def test_create_contact(client, add_company, app):
    company = add_company()
    response = client.post(
        "/contacts/new", data=contact_form(company_id=str(company)), follow_redirects=True
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Contact added." in body
    assert "Priya Raman" in body
    assert "Brightline Analytics" in body

    with app.app_context():
        row = get_db().execute("SELECT * FROM contacts").fetchone()
    assert row["email"] == "priya.raman@brightline.example"
    assert row["company_id"] == company


def test_contact_needs_first_and_last_name(client):
    body = client.post("/contacts/new", data=contact_form(first_name="", last_name="")).get_data(
        as_text=True
    )
    assert "First name is required." in body
    assert "Last name is required." in body


def test_contact_rejects_bad_email(client):
    body = client.post("/contacts/new", data=contact_form(email="priya at example")).get_data(
        as_text=True
    )
    assert "Enter a valid email address" in body


def test_contact_rejects_duplicate_email(client, app):
    client.post("/contacts/new", data=contact_form())
    body = client.post(
        "/contacts/new", data=contact_form(first_name="Meera", last_name="Iyer")
    ).get_data(as_text=True)

    assert "Another contact already uses this email." in body
    with app.app_context():
        count = get_db().execute("SELECT COUNT(*) AS n FROM contacts").fetchone()["n"]
    assert count == 1


def test_contact_rejects_bad_phone(client):
    body = client.post("/contacts/new", data=contact_form(phone="call me maybe")).get_data(
        as_text=True
    )
    assert "Phone can only contain digits" in body


def test_contact_rejects_short_phone(client):
    body = client.post("/contacts/new", data=contact_form(phone="12345")).get_data(as_text=True)
    assert "too short" in body


def test_contact_rejects_unknown_company(client):
    body = client.post("/contacts/new", data=contact_form(company_id="999")).get_data(as_text=True)
    assert "Pick a company from the list." in body


def test_contact_search_matches_name_and_company(client, add_company, db):
    company = add_company("Northwind Logistics")
    db.execute(
        "INSERT INTO contacts (first_name, last_name, email, company_id, created_at, updated_at)"
        " VALUES ('Arjun', 'Mehta', 'arjun@northwind.example', ?, '2026-12-01 09:00:00', '2026-12-01 09:00:00')",
        (company,),
    )
    db.execute(
        "INSERT INTO contacts (first_name, last_name, email, created_at, updated_at)"
        " VALUES ('Rohan', 'Kapoor', 'rohan@example.com', '2026-12-01 09:00:00', '2026-12-01 09:00:00')"
    )
    db.commit()

    by_name = client.get("/contacts?q=arjun").get_data(as_text=True)
    assert "Arjun Mehta" in by_name
    assert "Rohan Kapoor" not in by_name

    by_company = client.get("/contacts?q=Northwind").get_data(as_text=True)
    assert "Arjun Mehta" in by_company
    assert "Rohan Kapoor" not in by_company

    nothing = client.get("/contacts?q=zzzz").get_data(as_text=True)
    assert 'No contact matches "zzzz"' in nothing


def test_edit_contact_saves_changes(client, add_company, db):
    company = add_company()
    cursor = db.execute(
        "INSERT INTO contacts (first_name, last_name, email, created_at, updated_at)"
        " VALUES ('Sofia', 'DSouza', 'sofia@copperleaf.example', '2026-12-01 09:00:00', '2026-12-01 09:00:00')"
    )
    db.commit()
    contact_id = cursor.lastrowid

    response = client.post(
        "/contacts/{}/edit".format(contact_id),
        data=contact_form(
            first_name="Sofia",
            last_name="D'Souza",
            email="sofia@copperleaf.example",
            company_id=str(company),
            notes="Prefers a call.",
        ),
        follow_redirects=True,
    )
    body = response.get_data(as_text=True)

    assert "Contact saved." in body
    assert "Prefers a call." in body
    row = db.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,)).fetchone()
    assert row["last_name"] == "D'Souza"
    assert row["company_id"] == company


def test_edit_missing_contact_returns_404(client):
    response = client.get("/contacts/999/edit")
    assert response.status_code == 404


def test_contact_detail_shows_company_deals(client, add_company, add_deal, db):
    company = add_company()
    add_deal(company, title="Data warehouse audit", value=220000)
    cursor = db.execute(
        "INSERT INTO contacts (first_name, last_name, company_id, created_at, updated_at)"
        " VALUES ('Meera', 'Iyer', ?, '2026-12-01 09:00:00', '2026-12-01 09:00:00')",
        (company,),
    )
    db.commit()

    body = client.get("/contacts/{}".format(cursor.lastrowid)).get_data(as_text=True)
    assert "Meera Iyer" in body
    assert "Data warehouse audit" in body
    assert "Brightline Analytics" in body


def test_missing_contact_detail_returns_404(client):
    assert client.get("/contacts/1234").status_code == 404


def test_search_treats_like_wildcards_as_literal_text(client, add_company):
    # "%" and "_" are LIKE wildcards; a search for them used to match everything.
    company = add_company()
    for first, notes in (("Alice", "50% off"), ("Bob", "plain")):
        client.post(
            "/contacts/new",
            data={
                "first_name": first,
                "last_name": "Tester",
                "email": "",
                "phone": "",
                "company_id": str(company),
                "notes": notes,
            },
        )

    wildcard = client.get("/contacts?q=%25").get_data(as_text=True)
    assert "Alice" in wildcard and "Bob" not in wildcard

    underscore = client.get("/contacts?q=_").get_data(as_text=True)
    assert "Alice" not in underscore and "Bob" not in underscore

    literal = client.get("/contacts?q=50%25").get_data(as_text=True)
    assert "Alice" in literal and "Bob" not in literal
