def test_positions_get_returns_seeded_rows(client):
    response = client.get("/wine/api/positions")

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert [row["id"] for row in data] == [1, 2, 3, 4]
    assert data[0] == {
        "id": 1,
        "wine_id": 1,
        "wall": "north",
        "casier": "A",
        "quantity": 4,
        "size_id": 1,
        "size": "75 cl",
    }


def test_positions_post_creates_a_new_position(client):
    response = client.post(
        "/wine/api/positions",
        json={
            "wine_id": 2,
            "wall": "north",
            "casier": "A",
            "quantity": 2,
            "size_id": 1,
        },
    )

    assert response.status_code == 201, response.get_json()
    data = response.get_json()["data"]
    assert data["wine_id"] == 2
    assert data["quantity"] == 2
    assert data["size"] == "75 cl"


def test_positions_post_pins_current_over_stock_error(client):
    response = client.post(
        "/wine/api/positions",
        json={
            "wine_id": 2,
            "wall": "south",
            "casier": "B",
            "quantity": 9,
            "size_id": 1,
        },
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "success": False,
        "error": "Quantité trop élevée : maximum 8 bouteille(s) à ranger (stock possédé 8, déjà en cave 0)",
        "code": "HORS_STOCK",
        "details": {"maximum": 8, "possedees": 8, "deja_placees": 0},
    }


def test_positions_put_updates_quantity(client):
    response = client.put(
        "/wine/api/positions/3",
        json={"quantity": 8, "size_id": 1},
    )

    assert response.status_code == 200
    assert response.get_json()["data"]["quantity"] == 8


def test_positions_delete_removes_the_position(client):
    response = client.delete("/wine/api/positions/4")

    assert response.status_code == 200
    assert response.get_json() == {"success": True}
    assert [row["id"] for row in client.get("/wine/api/positions").get_json()["data"]] == [1, 2, 3]
