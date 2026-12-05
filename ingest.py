"""PDF'leri okuyup Chroma'ya indeksler.

Kullanım:
    python ingest.py                 # data/docs içindeki tüm PDF'ler
    python ingest.py --dir yol/ --reset
"""
import argparse
import time

from rag.config import settings
from rag.llm import OllamaEmbedder
from rag.loader import load_directory
from rag.store import VectorStore


def main() -> None:
    p = argparse.ArgumentParser(description="PDF dokümanlarını vektör veritabanına indeksle")
    p.add_argument("--dir", default=settings.docs_dir, help="PDF klasörü")
    p.add_argument("--reset", action="store_true", help="Koleksiyonu sıfırla")
    args = p.parse_args()

    store = VectorStore(OllamaEmbedder(), settings.chroma_dir, settings.collection)
    if args.reset:
        store.reset()

    t0 = time.time()
    chunks = load_directory(args.dir, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        print(f"'{args.dir}' içinde PDF bulunamadı.")
        return
    for source in {c.source for c in chunks}:
        store.delete_source(source)  # değişmiş dosyaların eski parçalarını temizle
    store.add(chunks)
    print(f"{len({c.source for c in chunks})} dosya, {len(chunks)} parça indekslendi "
          f"({time.time() - t0:.1f} sn). Toplam: {store.count()} parça.")


if __name__ == "__main__":
    main()
