"""Çalışan Streamlit uygulamasının ekran görüntülerini alır (README için).

Önce uygulamayı başka bir terminalde başlatın:
    python ingest.py && streamlit run app.py

Sonra:
    pip install playwright && playwright install chromium
    python scripts/take_screenshots.py
"""
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

import os
PLACEHOLDER = "Dokümanlar veya şirket verileri hakkında bir soru sorun..."
OUT = Path(os.getenv("SHOT_DIR") or Path(__file__).resolve().parent.parent / "docs" / "screenshots")
QUESTIONS = [
    ("soru_coklu_ajan.png", "Satış ekibinin kalan yıllık izinleri ne kadar?"),
    ("soru_izin.png", "5 yıllık bir çalışan kaç gün yıllık izin alır?"),
    ("soru_masraf.png", "15.000 TL'lik bir harcamayı kim onaylar?"),
    ("soru_kapsam_disi.png", "Şirketin 2025 cirosu ne kadar?"),
]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8501")
    p.add_argument("--timeout", type=int, default=180, help="Cevap başına saniye")
    p.add_argument("--badge", default="", help="Görselin köşesine yazılacak etiket (ör. 'Temsili görsel')")
    args = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 1400, "height": 1300}, device_scale_factor=2)
        for filename, question in QUESTIONS:
            page.goto(args.url)
            page.get_by_placeholder(PLACEHOLDER).wait_for()
            box = page.get_by_placeholder(PLACEHOLDER)
            box.fill(question)
            box.press("Enter")
            # Asistan mesajı metinle dolsun ve uygulama "çalışıyor" durumundan çıksın
            page.wait_for_function(
                """() => {
                    const msgs = document.querySelectorAll('[data-testid="stChatMessage"]');
                    if (msgs.length < 2) return false;
                    const txt = msgs[msgs.length - 1].innerText.trim();
                    const running = [...document.querySelectorAll('button')]
                        .some(b => b.innerText.trim() === 'Stop');
                    return txt.length > 0 && !running;
                }""",
                timeout=args.timeout * 1000)
            page.wait_for_timeout(1000)
            expander = page.locator('[data-testid="stExpander"] summary').last
            if expander.count() and expander.is_visible():
                expander.click()
                page.wait_for_timeout(500)
            if args.badge:
                page.evaluate("""(t) => {
                    const b = document.createElement('div');
                    b.textContent = t;
                    Object.assign(b.style, {position: 'fixed', right: '24px', top: '64px',
                        zIndex: 99999, padding: '6px 12px', borderRadius: '999px',
                        background: 'rgba(79,70,229,.10)', color: '#4F46E5',
                        border: '1px solid rgba(79,70,229,.35)', font: '600 13px sans-serif'});
                    document.body.appendChild(b);
                }""", args.badge)
            page.screenshot(path=str(OUT / filename), full_page=True)
            print("Kaydedildi:", OUT / filename)
        browser.close()


if __name__ == "__main__":
    main()
