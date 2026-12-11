"""Spike 2026-12-11: rank toy wealth/KYC docs per query for several fastembed models.

Run: uv run --with fastembed python scripts/spikes/embedding_models.py BAAI/bge-small-en-v1.5
"""
import sys, numpy as np
from fastembed import TextEmbedding
from spike_docs import docs
qs = ["address proof", "proof of residence", "identity document", "income verification", "estate planning"]
for m in sys.argv[1:]:
    e = TextEmbedding(m)
    D = np.array(list(e.passage_embed(list(docs.values())))); Q = np.array(list(e.query_embed(qs)))
    D/=np.linalg.norm(D,axis=1,keepdims=True); Q/=np.linalg.norm(Q,axis=1,keepdims=True)
    print(f"== {m}")
    for q,row in zip(qs, Q@D.T):
        r = sorted(zip(row, docs), reverse=True)
        print(f"  {q:20s} " + "  ".join(f"{k}:{s:.2f}" for s,k in r[:4]))
