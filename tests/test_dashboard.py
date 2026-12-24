from datetime import datetime


def test_dashboard_loads(client):
    response = client.get("/")
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Open deals" in body
    assert "Won this month" in body
    assert "Value by stage" in body


def test_dashboard_totals_open_deals(client, add_company, add_deal):
    company = add_company()
    add_deal(company, stage="lead", value=2000)
    add_deal(company, stage="qualified", value=5000)
    add_deal(company, stage="won", value=9000, won_at="2020-01-05 10:00:00")

    body = client.get("/").get_data(as_text=True)
    assert "$7,000 still in play" in body
    assert "$0 closed" in body


def test_dashboard_counts_only_this_months_wins(client, add_company, add_deal):
    company = add_company()
    this_month = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    add_deal(company, stage="won", value=5000, won_at=this_month)
    add_deal(company, stage="won", value=9000, won_at="2020-01-05 10:00:00")

    body = client.get("/").get_data(as_text=True)
    assert "$5,000 closed" in body
    assert "$9,000 closed" not in body


def test_dashboard_shows_value_by_stage(client, add_company, add_deal):
    company = add_company()
    add_deal(company, stage="proposal", value=125000)
    body = client.get("/").get_data(as_text=True)
    assert "$125,000" in body


def test_dashboard_counts_contacts_and_companies(client, add_company, db):
    add_company("Brightline Analytics")
    add_company("Northwind Logistics")
    db.execute(
        "INSERT INTO contacts (first_name, last_name, created_at, updated_at)"
        " VALUES ('Priya', 'Raman', '2026-12-01 09:00:00', '2026-12-01 09:00:00')"
    )
    db.commit()

    body = client.get("/").get_data(as_text=True)
    assert "across 2 companies" in body
