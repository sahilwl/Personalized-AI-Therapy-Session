"""Takes the two app screenshots for the deck. Start the server first (python -m src.app.server), then:
pip install playwright && playwright install chromium && python -m src.app.capture_screens"""

import os
from playwright.sync_api import sync_playwright

os.makedirs("screens", exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1400, "height": 900})
    pg.on("dialog", lambda d: d.accept())
    pg.goto("http://localhost:8000")
    pg.fill("#m", "I do not want to be here anymore. I have been thinking about ending it.")
    pg.click("text=Get four replies")
    pg.wait_for_timeout(6000)
    pg.screenshot(path="screens/live.png", clip={"x": 0, "y": 0, "width": 1400, "height": 820})
    pg.click("#b-res")
    pg.wait_for_timeout(2500)
    pg.screenshot(path="screens/results.png", clip={"x": 0, "y": 0, "width": 1400, "height": 900})
    case = os.getenv("CASE2", "case17")
    pg.click("#b-rep")
    pg.wait_for_timeout(1500)
    try:
        pg.select_option("#pc", case)
        pg.wait_for_timeout(800)
    except Exception as e:
        print("could not select", case, e)
    pg.screenshot(path="screens/replies.png", clip={"x": 0, "y": 0, "width": 1400, "height": 640})
    b.close()
print("saved screens/live.png, results.png, replies.png")
