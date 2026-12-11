from skrand.core.seeds import GENERATOR_VERSION


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_index_with_no_seeds(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"No seeds yet" in response.data


def test_generating_a_seed_shows_it_on_the_index(client):
    response = client.post("/seeds")
    assert response.status_code == 302

    page = client.get("/").get_data(as_text=True)
    assert GENERATOR_VERSION in page
    assert "No seeds yet" not in page


def test_seed_detail_returns_json(client, services):
    created = services.seeds.create_seed({"mode": "test"})
    response = client.get(f"/seeds/{created.seed_code}")
    assert response.status_code == 200
    body = response.get_json()
    assert body["seed_code"] == created.seed_code
    assert body["settings"] == {"mode": "test"}


def test_unknown_seed_is_404(client):
    assert client.get(f"/seeds/{GENERATOR_VERSION}-FFFFFFFF").status_code == 404


def test_malformed_seed_is_400(client):
    assert client.get("/seeds/not-a-seed").status_code == 400
