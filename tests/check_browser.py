"""Optional test. Install Playwright and its Chromium runtime first."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from tooltrial.runs import replay
from tooltrial.service import lab, render


def verify():
    engine = lab()
    with TemporaryDirectory() as temp, sync_playwright() as pw:
        path = Path(temp) / "demo.html"
        path.write_text(render(engine), encoding="utf8")
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
        errors = []
        for width in (390, 1250):
            page = browser.new_page(
                viewport={"width": width, "height": 900}, offline=True
            )
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(path.as_uri())
            assert page.evaluate("document.body.scrollWidth") == width
            assert page.evaluate("current.rows") == engine.evaluate()["rows"]
            assert page.evaluate("search.rows") == engine.evaluate("search")["rows"]
            page.locator("#threshold").press("Home")
            page.select_option("#filter", "wrong")
            assert page.locator("#rows tr").count() == 5
            page.locator("#rows button").first.click()
            assert page.input_value("#prompt") == engine.cases[12].prompt
            page.locator("#prompt").fill("Where is my refund?")
            assert page.locator("#results code").last.inner_text() == "check_refund"
            page.locator("#reset").click()
            with page.expect_download() as saving:
                page.locator("#download").click()
            data = json.loads(saving.value.path().read_text(encoding="utf8"))
            assert data["rows"] == engine.evaluate()["rows"]
            for suite in ("standard", "challenge"):
                page.select_option("#suite", suite)
                for router in ("qwen", "qwen-few"):
                    page.select_option("#source", router)
                    assert (
                        page.evaluate("current.rows")
                        == replay(lab(suite), router)["rows"]
                    )
                    assert page.evaluate("document.body.scrollWidth") == width
                page.select_option("#source", "ml")
                assert page.evaluate("current.rows") == lab(suite).evaluate()["rows"]
            page.locator("#reset").click()
            print(f"Offline interface and export passed at {width}px")
        expected = [
            [r["calls"] for r in engine.evaluate("ml", i / 100)["rows"]]
            for i in range(22, 101)
        ]
        actual = page.evaluate(
            "Array.from({length:79},(_,i)=>run('ml',(i+22)/100).rows.map(r=>r.calls))"
        )
        assert actual == expected
        print("All 5,688 threshold/case decisions matched")
        browser.close()
        assert not errors, errors


if __name__ == "__main__":
    verify()
