"""Captures d'écran format téléphone de PMU Tracker (390 x 844, x3), pour le README et le mode d'emploi.

Lecture seule (navigateur sans service worker, aucun réglage enregistré). Prérequis, hors de l'appli :
  pip install playwright pillow      (utilise le Chrome installé : aucun navigateur à télécharger)
  appli lancée en local :  python -m uvicorn web.server:app --port 8512
Usage :
  python outils/captures_ecran/capture.py brut outils/captures_ecran/plan.json
  python outils/captures_ecran/cadre.py brut docs/captures      (cadre de téléphone + bannière)
plan.json : [nom, [actions]] ; actions : tab, click (sélecteur), text, scroll, scrolltext, wait, js."""
import sys, os, json
from playwright.sync_api import sync_playwright

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
URL = "http://localhost:8512/"

# (nom, liste d'actions) ; action = ("tab", nom) | ("click", sélecteur css ou texte) | ("scroll", sélecteur ou px) | ("wait", ms)
PLAN = json.loads(open(sys.argv[2], encoding="utf-8").read()) if len(sys.argv) > 2 else [
    ["1_courses", [["tab", "Courses"]]],
    ["2_ticket", [["tab", "Ticket"]]],
    ["3_bilan", [["tab", "Bilan"]]],
    ["4_sauvegarde", [["tab", "Sauvegarde"]]],
    ["5_sante", [["tab", "Santé"]]],
]

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True,
                        has_touch=True, locale="fr-FR", timezone_id="Europe/Paris", service_workers="block",
                        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
                                   "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1")
    pg = ctx.new_page()
    pg.goto(URL, wait_until="networkidle")
    pg.wait_for_timeout(1500)
    for nom, actions in PLAN:
        for a in actions:
            if a[0] == "tab":
                pg.get_by_role("tab", name=a[1]).click()
                pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(1200)
                pg.evaluate("window.scrollTo(0,0)")
            elif a[0] == "click":
                loc = pg.locator(a[1]).first if a[1][0] in ".#[" or " " not in a[1] and a[1][0] in "abcdefghijklmnopqrstuvwxyz" else pg.get_by_text(a[1]).first
                loc.click()
                pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(1200)
            elif a[0] == "text":
                pg.get_by_text(a[1], exact=False).first.click()
                pg.wait_for_load_state("networkidle"); pg.wait_for_timeout(1200)
            elif a[0] == "scroll":
                if isinstance(a[1], int):
                    pg.evaluate(f"window.scrollTo(0,{a[1]})")
                else:
                    pg.evaluate("s => { const e = document.querySelector(s); const y = e.getBoundingClientRect().top + window.scrollY - 70; window.scrollTo(0, y); }", a[1])
                pg.wait_for_timeout(500)
            elif a[0] == "scrolltext":
                pg.evaluate("t => { const e = [...document.querySelectorAll('main *')].find(x => x.children.length < 3 && x.textContent.includes(t)); const y = e.getBoundingClientRect().top + window.scrollY - 70; window.scrollTo(0, y); }", a[1])
                pg.wait_for_timeout(500)
            elif a[0] == "wait":
                pg.wait_for_timeout(a[1])
            elif a[0] == "js":
                pg.evaluate(a[1]); pg.wait_for_timeout(600)
        try:
            pg.wait_for_function("!document.querySelector('.spinner')", timeout=90000)
        except Exception:
            print("spinner encore là", nom)
        pg.wait_for_timeout(800)
        pg.screenshot(path=os.path.join(OUT, nom + ".png"), full_page=nom.endswith("_full"))
        print("ok", nom)
    b.close()
