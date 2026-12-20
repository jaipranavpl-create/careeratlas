"""
Semantic similarity engine.

  * Sentence-BERT (default all-MiniLM-L6-v2) when ENABLE_SBERT=true and the package is installed
  * TF-IDF cosine otherwise (no model download, ~0 MB RAM; used on small hosts)

Embeddings are cached:
  * in memory (LRU, keyed by sha1(model + text))
  * optionally on disk (EMBED_CACHE_DIR, one .npy per text) so job embeddings survive restarts

Raw cosine values are not comparable across engines (MiniLM cosine for related texts sits
around 0.3-0.7, TF-IDF around 0.0-0.3), so each engine has a calibration that maps its
raw value to a 0..1 "semantic fit" used by the scorer. The raw value is also reported.
"""
from __future__ import annotations

import hashlib
import logging
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Optional

from ..config import EMBED_CACHE_DIR, ENABLE_SBERT, SBERT_MODEL

log = logging.getLogger("careeratlas.semantic")

_MODEL = None
_MODEL_CHECKED = False
_LOCK = threading.Lock()
_MEM: "OrderedDict[str, object]" = OrderedDict()
_MEM_MAX = 5000
STATS = {"hits": 0, "diskHits": 0, "misses": 0}

# (low, high): raw cosine at or below low -> 0, at or above high -> 1
CALIBRATION = {
    "sbert": (0.15, 0.70),
    "tfidf": (0.0, 0.55),
}


def get_model():
    global _MODEL, _MODEL_CHECKED
    if _MODEL_CHECKED:
        return _MODEL
    with _LOCK:
        if _MODEL_CHECKED:
            return _MODEL
        if ENABLE_SBERT:
            try:
                from sentence_transformers import SentenceTransformer  # type: ignore

                _MODEL = SentenceTransformer(SBERT_MODEL)
                log.info("Sentence-BERT model loaded: %s", SBERT_MODEL)
            except Exception as exc:  # missing package, no network for first download, low RAM...
                log.warning("Sentence-BERT unavailable (%s); falling back to TF-IDF", type(exc).__name__)
                _MODEL = None
        _MODEL_CHECKED = True
    return _MODEL


def engine_name() -> str:
    return f"sbert:{SBERT_MODEL}" if get_model() is not None else "tfidf-cosine"


def _key(text: str) -> str:
    # cache key only, not a security use
    return hashlib.sha1((SBERT_MODEL + "\x00" + text).encode("utf-8"), usedforsecurity=False).hexdigest()


def _disk_path(key: str) -> Optional[Path]:
    if not EMBED_CACHE_DIR:
        return None
    p = Path(EMBED_CACHE_DIR)
    p.mkdir(parents=True, exist_ok=True)
    return p / f"{key}.npy"


def embed(texts: list[str]):
    """Return an (n, d) array of L2-normalised embeddings, using the caches."""
    import numpy as np

    model = get_model()
    if model is None:
        raise RuntimeError("Sentence-BERT is not enabled")
    out: list = [None] * len(texts)
    todo: list[int] = []
    for i, t in enumerate(texts):
        k = _key(t)
        v = _MEM.get(k)
        if v is not None:
            _MEM.move_to_end(k)
            out[i] = v
            STATS["hits"] += 1
            continue
        dp = _disk_path(k)
        if dp is not None and dp.exists():
            try:
                v = np.load(dp)
                out[i] = v
                _remember(k, v)
                STATS["diskHits"] += 1
                continue
            except Exception:
                pass
        todo.append(i)
    if todo:
        STATS["misses"] += len(todo)
        vecs = model.encode([texts[i] for i in todo], normalize_embeddings=True, batch_size=64, show_progress_bar=False)
        for i, v in zip(todo, vecs):
            k = _key(texts[i])
            out[i] = v
            _remember(k, v)
            dp = _disk_path(k)
            if dp is not None:
                try:
                    np.save(dp, v)
                except Exception:
                    pass
    return np.vstack(out)


def _remember(k: str, v) -> None:
    _MEM[k] = v
    _MEM.move_to_end(k)
    while len(_MEM) > _MEM_MAX:
        _MEM.popitem(last=False)


def calibrate(raw: float, engine: str) -> float:
    lo, hi = CALIBRATION["sbert" if engine.startswith("sbert") else "tfidf"]
    if hi <= lo:
        return 0.0
    return float(max(0.0, min(1.0, (raw - lo) / (hi - lo))))


def similarities(query: str, docs: list[str], force_engine: Optional[str] = None) -> tuple[list[float], str]:
    """Raw cosine similarity of query vs each doc, and the engine used.
    force_engine ('sbert' | 'tfidf') is for evaluation/comparison only."""
    if not docs:
        return [], "none"
    q = (query or "").strip()
    if not q:
        return [0.0] * len(docs), "empty"

    use_sbert = force_engine != "tfidf" and get_model() is not None
    if force_engine == "sbert" and get_model() is None:
        raise RuntimeError("SBERT requested but not available")
    if use_sbert:
        try:
            import numpy as np

            m = embed([q] + list(docs))
            sims = m[1:] @ m[0]
            return [float(max(0.0, min(1.0, s))) for s in np.asarray(sims).tolist()], f"sbert:{SBERT_MODEL}"
        except Exception as exc:
            log.warning("SBERT similarity failed (%s); using TF-IDF", type(exc).__name__)

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", min_df=1)
        matrix = vectorizer.fit_transform([q] + list(docs))
        sims = cosine_similarity(matrix[0:1], matrix[1:])[0]
        return [float(max(0.0, min(1.0, s))) for s in sims], "tfidf-cosine"
    except Exception:
        return [0.0] * len(docs), "fallback"


def cache_stats() -> dict:
    return {**STATS, "memoryEntries": len(_MEM), "diskCache": bool(EMBED_CACHE_DIR)}
