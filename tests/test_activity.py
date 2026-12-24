def test_activity_log_starts_empty(client):
    body = client.get("/activities").get_data(as_text=True)
    assert "The log is empty" in body


def test_adding_a_contact_is_logged(client, app):
    client.post(
        "/contacts/new",
        data={"first_name": "Priya", "last_name": "Raman", "email": "priya@brightline.example"},
    )
    body = client.get("/activities").get_data(as_text=True)
    assert "Added contact Priya Raman" in body


def test_adding_a_company_is_logged(client):
    client.post("/companies/new", data={"name": "Harborline Foods"})
    body = client.get("/activities").get_data(as_text=True)
    assert "Added company Harborline Foods" in body


def test_stage_change_is_logged(client, add_company, add_deal):
    company = add_company()
    deal_id = add_deal(company, title="Brand site rebuild", stage="qualified")

    client.post(
        "/deals/{}/edit".format(deal_id),
        data={
            "title": "Brand site rebuild",
            "company_id": str(company),
            "stage": "proposal",
            "value": "275000",
            "close_date": "2026-12-28",
        },
    )
    body = client.get("/activities").get_data(as_text=True)
    assert "Moved deal Brand site rebuild from qualified to proposal" in body


def test_dashboard_shows_recent_activity(client, add_company):
    client.post("/companies/new", data={"name": "Copperleaf Studio"})
    body = client.get("/").get_data(as_text=True)
    assert "Added company Copperleaf Studio" in body
