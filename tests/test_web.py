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
    assert "/static/js/bps.js" in page and "/static/js/randomizer.js" in page
    assert "B7A00D99" in page  # the known ROMs the browser checks against
    assert "pyodide" not in page.lower()


def test_header_links_to_the_randomizer(client):
    page = client.get("/").get_data(as_text=True)
    assert 'href="/randomize"' in page


US = "B7A00D99"


def test_generate_returns_a_patch_and_records_the_seed(client, services):
    import base64

    response = client.post("/api/generate", json={"preset": "short-race", "rom_crc": US})
    assert response.status_code == 201
    body = response.get_json()
    assert body["seed_code"].startswith(GENERATOR_VERSION + "-")
    assert base64.b64decode(body["patch"])[:4] == b"BPS1"
    assert len(body["moved"]) >= 8
    assert body["target_crc"] is None and body["reused"] is False
    assert services.seeds.get_seed(body["seed_code"]).settings == {"preset": "short-race"}


def test_generate_refuses_bad_requests(client):
    assert client.post("/api/generate", json={"preset": "short-race"}).status_code == 400
    bad = client.post("/api/generate", json={"preset": "short-race", "rom_crc": "12345678"})
    assert bad.status_code == 400 and "supports" in bad.get_json()["error"]
    nope = client.post("/api/generate", json={"preset": "nope", "rom_crc": US})
    assert "Unknown preset" in nope.get_json()["error"]


def test_reporting_the_checksum_completes_the_stored_patch(client):
    body = client.post("/api/generate", json={"preset": "short-race", "rom_crc": US}).get_json()
    code = body["seed_code"]
    assert client.get(f"/seeds/{code}/patch.bps").status_code == 404  # not complete yet
    report = client.post(body["report_url"], json={"crc": "0badc0de"})
    assert report.get_json() == {"status": "recorded"}
    assert client.post(body["report_url"], json={"crc": "0BADC0DE"}).get_json() == {"status": "matches"}
    assert client.post(body["report_url"], json={"crc": "11111111"}).get_json() == {"status": "mismatch"}
    assert client.post(body["report_url"], json={"crc": "xyz"}).status_code == 400
    patch = client.get(f"/seeds/{code}/patch.bps")
    assert patch.status_code == 200 and patch.data[:4] == b"BPS1"
    again = client.post("/api/generate", json={"preset": "original", "seed_code": code, "rom_crc": US})
    again_body = again.get_json()
    assert again_body["reused"] is True
    assert again_body["preset"] == "short-race"  # the seed keeps the preset it was made with
    assert again_body["target_crc"] == "0BADC0DE"


def test_reporting_for_an_unknown_seed_is_404(client):
    assert client.post("/api/seeds/0.1.0-FFFFFFFF/target-crc", json={"crc": "00000000"}).status_code == 404
