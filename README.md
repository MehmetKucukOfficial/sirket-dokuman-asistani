# 📄 Şirket Doküman Asistanı — Yerel RAG

![tests](https://github.com/MehmetKucukOfficial/sirket-dokuman-asistani/actions/workflows/tests.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Ollama](https://img.shields.io/badge/LLM-Ollama-black)
![Chroma](https://img.shields.io/badge/VectorDB-Chroma-orange)

Şirket içi PDF dokümanlarına (İK politikası, masraf prosedürü, güvenlik politikası…) **doğal dilde soru sorabileceğiniz**, cevaplarını **kaynak dosya ve sayfa numarasıyla** veren bir **Retrieval-Augmented Generation (RAG)** asistanı.

Her şey **tamamen yerelde** çalışır: veri dışarı çıkmaz, API anahtarı gerekmez.

> **Soru:** Yıllık izin kaç gün?
> **Cevap:** 1–5 yıl kıdemi olanlar 14, 5–15 yıl arası 20, 15 yıldan fazla olanlar 26 iş günü yıllık izin hakkına sahiptir. [insan_kaynaklari_politikasi.pdf, s. 2]

## Mimari

```mermaid
flowchart LR
    subgraph İndeksleme
        A[PDF'ler] --> B[pypdf ile metin çıkarma<br/>+ temizleme]
        B --> C[Örtüşen parçalara bölme<br/>800 karakter / 150 overlap]
        C --> D[Ollama embedding<br/>nomic-embed-text]
        D --> E[(Chroma<br/>kosinüs benzerliği)]
    end
    subgraph Sorgulama
        Q[Kullanıcı sorusu] --> QE[Soru embedding]
        QE --> E
        E -->|top-k parça + skor| F[Eşik filtresi]
        F --> G[Prompt: sistem kuralları<br/>+ bağlam + soru]
        G --> H[Ollama LLM<br/>llama3.1 / qwen2.5]
        H --> I[Kaynaklı cevap<br/>streaming]
    end
```

## Ekran görüntüleri

> **Not:** Aşağıdakiler **temsili görsellerdir.** Arayüz ve kaynak bulma (retrieval) adımı gerçek uygulamadan alınmıştır; cevap metinleri ise dokümanlardaki bilgilere göre örnek olarak yazılmıştır. Gerçek model çıktısıyla yeniden üretmek için aşağıdaki betiği kullanın.

| Kaynak göstererek cevap | Hesaplama gerektiren soru | Dokümanda olmayan bilgi |
|---|---|---|
| ![Yıllık izin sorusu](docs/screenshots/soru_izin.png) | ![Onay limiti sorusu](docs/screenshots/soru_masraf.png) | ![Dokümanda olmayan soru](docs/screenshots/soru_kapsam_disi.png) |

Uygulama çalışırken görselleri gerçek model çıktısıyla yeniden üretmek için:

```bash
pip install playwright && playwright install chromium
python scripts/take_screenshots.py   # docs/screenshots/ altına kaydeder
```

## Özellikler

- **Kaynak gösterme:** Her cevap `[dosya, s. sayfa]` formatında atıf yapar; arayüzde kullanılan parçalar ve benzerlik skorları görülür.
- **Halüsinasyon koruması:** Sistem promptu modeli yalnızca bağlama dayanmaya zorlar; benzerlik eşiğinin altındaki sorularda LLM hiç çağrılmaz, "Bu bilgi dokümanlarda yer almıyor." döner.
- **Akıllı parçalama:** Parçalar paragraf → cümle → kelime sınırından kesilir, bağlam kaybını önlemek için örtüşür.
- **Tekrar indekslemeye güvenli:** İçerik-hash tabanlı ID + `upsert`; değişen dosyanın eski parçaları silinir.
- **İki arayüz:** Streamlit sohbet ekranı (PDF yükleme dahil) ve terminal CLI.
- **Model bağımsız:** Embedder/LLM `Protocol` arayüzleri arkasında; Ollama yerine başka bir sağlayıcı kolayca takılır.
- **Testler + CI:** Ollama gerektirmeyen sahte embedder/LLM ile 16 birim/entegrasyon testi, GitHub Actions'ta otomatik çalışır.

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

# Terminalden soru sor
python ask.py "Masraflar kaç gün içinde beyan edilmeli?"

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

> Demo PDF'leri kurgusal "Örnek Teknoloji A.Ş." için `scripts/make_sample_docs.py` ile üretilmiştir.

## Proje yapısı

```
├── rag/
│   ├── config.py     # Ortam değişkenli ayarlar
│   ├── loader.py     # PDF okuma, temizleme, chunking
│   ├── llm.py        # Ollama embedding + chat istemcileri
│   ├── store.py      # Chroma vektör veritabanı katmanı
│   └── pipeline.py   # Retrieval → prompt → üretim
├── ingest.py         # İndeksleme CLI
├── ask.py            # Soru-cevap CLI
├── app.py            # Streamlit arayüzü
├── scripts/
│   ├── make_sample_docs.py   # demo PDF üretici
│   └── take_screenshots.py   # README ekran görüntüleri
├── data/docs/        # Örnek PDF'ler
└── tests/            # pytest (Ollama gerektirmez)
```

## Testler

```bash
pytest -q
```

## Yol haritası

- [ ] Hibrit arama (BM25 + vektör) ve cross-encoder ile yeniden sıralama
- [ ] Sohbet geçmişini dikkate alan soru yeniden yazma
- [ ] RAGAS ile otomatik kalite ölçümü
- [ ] FastAPI ile REST endpoint ve Docker Compose

---

**Teknolojiler:** Python · Ollama · ChromaDB · pypdf · Streamlit · pytest · GitHub Actions
