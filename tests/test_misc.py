def test_unknown_page_shows_clean_404(client):
    response = client.get("/nope")
    body = response.get_data(as_text=True)
    assert response.status_code == 404
    assert "That page is not here" in body
    assert "Back to the dashboard" in body


def test_missing_record_uses_the_same_404(client):
    response = client.get("/contacts/404")
    assert response.status_code == 404
    assert "That page is not here" in response.get_data(as_text=True)


def test_navigation_links_are_present(client):
    body = client.get("/").get_data(as_text=True)
    for label in ("Dashboard", "Contacts", "Companies", "Pipeline", "Activity"):
        assert label in body
