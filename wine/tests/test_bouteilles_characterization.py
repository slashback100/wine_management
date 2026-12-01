def _by_id(response):
    return {wine["id"]: wine for wine in response.get_json()["data"]}


def test_wines_list_pins_current_bottle_and_to_store_shapes(client):
    response = client.get("/wine/api/wines")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["count"] == 4
    assert payload["total_bottles"] == 24

    wines = _by_id(response)
    assert wines[1]["bottles"] == [
        {"size": "75 cl", "quantity": 4},
        {"size": "150 cl", "quantity": 2},
    ]
    assert wines[1]["bottlesToStore"] == []
    assert wines[1]["bottle_count"] == 0

    assert wines[2]["bottles"] == [{"size": "75 cl", "quantity": 8}]
    assert wines[2]["bottlesToStore"] == [{"size": "75 cl", "quantity": 5}]
    assert wines[2]["bottle_count"] == 8

    assert wines[3]["bottles"] == [{"size": "75 cl", "quantity": 10}]
    assert wines[3]["bottlesToStore"] == []
    assert wines[3]["bottle_count"] == 0

    assert wines[4]["bottles"] == []
    assert wines[4]["bottlesToStore"] == []


def test_wines_list_pins_current_in_stock_and_not_stored_filters(client):
    in_stock = _by_id(client.get("/wine/api/wines?in_stock=1"))
    assert set(in_stock) == {1, 2, 3}

    not_stored = _by_id(client.get("/wine/api/wines?not_stored=1"))
    assert set(not_stored) == {2}


def test_wine_detail_pins_current_over_placement_behaviour(client):
    response = client.get("/wine/api/wines/3")

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["bottles"] == [{"size": "75 cl", "quantity": 10}]
    assert data["bottlesToStore"] == []
    assert data["not_stored"] == 0
    assert data["not_stored_by_size"] == {}


def test_wine_detail_pins_current_per_size_behaviour(client):
    response = client.get("/wine/api/wines/2")

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["bottles"] == [{"size": "75 cl", "quantity": 8}]
    assert data["bottlesToStore"] == [{"size": "75 cl", "quantity": 5}]
    assert data["not_stored"] == 5
    assert data["not_stored_by_size"] == {"1": 5}


def test_stats_pins_current_placed_bottle_and_capacity_counts(client):
    response = client.get("/wine/api/stats")

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["total_wines"] == 3
    assert data["total_bottles"] == 21
    assert data["total_capacity"] == 40
    assert data["available"] == 19
    assert data["by_color"] == [
        {"label": "Blanc", "count": 12},
        {"label": "Rouge", "count": 9},
    ]
    assert data["by_region"] == [{"label": "Bordeaux", "count": 21}]
