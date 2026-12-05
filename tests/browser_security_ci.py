"""Executado somente no CI contra o container descartável."""
import os
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:18080"


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        erros_csp = []
        page.on("console", lambda msg: erros_csp.append(msg.text) if "Content Security Policy" in msg.text and msg.type == "error" else None)
        page.goto(BASE + "/interface")
        page.locator('[name=username]').fill("ci-admin")
        page.locator('[name=password]').fill(os.environ["LOGIFLOW_CI_PASSWORD"])
        page.locator("#login-form button[type=submit]").click()
        expect(page.locator("#shell")).to_be_visible(timeout=15000)
        expect(page.locator(".cards")).to_be_visible(timeout=15000)
        expect(page.locator("progress.bar-track").first).to_be_visible()
        assert not erros_csp, "Violação de CSP durante a navegação"
        page.locator('[data-action=logout]').click()
        expect(page.locator("#login")).to_be_visible()
        assert page.evaluate("sessionStorage.getItem('logiflow_token')") is None
        sem_js = browser.new_page(java_script_enabled=False)
        sem_js.goto(BASE + "/interface")
        sem_js.locator('[name=username]').fill("usuario-ficticio")
        sem_js.locator('[name=password]').fill("senha-ficticia")
        with sem_js.expect_navigation() as nav:
            sem_js.locator("#login-form button[type=submit]").click()
        assert nav.value.status == 405
        assert not urlsplit(sem_js.url).query
        browser.close()
    print("Fluxos de navegador aprovados")


if __name__ == "__main__":
    main()
