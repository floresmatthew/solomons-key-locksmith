import json
import re
from pathlib import Path

import pytest

from skrand.core.seeds import GENERATOR_VERSION

TEMPLATES = Path(__file__).resolve().parent.parent / "src" / "skrand" / "web" / "templates"

PAGES = ["/", "/randomize", "/editor", "/levels", "/login", "/about", "/terms", "/privacy"]


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


@pytest.mark.parametrize("path", PAGES)
def test_every_public_page_renders_with_the_shared_layout(client, path):
    response = client.get(path)
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "LOCKSMITH" in page
    assert "data-rom-pill" in page and "data-rom-dialog" in page
    for link in ("/randomize", "/levels", "/editor", "/about", "/terms", "/privacy"):
        assert f'href="{link}"' in page


def test_home_has_the_three_doors_and_the_rom_band(client):
    page = client.get("/").get_data(as_text=True)
    for text in ("Randomize", "Community levels", "Level editor",
                 "Before you play: load your ROM", "Community levels are coming"):
        assert text in page


@pytest.mark.parametrize("path", ["/", "/randomize"])
def test_pages_that_need_the_rom_embed_the_panel(client, path):
    page = client.get(path).get_data(as_text=True)
    assert page.count("data-rom-panel") == 2  # the page's own panel and the dialog's


def test_known_roms_reach_the_page_as_json(client):
    page = client.get("/").get_data(as_text=True)
    match = re.search(r'<script id="known-roms" type="application/json">(.*?)</script>', page, re.S)
    roms = json.loads(match.group(1))
    us = next(rom for rom in roms if rom["region"] == "US")
    assert us["crc32"] == "B7A00D99" and us["crc32_no_header"] == "40684E95"
    assert us["supported"] is True


def test_static_files_are_served(client):
    for path in ("/static/css/site.css", "/static/js/rom.js", "/static/js/editor.js"):
        assert client.get(path).status_code == 200, path


def test_random_seed_goes_to_its_seed_page(client):
    response = client.post("/seeds", data={"preset": "original"})
    assert response.status_code == 302
    location = response.headers["Location"]
    assert location.startswith(f"/seed/{GENERATOR_VERSION}-")

    page = client.get(location).get_data(as_text=True)
    assert "preset: original" in page
    assert "may not match" not in page
    assert location.removeprefix("/seed/") in client.get("/randomize").get_data(as_text=True)


def test_seed_page_warns_about_an_old_generator(client, services, monkeypatch):
    import skrand.services.seed_service as seed_service

    monkeypatch.setattr(seed_service, "GENERATOR_VERSION", "0.0.1")
    old = services.seeds.create_seed()
    page = client.get(f"/seed/{old.seed_code}").get_data(as_text=True)
    assert "may not match" in page


def test_seed_detail_returns_json(client, services):
    created = services.seeds.create_seed({"mode": "test"})
    response = client.get(f"/seeds/{created.seed_code}")
    assert response.status_code == 200
    body = response.get_json()
    assert body["seed_code"] == created.seed_code
    assert body["settings"] == {"mode": "test"}


@pytest.mark.parametrize("path", [f"/seed/{GENERATOR_VERSION}-FFFFFFFF", f"/seeds/{GENERATOR_VERSION}-FFFFFFFF",
                                  "/levels/1", "/editor/1", "/users/someone", "/admin/nothing", "/no-such-page"])
def test_missing_things_are_404_pages(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert "There is nothing at this address" in response.get_data(as_text=True)


@pytest.mark.parametrize("path", ["/seed/not-a-seed", "/seeds/not-a-seed"])
def test_malformed_seed_is_400(client, path):
    assert client.get(path).status_code == 400


@pytest.mark.parametrize("page", ["review", "reports", "settings"])
def test_admin_pages_are_closed_until_there_are_admins(client, page):
    response = client.get(f"/admin/{page}")
    assert response.status_code == 403
    assert "Admins only" in response.get_data(as_text=True)


def test_logout_goes_home(client):
    response = client.get("/logout")
    assert response.status_code == 302 and response.headers["Location"] == "/"


def test_no_template_can_send_a_file_to_the_server():
    """The ROM is read in the browser only: no form uploads files, and every
    file input sits outside any form."""
    for path in TEMPLATES.glob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert "multipart/form-data" not in text, path.name
        for form in re.findall(r"<form\b.*?</form>", text, re.S):
            assert 'type="file"' not in form, path.name
