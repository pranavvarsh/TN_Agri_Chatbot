"""Rank and merge results from independently switchable sources."""

import math, re
from collections import Counter


def retrieve(query, vec=True, lex=True, kg=True, k=5, w=0.55):
    import vector_db as db


    lookup = dict(zip(db.ids, db.metadata))
    channels = {}
    warnings = []
    size = max(12, 3 * k)
    if vec:
        try:
            channels["ChromaDB"] = [
                (r["id"], r["similarity"], None)
                for r in db.search_schemes(query, len(db.ids))
            ]
        except Exception as exc:
            warnings.append(
                f"ChromaDB unavailable ({type(exc).__name__}). Try Rebuild index."
            )
    if lex:
        try:
            scores = bm25(query, db.documents)
            channels["BM25"] = sorted(
                [(i, s, None) for i, s in zip(db.ids, scores) if s > 0],
                key=lambda x: -x[1],
            )
        except Exception as exc:
            warnings.append(
                f"BM25 unavailable ({type(exc).__name__}). Check schemes.md."
            )
    if kg:
        try:
            from graph_retrieval import search_graph
            hits = []
            for row in search_graph(query, limit=size):
                uid = row["id"]
                if uid not in lookup or any(
                    lookup[uid][key] != row[key]
                    for key in ("content", "scheme", "scope", "category")
                ):
                    raise ValueError("Graph snapshot mismatch")
                hits.append((uid, row["score"], row["relationship"]))
            channels["Neo4j"] = hits
        except ValueError:
            warnings.append(
                "Neo4j data mismatch. Rebuild from the same Markdown snapshot."
            )
        except Exception as exc:
            warnings.append(
                f"Neo4j unavailable ({type(exc).__name__}). Check Aura and credentials."
            )
    pool = {}
    both = "BM25" in channels and "ChromaDB" in channels
    for name, items in channels.items():
        weight = {"BM25": 1 - w, "ChromaDB": w}.get(name, 1) if both else 1
        for rank, (uid, score, rel) in enumerate(items[:size], 1):
            item = pool.setdefault(uid, dict(lookup[uid], id=uid, rrf=0.0, scores={}))
            item["rrf"] += weight / (60 + rank)
            item["scores"][name] = float(score)
            if rel:
                item["relationship"] = rel
    return sorted(pool.values(), key=lambda r: -r["rrf"])[:k], warnings, list(channels)


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def bm25(query, docs):
    bags = [Counter(tokens(d)) for d in docs]
    avg = sum(map(lambda b: sum(b.values()), bags)) / len(bags)
    scores = [0.0] * len(bags)
    for word in set(tokens(query)):
        df = sum(word in b for b in bags)
        idf = math.log(1 + (len(bags) - df + 0.5) / (df + 0.5))
        for i, b in enumerate(bags):
            n = b[word]
            if n:
                scores[i] += (
                    idf * n * 2.5 / (n + 1.5 * (0.25 + 0.75 * sum(b.values()) / avg))
                )
    return scores


if __name__ == "__main__":
    rows, notes, channels = retrieve("NFSM transplanter subsidy")
    print("Active:", channels)
    for note in notes:
        print(note)
    for r in rows:
        print(r["id"], r["content"], r["scores"], r["rrf"])
