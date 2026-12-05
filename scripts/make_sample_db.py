"""Demo için kurgusal 'Örnek Teknoloji A.Ş.' SQLite veritabanını üretir."""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "data" / "sirket.db"

SCHEMA = """
CREATE TABLE departmanlar (
    id        INTEGER PRIMARY KEY,
    ad        TEXT NOT NULL,          -- Departman adı
    direktor  TEXT NOT NULL           -- Departman direktörünün adı soyadı
);
CREATE TABLE calisanlar (
    id                    INTEGER PRIMARY KEY,
    ad_soyad              TEXT NOT NULL,
    departman_id          INTEGER NOT NULL REFERENCES departmanlar(id),
    unvan                 TEXT NOT NULL,
    ise_giris_tarihi      DATE NOT NULL,     -- YYYY-AA-GG
    kullanilan_izin_2026  INTEGER NOT NULL   -- 2026 yılında kullanılan yıllık izin (iş günü)
);
CREATE TABLE masraflar (
    id           INTEGER PRIMARY KEY,
    calisan_id   INTEGER NOT NULL REFERENCES calisanlar(id),
    tarih        DATE NOT NULL,              -- YYYY-AA-GG
    kategori     TEXT NOT NULL,              -- Yemek, Konaklama, Ulaşım, Eğitim, Ekipman
    tutar_tl     REAL NOT NULL,
    aciklama     TEXT,
    onay_durumu  TEXT NOT NULL               -- Onaylandı, Beklemede, Reddedildi
);
"""

DEPARTMANLAR = [
    (1, "Satış", "Elif Arslan"),
    (2, "Yazılım", "Burak Şahin"),
    (3, "İnsan Kaynakları", "Zeynep Kaya"),
    (4, "Finans", "Murat Öztürk"),
]

CALISANLAR = [
    (1, "Ahmet Yılmaz", 1, "Satış Uzmanı", "2023-03-15", 9),
    (2, "Ayşe Demir", 1, "Kıdemli Satış Uzmanı", "2018-09-01", 12),
    (3, "Mehmet Çelik", 1, "Satış Müdürü", "2009-02-10", 16),
    (4, "Fatma Koç", 2, "Yazılım Geliştirici", "2022-06-20", 9),
    (5, "Can Aydın", 2, "Kıdemli Yazılım Geliştirici", "2019-11-04", 15),
    (6, "Selin Yıldız", 2, "Yapay Zeka Mühendisi", "2024-01-08", 4),
    (7, "Emre Doğan", 2, "Takım Lideri", "2010-05-17", 20),
    (8, "Deniz Aksoy", 3, "İK Uzmanı", "2021-04-12", 10),
    (9, "Gizem Polat", 3, "İşe Alım Uzmanı", "2025-02-03", 2),
    (10, "Oğuz Kurt", 4, "Muhasebe Uzmanı", "2020-08-24", 14),
    (11, "Merve Erdem", 4, "Finans Analisti", "2017-01-16", 8),
    (12, "Hakan Tekin", 4, "Bütçe Uzmanı", "2023-10-02", 11),
]

MASRAFLAR = [
    (1, 1, "2026-09-03", "Ulaşım", 1850.0, "Ankara müşteri ziyareti otobüs+taksi", "Onaylandı"),
    (2, 1, "2026-09-03", "Konaklama", 3600.0, "Ankara 1 gece otel", "Onaylandı"),
    (3, 1, "2026-10-21", "Yemek", 1100.0, "Müşteri öğle yemeği", "Onaylandı"),
    (4, 2, "2026-09-15", "Konaklama", 7800.0, "İzmir fuarı 2 gece", "Onaylandı"),
    (5, 2, "2026-09-15", "Ulaşım", 4200.0, "İzmir uçak bileti", "Onaylandı"),
    (6, 2, "2026-11-05", "Yemek", 2400.0, "Bayi toplantısı yemeği", "Beklemede"),
    (7, 3, "2026-10-01", "Eğitim", 18500.0, "Satış liderliği eğitimi", "Onaylandı"),
    (8, 3, "2026-11-18", "Konaklama", 24000.0, "Almanya fuarı 4 gece", "Beklemede"),
    (9, 4, "2026-08-12", "Ekipman", 2300.0, "Ergonomik klavye ve fare", "Onaylandı"),
    (10, 4, "2026-10-09", "Eğitim", 6500.0, "Kotlin sertifika programı", "Onaylandı"),
    (11, 5, "2026-09-25", "Ekipman", 14500.0, "Harici monitör x2", "Onaylandı"),
    (12, 5, "2026-11-12", "Konaklama", 5200.0, "İstanbul konferans 1 gece", "Reddedildi"),
    (13, 6, "2026-10-14", "Eğitim", 9800.0, "LLM uygulamaları eğitimi", "Onaylandı"),
    (14, 6, "2026-11-20", "Ekipman", 42000.0, "GPU iş istasyonu yükseltme", "Beklemede"),
    (15, 7, "2026-09-08", "Ulaşım", 3100.0, "Ankara proje toplantısı", "Onaylandı"),
    (16, 7, "2026-10-27", "Yemek", 950.0, "Ekip yemeği", "Onaylandı"),
    (17, 8, "2026-10-03", "Eğitim", 4500.0, "İK analitiği webinarı", "Onaylandı"),
    (18, 9, "2026-11-07", "Ulaşım", 780.0, "Kariyer fuarı ulaşım", "Beklemede"),
    (19, 10, "2026-09-30", "Ekipman", 1900.0, "Hesap makinesi ve ofis malzemesi", "Onaylandı"),
    (20, 11, "2026-10-16", "Konaklama", 3900.0, "Bursa denetim 1 gece", "Onaylandı"),
    (21, 11, "2026-10-16", "Yemek", 1250.0, "Bursa denetim yemek", "Onaylandı"),
    (22, 12, "2026-11-25", "Eğitim", 2200.0, "Excel ileri seviye kursu", "Beklemede"),
]


def main() -> None:
    DB.parent.mkdir(parents=True, exist_ok=True)
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO departmanlar VALUES (?,?,?)", DEPARTMANLAR)
    con.executemany("INSERT INTO calisanlar VALUES (?,?,?,?,?,?)", CALISANLAR)
    con.executemany("INSERT INTO masraflar VALUES (?,?,?,?,?,?,?)", MASRAFLAR)
    con.commit()
    con.close()
    print("Oluşturuldu:", DB)


if __name__ == "__main__":
    main()
