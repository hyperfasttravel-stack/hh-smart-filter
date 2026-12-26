import subprocess
import sys
import time
import urllib.request
import pytest
from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:8000"

@pytest.fixture(scope="module", autouse=True)
def live_server():
    proc = subprocess.Popen(
        [sys.executable, "app.py"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(40):
        try:
            urllib.request.urlopen(f"{BASE_URL}/", timeout=1)
            break
        except Exception:
            time.sleep(0.2)
    yield
    proc.terminate()
    proc.wait(timeout=5)


def test_01_page_loads():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BASE_URL)
        page.wait_for_selector("#q-text", timeout=5000)
        assert page.locator("#search-btn").is_visible()
        assert page.locator("#db-panel").is_visible()
        browser.close()


def test_02_buttons_exist():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BASE_URL)
        page.wait_for_selector("#search-btn", timeout=5000)
        assert page.locator("#btn-refresh").is_visible()
        browser.close()


def test_03_profile_saved_in_localstorage():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BASE_URL)
        page.wait_for_selector("#q-profile", timeout=5000)
        page.fill("#q-profile", "# Test\nPython, FastAPI")
        page.dispatch_event("#q-profile", "input")
        page.wait_for_timeout(300)
        val = page.evaluate("localStorage.getItem('hh_profile_v1')")
        assert "Python" in (val or "")
        browser.close()


def test_04_db_panel_visible():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BASE_URL)
        page.wait_for_selector("#db-panel", timeout=5000)
        assert "База статусов" in page.locator("#db-panel").inner_text()
        browser.close()

def test_05_db_panel_visible():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BASE_URL)
        page.wait_for_selector("#db-panel", timeout=5000)
        assert "База статусов" in page.locator("#db-panel").inner_text()
        browser.close()


def test_06_refresh_button_exists():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BASE_URL)
        page.wait_for_selector("#btn-refresh", timeout=5000)
        assert page.locator("#btn-refresh").is_visible()
        browser.close()


def test_07_status_buttons_exist():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BASE_URL)
        page.wait_for_timeout(2000)
        # если есть карточки — проверить кнопки статуса
        if page.locator(".vac-card").count() > 0:
            assert page.locator(".vac-card button[title='viewed']").count() >= 1
        browser.close()