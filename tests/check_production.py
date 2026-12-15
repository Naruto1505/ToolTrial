"""Playwright checks for an isolated loopback Compose deployment with empty history."""

import argparse
import json
import os
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def check(page, origin, mobile, screenshots, restore_only):
    errors, api, fonts = [], [], set()
    size = "mobile" if mobile else "desktop"
    target = "challenge" if mobile else "standard"
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def intercept(route):
        url = route.request.url
        if not url.startswith(origin + "/"):
            errors.append("External request")
            return route.abort()
        if url.startswith(origin + "/api/"):
            api.append((route.request.method, url.removeprefix(origin)))
        route.continue_()

    def response(res):
        if res.status >= 400:
            errors.append((res.status, res.url))
        if res.request.resource_type == "font" and res.ok:
            fonts.add(res.url)

    page.route("**/*", intercept)
    page.on("response", response)

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def sidebar(name):
        if mobile:
            button("Toggle sidebar").click()
        button(name).click()

    def connect():
        sidebar("Session mode")
        button("Connected mode").click()

    def export():
        expect(button("Export JSON")).to_be_enabled()
        with page.expect_download() as dl:
            button("Export JSON").click()
        return json.loads(dl.value.path().read_bytes())

    def layout(name):
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        if screenshots:
            page.screenshot(path=screenshots / f"{size}-{name}.png",
                            animations="disabled", full_page=True)

    def restore():
        sidebar("Experiments")
        connect()
        entry = page.locator(".under button").filter(has_text=target + " ·").first
        entry.click()
        data = export()
        assert data["suite"] == target and data["source"] == "FastAPI"
        assert data["comparison"]["b"]["correct"] == (31 if mobile else 72)
        return data["savedComparison"]

    page.goto(origin + "/app/")
    expect(page.get_by_role("heading", name="Overview")).to_be_visible()
    if restore_only:
        saved = restore()
        assert not errors, errors
        print(size, "restored", saved["id"])
        return

    suite = page.get_by_label("Test suite", exact=True).first
    candidate = page.get_by_label("Candidate", exact=True)
    chart = page.locator(".barRow")
    expect(chart).to_have_count(6)
    layout("overview")
    assert len(fonts) >= 2, fonts
    assert not page.locator('script[src*="@vite"]').count()
    initial = export()
    assert initial["source"] == "Browser" and initial["comparison"]["b"]["correct"] == 72
    suite.select_option("challenge")
    challenge = export()
    assert challenge["comparison"]["b"]["correct"] == 31
    suite.select_option("standard")
    assert not api, api

    connect()
    expect(page.locator(".sessionNotice")).to_contain_text("FastAPI · PostgreSQL")
    for name, scores, browser in [
        ("standard", [38, 61, 50, 20, 39, 72], initial),
        ("challenge", [9, 15, 14, 7, 13, 31], challenge),
    ]:
        suite.select_option(name)
        for method, correct in zip(
            ["search", "base", "ml", "qwen", "few", "gpt-oss-120b"], scores, strict=True
        ):
            candidate.select_option(method)
            data = export()
            assert data["source"] == "FastAPI" and data["suite"] == name
            assert data["comparison"]["b"]["correct"] == correct
        # Selecting the baseline swaps the two methods. Restore the default pair.
        page.get_by_label("Baseline", exact=True).select_option("ml")
        data = export()
        assert data["comparison"] == browser["comparison"]
        assert data["recordedGPT"] == browser["recordedGPT"]
        expect(chart).to_have_count(6)
        expect(page.locator(".performance")).to_contain_text(
            "36,657" if name == "standard" else "16,350"
        )
        layout(name)
        if name == "standard":
            button("Switch theme").click()
            expect(page.locator("html")).to_have_class(re.compile("light"))

    sidebar("Evaluations")
    page.get_by_role("searchbox").fill("negation-05")
    page.get_by_role("button", name=re.compile("negation-05")).click()
    for word in ("Incorrect read", "get_address", "track_order"):
        expect(page.get_by_role("dialog")).to_contain_text(word)
    layout("case")
    button("Close").click()
    sidebar("Playground")
    prompt = "Where is my refund?"
    with page.expect_response(
        lambda r: r.url.endswith("/api/predict") and r.request.post_data_json["prompt"] == prompt
    ):
        page.get_by_label("Support request", exact=True).fill(prompt)
    assert export()["proposal"] == "check_refund"
    layout("playground")
    sidebar("Experiments")
    suite.select_option(target)
    save = button("Save comparison")
    expect(save).to_be_enabled()
    save.evaluate("el => { el.click(); el.click(); }")
    expect(page.locator(".under button").filter(has_text=target + " ·")).to_have_count(1)
    expect(page.locator("#toast")).to_be_empty()
    saved = export()["savedComparison"]
    assert api.count(("POST", "/api/comparisons")) == 1
    layout("saved")
    page.reload()
    assert restore() == saved
    assert not errors, errors

    # Fail one compatibility check without stopping any service.
    page.reload()
    page.route("**/api/capabilities", lambda route: route.abort(), times=1)
    connect()
    expect(button("Retry connection")).to_be_visible()
    expect(button("Export JSON")).to_be_disabled()
    button("Use browser mode").click()
    assert export()["source"] == "Browser"
    assert not errors, errors
    print(size, target, "saved and restored", saved["id"], len(fonts), "fonts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int)
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--restore-only", action="store_true")
    args = parser.parse_args()
    origin = f"http://127.0.0.1:{args.port}"
    expect.set_options(timeout=20000)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
        print("Chromium", browser.version)
        for width, height in [(1440, 1000), (390, 844)]:
            page = browser.new_page(viewport={"width": width, "height": height})
            if not args.restore_only:
                history = page.request.get(origin + "/api/comparisons").json()
                if len(history) != int(width == 390):
                    raise RuntimeError("Use a fresh disposable Compose project")
            check(page, origin, width == 390, args.screenshots, args.restore_only)
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
