def deal_form(**overrides):
    data = {
        "title": "Analytics dashboard rollout",
        "company_id": "",
        "stage": "lead",
        "value": "480000",
        "close_date": "2026-12-30",
    }
    data.update(overrides)
    return data


def test_create_deal(client, add_company, app):
    company = add_company()
    response = client.post(
        "/deals/new", data=deal_form(company_id=str(company)), follow_redirects=True
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Deal added." in body
    assert "Analytics dashboard rollout" in body
    assert "$480,000" in body


def test_deal_needs_a_company(client):
    body = client.post("/deals/new", data=deal_form()).get_data(as_text=True)
    assert "Choose the company this deal belongs to." in body


def test_deal_rejects_unknown_company(client):
    body = client.post("/deals/new", data=deal_form(company_id="42")).get_data(as_text=True)
    assert "Choose a company from the list." in body


def test_deal_needs_a_title(client, add_company):
    company = add_company()
    body = client.post(
        "/deals/new", data=deal_form(title="", company_id=str(company))
    ).get_data(as_text=True)
    assert "Deal title is required." in body


def test_deal_rejects_unknown_stage(client, add_company):
    company = add_company()
    body = client.post(
        "/deals/new", data=deal_form(company_id=str(company), stage="negotiation")
    ).get_data(as_text=True)
    assert "Choose one of the five stages." in body


def test_deal_rejects_negative_value(client, add_company):
    company = add_company()
    body = client.post(
        "/deals/new", data=deal_form(company_id=str(company), value="-500")
    ).get_data(as_text=True)
    assert "Deal value cannot be negative." in body


def test_deal_rejects_words_as_value(client, add_company):
    company = add_company()
    body = client.post(
        "/deals/new", data=deal_form(company_id=str(company), value="a lot")
    ).get_data(as_text=True)
    assert "Enter the value as a number" in body


def test_deal_rejects_bad_close_date(client, add_company):
    company = add_company()
    body = client.post(
        "/deals/new", data=deal_form(company_id=str(company), close_date="30-12-2026")
    ).get_data(as_text=True)
    assert "Enter the close date as YYYY-MM-DD." in body


def test_deal_accepts_comma_grouped_value(client, add_company, db):
    company = add_company()
    client.post(
        "/deals/new", data=deal_form(company_id=str(company), value="1,20,000")
    )
    row = db.execute("SELECT value FROM deals").fetchone()
    assert row["value"] == 120000


def test_moving_a_deal_to_won_stamps_the_date(client, add_company, add_deal, db):
    company = add_company()
    deal_id = add_deal(company, stage="proposal")

    client.post(
        "/deals/{}/edit".format(deal_id),
        data=deal_form(company_id=str(company), stage="won"),
        follow_redirects=True,
    )
    row = db.execute("SELECT stage, won_at FROM deals WHERE id = ?", (deal_id,)).fetchone()
    assert row["stage"] == "won"
    assert row["won_at"] is not None


def test_moving_a_deal_back_from_won_clears_the_date(client, add_company, add_deal, db):
    company = add_company()
    deal_id = add_deal(company, stage="won", won_at="2026-12-02 10:00:00")

    client.post(
        "/deals/{}/edit".format(deal_id),
        data=deal_form(company_id=str(company), stage="proposal"),
        follow_redirects=True,
    )
    row = db.execute("SELECT stage, won_at FROM deals WHERE id = ?", (deal_id,)).fetchone()
    assert row["stage"] == "proposal"
    assert row["won_at"] is None


def test_edit_missing_deal_returns_404(client):
    assert client.get("/deals/999/edit").status_code == 404


def test_pipeline_groups_deals_and_totals_each_stage(client, add_company, add_deal):
    company = add_company()
    add_deal(company, title="Route optimisation pilot", stage="lead", value=150000)
    add_deal(company, title="Fleet reporting retainer", stage="won", value=360000, won_at="2026-12-02 10:00:00")

    body = client.get("/pipeline").get_data(as_text=True)
    assert "Route optimisation pilot" in body
    assert "Fleet reporting retainer" in body
    assert "$150,000" in body
    assert "$360,000" in body
    assert "Nothing here yet." in body  # the three stages with no deals


def test_pipeline_is_empty_without_deals(client):
    body = client.get("/pipeline").get_data(as_text=True)
    assert "0 deals" in body


def test_deal_rejects_nan_as_a_value(client, add_company, db):
    # "nan" parses as a float, but sqlite turns it into NULL, so this used to end
    # in a NOT NULL IntegrityError and a 500 instead of a form error.
    company = add_company()
    response = client.post(
        "/deals/new", data=deal_form(company_id=str(company), value="nan")
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Enter the value as a number, like 25000." in body
    assert db.execute("SELECT count(*) AS c FROM deals").fetchone()["c"] == 0


def test_deal_rejects_infinity_as_too_large(client, add_company, db):
    company = add_company()
    for value in ("inf", "1e309"):
        response = client.post(
            "/deals/new", data=deal_form(company_id=str(company), value=value)
        )
        assert "That value is too large for this app." in response.get_data(as_text=True)
    assert db.execute("SELECT count(*) AS c FROM deals").fetchone()["c"] == 0
