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


def test_pages_use_the_shared_stylesheet_and_theme_script(client):
    page = client.get("/").get_data(as_text=True)
    assert "/static/css/locksmith.css" in page
    assert "/static/js/theme.js" in page


def test_header_has_the_theme_toggle(client):
    page = client.get("/").get_data(as_text=True)
    header = page.split('<header class="site-header">', 1)[1].split("</header>", 1)[0]
    assert 'class="theme-toggle"' in header


def test_stylesheet_defines_both_themes(client):
    response = client.get("/static/css/locksmith.css")
    assert response.status_code == 200
    css = response.get_data(as_text=True)
    assert ':root[data-theme="light"]' in css
    assert "prefers-color-scheme: light" in css
    # The light theme's page color, as chosen in the home page mockups.
    assert "#F7F4EC" in css


def test_theme_script_is_served(client):
    response = client.get("/static/js/theme.js")
    assert response.status_code == 200
    assert "locksmith-theme" in response.get_data(as_text=True)


def test_randomizer_page(client):
    page = client.get("/randomize").get_data(as_text=True)
    assert 'id="randomizer"' in page
    assert "Short race" in page and "Original game" in page
    assert "/static/js/randomizer.js" in page
    assert "pyodide" in page  # where the browser loads Python from


def test_header_links_to_the_randomizer(client):
    page = client.get("/").get_data(as_text=True)
    assert 'href="/randomize"' in page


def test_core_archive_holds_only_the_core(client):
    import io
    import zipfile

    response = client.get("/py/skrand-core.zip")
    assert response.status_code == 200
    names = zipfile.ZipFile(io.BytesIO(response.data)).namelist()
    assert "skrand/core/randomizer.py" in names
    assert "skrand/core/bps.py" in names
    assert all(n.startswith("skrand/core/") or n == "skrand/__init__.py" for n in names)


def test_seed_api_creates_a_recorded_seed(client, services):
    response = client.post("/api/seeds", json={"preset": "short-race"})
    assert response.status_code == 201
    code = response.get_json()["seed_code"]
    assert code.startswith(GENERATOR_VERSION + "-")
    assert services.seeds.get_seed(code).settings == {"preset": "short-race"}


def test_seed_api_refuses_unknown_presets(client):
    assert client.post("/api/seeds", json={"preset": "nope"}).status_code == 400
    assert client.post("/api/seeds", data="x").status_code == 400
