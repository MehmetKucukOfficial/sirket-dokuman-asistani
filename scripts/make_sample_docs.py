"""Demo için kurgusal 'Örnek Teknoloji A.Ş.' dokümanlarını PDF olarak üretir."""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

OUT = Path(__file__).resolve().parent.parent / "data" / "docs"

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
]

DOCS = {
    "insan_kaynaklari_politikasi.pdf": [
        ("İnsan Kaynakları Politikası", [
            "Bu doküman Örnek Teknoloji A.Ş. çalışanlarının izin, çalışma saatleri ve yan "
            "haklarına ilişkin kuralları tanımlar. Kurgusal bir demo dokümanıdır.",
            "<b>1. Çalışma Saatleri.</b> Standart mesai hafta içi 09:00–18:00 arasındadır. "
            "Çekirdek çalışma saatleri 10:00–16:00 olup bu aralıkta çalışanların ulaşılabilir "
            "olması beklenir.",
            "<b>2. Hibrit Çalışma.</b> Çalışanlar haftada en fazla 3 gün uzaktan çalışabilir. "
            "Salı ve perşembe günleri tüm ekipler için ofis günüdür.",
        ]),
        ("İzinler", [
            "<b>3. Yıllık İzin.</b> 1–5 yıl kıdemi olan çalışanlar yılda 14 iş günü, 5–15 yıl "
            "arası kıdemi olanlar 20 iş günü, 15 yıldan fazla kıdemi olanlar 26 iş günü yıllık "
            "ücretli izin hakkına sahiptir. İzin talepleri en az 2 hafta önceden İK portalı "
            "üzerinden yapılmalıdır.",
            "<b>4. Mazeret İzinleri.</b> Evlilik için 3 gün, babalık izni olarak 10 gün, "
            "birinci derece yakının vefatında 3 gün ücretli mazeret izni verilir.",
            "<b>5. Hastalık İzni.</b> 2 günü aşan hastalık izinlerinde doktor raporu İK'ya "
            "en geç 3 iş günü içinde iletilmelidir.",
        ]),
    ],
    "masraf_ve_seyahat_proseduru.pdf": [
        ("Masraf ve Seyahat Prosedürü", [
            "<b>1. Kapsam.</b> Bu prosedür iş seyahatleri ve şirket adına yapılan harcamaların "
            "onay ve geri ödeme sürecini düzenler.",
            "<b>2. Onay Limitleri.</b> 2.500 TL'ye kadar olan harcamalar doğrudan yöneticinin "
            "onayıyla yapılabilir. 2.500 TL ile 20.000 TL arası harcamalar için departman "
            "direktörü onayı, 20.000 TL üzeri harcamalar için Finans Direktörü (CFO) onayı "
            "gerekir.",
            "<b>3. Günlük Harcırah.</b> Yurt içi seyahatlerde günlük yemek harcırahı 1.200 TL, "
            "yurt dışı seyahatlerde 75 Euro'dur. Konaklama için yurt içinde gecelik üst limit "
            "4.000 TL'dir.",
        ]),
        ("Geri Ödeme", [
            "<b>4. Masraf Beyanı.</b> Harcamalar, fiş veya faturaları ile birlikte harcama "
            "tarihinden itibaren en geç 30 gün içinde masraf sistemine girilmelidir. 30 günü "
            "geçen beyanlar geri ödenmez.",
            "<b>5. Ödeme Zamanı.</b> Onaylanan masraflar her ayın 15'inde ve son iş gününde "
            "maaş hesabına yatırılır.",
            "<b>6. Uçuşlar.</b> 4 saatin altındaki uçuşlarda ekonomi sınıfı kullanılır. "
            "Biletler seyahat acentesi üzerinden en az 7 gün önceden alınmalıdır.",
        ]),
    ],
    "bilgi_guvenligi_politikasi.pdf": [
        ("Bilgi Güvenliği Politikası", [
            "<b>1. Parolalar.</b> Parolalar en az 12 karakter olmalı; büyük harf, küçük harf, "
            "rakam ve özel karakter içermelidir. Parolalar 90 günde bir değiştirilir ve son 5 "
            "parola tekrar kullanılamaz.",
            "<b>2. Çok Faktörlü Doğrulama.</b> E-posta, VPN ve tüm bulut servislerinde çok "
            "faktörlü doğrulama (MFA) zorunludur.",
            "<b>3. Cihazlar.</b> Şirket verisi yalnızca şirket tarafından yönetilen ve disk "
            "şifrelemesi açık cihazlarda tutulabilir. Kişisel USB bellek kullanımı yasaktır.",
            "<b>4. Olay Bildirimi.</b> Şüpheli e-posta veya güvenlik olayları en geç 1 saat "
            "içinde guvenlik@ornek-teknoloji.example adresine bildirilmelidir.",
            "<b>5. Veri Sınıflandırma.</b> Veriler Genel, Dahili, Gizli ve Çok Gizli olarak "
            "dört sınıfa ayrılır. Gizli ve Çok Gizli veriler şirket dışına yalnızca şifreli "
            "olarak gönderilebilir.",
        ]),
    ],
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    font = next((f for f in FONT_CANDIDATES if Path(f).exists()), None)
    if font:
        pdfmetrics.registerFont(TTFont("TR", font))
        for s in ("Title", "Heading2", "BodyText"):
            styles[s].fontName = "TR"

    for name, sections in DOCS.items():
        story = []
        for i, (title, paragraphs) in enumerate(sections):
            if i:
                story.append(PageBreak())
            story.append(Paragraph(title, styles["Title"] if i == 0 else styles["Heading2"]))
            story.append(Spacer(1, 12))
            for para in paragraphs:
                story.append(Paragraph(para, styles["BodyText"]))
                story.append(Spacer(1, 8))
        SimpleDocTemplate(str(OUT / name), pagesize=A4).build(story)
        print("Oluşturuldu:", OUT / name)


if __name__ == "__main__":
    main()
