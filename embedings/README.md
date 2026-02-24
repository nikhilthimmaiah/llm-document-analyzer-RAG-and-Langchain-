Embeddings are generated using sentence-transformers at runtime
and persisted internally in ChromaDB.
No standalone embedding files are stored.

sources = []
    file_counts = {}   # track chunks per PDF
    MAX_CHUNKS_PER_FILE = 2   # industry-safe default

    for doc, score in results:
     file = doc.metadata.get("source")
     page = doc.metadata.get("page") + 1

     file_counts[file] = file_counts.get(file, 0)

     if file_counts[file] < MAX_CHUNKS_PER_FILE:
        sources.append({
            "file": file,
            "page": page,
            "score": round(score, 4)
        })
        file_counts[file] += 1




    sources={}
    MAX_SOURCES = 3   # show at most 3 PDFs

    for doc, score in results:
      file = doc.metadata.get("source")
      page = doc.metadata.get("page") + 1

      if file not in sources:
        sources[file] = {
            "file": file,
            "pages": set(),
            "best_score": score
        }

      sources[file]["pages"].add(page)
      sources[file]["best_score"] = min(sources[file]["best_score"], score)
# Convert to UI-friendly list
    sources = sorted(
    sources.values(),
    key=lambda x: x["best_score"]
    )[:MAX_SOURCES]

    sources = [
    {
        "file": s["file"],
        "page": min(s["pages"]),   # representative page
        "score": round(s["best_score"], 4)
    }
    for s in sources
    ]



    '''seen = set()
    sources = []

    for doc, score in results:
      key = (doc.metadata.get("source"), doc.metadata.get("page"))

      if key not in seen:
        seen.add(key)
        sources.append({
            "file": doc.metadata.get("source"),
            "page": doc.metadata.get("page") + 1,
            "score": round(score, 4)
        })'''