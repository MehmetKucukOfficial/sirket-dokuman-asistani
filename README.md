# 📄 Şirket Doküman Asistanı — Yerel RAG

![tests](https://github.com/MehmetKucukOfficial/sirket-dokuman-asistani/actions/workflows/tests.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Ollama](https://img.shields.io/badge/LLM-Ollama-black)
![Chroma](https://img.shields.io/badge/VectorDB-Chroma-orange)

Şirket içi PDF dokümanlarına (İK politikası, masraf prosedürü, güvenlik politikası…) ve **kurumsal SQL veritabanına** doğal dilde soru sorabileceğiniz, cevaplarını **kaynak dosya, sayfa numarası ve SQL sorgusuyla** veren **çoklu ajanlı (multi-agent) bir RAG** asistanı.

Her şey **tamamen yerelde / kapalı devre** çalışır: veri dışarı çıkmaz, API anahtarı gerekmez.

> **Soru:** Satış ekibinin kalan yıllık izinleri ne kadar?
> **Ajanlar:** Yönlendirici → *doküman + veritabanı* · SQL ajanı kıdem ve kullanılan izinleri çeker · Doküman ajanı izin politikasını bulur
> **Cevap:** Ahmet Yılmaz 5, Ayşe Demir 8, Mehmet Çelik 10 gün. [insan_kaynaklari_politikasi.pdf, s. 2] [Veritabanı]

> **Soru:** Yıllık izin kaç gün?
> **Cevap:** 1–5 yıl kıdemi olanlar 14, 5–15 yıl arası 20, 15 yıldan fazla olanlar 26 iş günü yıllık izin hakkına sahiptir. [insan_kaynaklari_politikasi.pdf, s. 2]

## Mimari

```mermaid
flowchart TB
    Q[Kullanıcı sorusu] --> R{Yönlendirici ajan<br/>docs / sql / both}
    R -->|docs| D
    R -->|sql| S
    R -->|both| D & S

    subgraph D[Doküman ajanı · RAG]
        D1[Arama ifadesi<br/>+ soru embedding] --> D2[(Chroma<br/>kosinüs benzerliği)]
        D2 --> D3[Eşik filtresi]
    end

    subgraph S[SQL ajanı]
        S1[Şema + soru → SELECT] --> S2[Güvenlik doğrulaması<br/>tek komut, yalnızca SELECT]
        S2 --> S3[(SQLite<br/>salt-okunur bağlantı)]
        S3 -->|hata| S1
    end

    D --> M[Birleştirici ajan<br/>kural + kayıt → hesap]
    S --> M
    M --> A[Kaynaklı cevap<br/>dosya, sayfa · Veritabanı]

    subgraph İndeksleme
        P[PDF'ler] --> P1[pypdf · temizleme] --> P2[Örtüşen parçalar] --> P3[Ollama embedding] --> D2
    end
```

| Ajan | Görevi |
|---|---|
| **Yönlendirici** | Sorunun politika mı (doküman), kayıt mı (SQL), yoksa ikisinin birleşimi mi olduğuna karar verir; doküman araması için kişi adlarından arındırılmış bir arama ifadesi üretir. |
| **Doküman ajanı** | Chroma'da anlamsal arama yapar, benzerlik eşiğinin altındaki parçaları eler. |
| **SQL ajanı** | Şemayı okuyup SELECT sorgusu yazar; sorgu doğrulanır ve salt-okunur bağlantıda çalışır. Hata alırsa hatayı görüp sorguyu bir kez düzeltir (self-correction). |
| **Birleştirici** | Kural ve kayıtları birleştirip hesaplar; her bilgiye `[dosya, s. X]` veya `[Veritabanı]` atfı ekler. |

## Ekran görüntüleri

> **Not:** Aşağıdakiler **temsili görsellerdir.** Arayüz, kaynak bulma (retrieval) ve SQL sorgusunun veritabanında çalıştırılması gerçek uygulamadan alınmıştır; LLM çıktıları (yönlendirme kararı, SQL metni ve cevaplar) ise dokümanlardaki bilgilere göre örnek olarak yazılmıştır. Gerçek model çıktısıyla yeniden üretmek için aşağıdaki betiği kullanın.

**Çoklu ajan: doküman + veritabanı birlikte**

![Çoklu ajan sorusu](docs/screenshots/soru_coklu_ajan.png)

| Kaynak göstererek cevap | Kural uygulama | Dokümanda olmayan bilgi |
|---|---|---|
| ![Yıllık izin sorusu](docs/screenshots/soru_izin.png) | ![Onay limiti sorusu](docs/screenshots/soru_masraf.png) | ![Dokümanda olmayan soru](docs/screenshots/soru_kapsam_disi.png) |

Uygulama çalışırken görselleri gerçek model çıktısıyla yeniden üretmek için:

```bash
pip install playwright && playwright install chromium
python scripts/take_screenshots.py   # docs/screenshots/ altına kaydeder
```

## Özellikler

- **Çoklu ajan mimarisi:** Yönlendirici, doküman (RAG), SQL ve birleştirici ajanlar; arayüzde her ajanın ne yaptığı (karar, SQL sorgusu, sonuç tablosu, kaynaklar) şeffaf biçimde gösterilir.
- **Güvenli Text-to-SQL:** Yalnızca tek bir SELECT; DROP/DELETE/PRAGMA/ATTACH vb. engellenir, veritabanına salt-okunur (`mode=ro`) bağlanılır, satır sayısı sınırlanır. Doğrulayıcı bir şeyi kaçırsa bile veri değiştirilemez.
- **Kapalı devre / veri gizliliği:** LLM, embedding, vektör DB ve SQL tamamen yerelde; hiçbir veri internete çıkmaz (KVKK ve izole ağ senaryolarına uygun yaklaşım).
- **Kaynak gösterme:** Her cevap `[dosya, s. sayfa]` formatında atıf yapar; arayüzde kullanılan parçalar ve benzerlik skorları görülür.
- **Halüsinasyon koruması:** Sistem promptu modeli yalnızca bağlama dayanmaya zorlar; benzerlik eşiğinin altındaki sorularda LLM hiç çağrılmaz, "Bu bilgi dokümanlarda yer almıyor." döner.
- **Akıllı parçalama:** Parçalar paragraf → cümle → kelime sınırından kesilir, bağlam kaybını önlemek için örtüşür.
- **Tekrar indekslemeye güvenli:** İçerik-hash tabanlı ID + `upsert`; değişen dosyanın eski parçaları silinir.
- **İki arayüz:** Streamlit sohbet ekranı (PDF yükleme dahil) ve terminal CLI.
- **Model bağımsız:** Embedder/LLM `Protocol` arayüzleri arkasında; Ollama yerine başka bir sağlayıcı kolayca takılır.
- **Testler + CI:** Ollama gerektirmeyen sahte embedder/LLM ile 43 birim/entegrasyon testi (SQL güvenliği, self-correction, yönlendirme, orkestrasyon dahil), GitHub Actions'ta otomatik çalışır.

## Kurulum

```bash
# 1) Ollama'yı kurun: https://ollama.com/download  ve modelleri indirin
ollama pull llama3.1:8b
ollama pull nomic-embed-text

# 2) Python ortamı
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Kullanım

```bash
# Dokümanları indeksle (data/docs içinde 3 örnek PDF hazır)
python ingest.py

# Örnek veritabanı hazır (data/sirket.db); yeniden üretmek için:
python scripts/make_sample_db.py

# Terminalden soru sor
python ask.py "Satış ekibinin kalan yıllık izinleri ne kadar?"

# Web arayüzü
streamlit run app.py
```

Kendi dokümanlarınız için PDF'leri `data/docs/` klasörüne koyup `python ingest.py --reset` çalıştırın veya Streamlit arayüzünden yükleyin.

Daha hafif bir model için: `LLM_MODEL=qwen2.5:3b streamlit run app.py`. Tüm ayarlar için `.env.example` dosyasına bakın.

## Örnek sorular (demo dokümanları)

| Soru | Kaynak |
|---|---|
| 5 yıllık bir çalışan kaç gün yıllık izin alır? | İK Politikası, s. 2 |
| 15.000 TL'lik bir harcamayı kim onaylar? | Masraf Prosedürü, s. 1 |
| Yurt dışı günlük harcırah ne kadar? | Masraf Prosedürü, s. 1 |
| Parola politikası nedir? | Bilgi Güvenliği, s. 1 |
| Haftada kaç gün evden çalışabilirim? | İK Politikası, s. 1 |
| Satış ekibinin kalan yıllık izinleri ne kadar? | İK Politikası + Veritabanı |
| Onay bekleyen masrafları kim onaylamalı? | Masraf Prosedürü + Veritabanı |
| En çok masraf yapan 3 çalışan kim? | Veritabanı |
| Yazılım departmanında kaç kişi çalışıyor? | Veritabanı |

> Demo PDF'leri ve veritabanı kurgusal "Örnek Teknoloji A.Ş." için `scripts/` altındaki betiklerle üretilmiştir. SQLite yerine MSSQL/PostgreSQL gibi kurumsal veritabanlarına geçmek için yalnızca `SQLAgent._connect` değiştirilir.

## Proje yapısı

```
├── rag/
│   ├── config.py     # Ortam değişkenli ayarlar
│   ├── loader.py     # PDF okuma, temizleme, chunking
│   ├── llm.py        # Ollama embedding + chat istemcileri
│   ├── store.py      # Chroma vektör veritabanı katmanı
│   ├── pipeline.py   # Retrieval → prompt → üretim
│   └── agents/
│       ├── router.py        # Yönlendirici ajan
│       ├── sql_agent.py     # Text-to-SQL + güvenlik doğrulaması
│       └── orchestrator.py  # Ajan akışı + birleştirici
├── ingest.py         # İndeksleme CLI
├── ask.py            # Soru-cevap CLI
├── app.py            # Streamlit arayüzü
├── scripts/
│   ├── make_sample_docs.py   # demo PDF üretici
│   ├── make_sample_db.py     # demo SQLite veritabanı
│   └── take_screenshots.py   # README ekran görüntüleri
├── data/docs/        # Örnek PDF'ler
├── data/sirket.db    # Örnek veritabanı (çalışanlar, departmanlar, masraflar)
└── tests/            # pytest (Ollama gerektirmez)
```

## Testler

```bash
pytest -q
```

## Yol haritası

- [x] Çoklu ajan mimarisi ve güvenli Text-to-SQL
- [ ] Fine-tuning: kurum dokümanlarıyla LoRA ince ayarı
- [ ] Hibrit arama (BM25 + vektör) ve cross-encoder ile yeniden sıralama
- [ ] Sohbet geçmişini dikkate alan soru yeniden yazma
- [ ] RAGAS ile otomatik kalite ölçümü
- [ ] FastAPI ile REST endpoint ve Docker Compose

---

**Teknolojiler:** Python · Ollama · ChromaDB · SQL (SQLite) · Multi-Agent · Text-to-SQL · pypdf · Streamlit · pytest · GitHub Actions
