def test_company_list_is_empty(client):
    body = client.get("/companies").get_data(as_text=True)
    assert "No companies yet" in body


def test_create_company(client, app):
    response = client.post(
        "/companies/new",
        data={"name": "Northwind Logistics", "industry": "Logistics", "website": "northwind.example"},
        follow_redirects=True,
    )
    body = response.get_data(as_text=True)

    assert "Company added." in body
    assert "Northwind Logistics" in body
    assert "Logistics" in body


def test_company_needs_a_name(client):
    body = client.post("/companies/new", data={"name": "  "}).get_data(as_text=True)
    assert "Company name is required." in body


def test_company_names_are_unique(client):
    client.post("/companies/new", data={"name": "Copperleaf Studio"})
    body = client.post("/companies/new", data={"name": "copperleaf studio"}).get_data(as_text=True)
    assert "A company with this name already exists." in body


def test_company_rejects_bad_website(client):
    body = client.post(
        "/companies/new", data={"name": "Harborline Foods", "website": "not a site"}
    ).get_data(as_text=True)
    assert "Enter a website like example.com." in body


def test_company_list_counts_contacts_and_deals(client, add_company, add_deal, db):
    company = add_company()
    add_deal(company, title="Retail sales dashboard", stage="won", value=520000)
    for first in ("Priya", "Meera"):
        db.execute(
            "INSERT INTO contacts (first_name, last_name, company_id, created_at, updated_at)"
            " VALUES (?, 'Raman', ?, '2026-12-01 09:00:00', '2026-12-01 09:00:00')",
            (first, company),
        )
    db.commit()

    body = client.get("/companies").get_data(as_text=True)
    assert "Brightline Analytics" in body
    # two contacts and one deal counted for this company
    assert "<td class=\"num\">2</td>" in body
    assert "<td class=\"num\">1</td>" in body
