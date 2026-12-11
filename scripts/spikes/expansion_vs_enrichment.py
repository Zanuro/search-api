"""Spike 2026-12-11: query expansion (concept map) vs ingest enrichment, bge-small, vectors only.

Run: uv run --with fastembed python scripts/spikes/expansion_vs_enrichment.py
"""
import numpy as np
from fastembed import TextEmbedding
from spike_docs import docs
e = TextEmbedding("BAAI/bge-small-en-v1.5")
def run(label, D_texts, qs):
    D=np.array(list(e.passage_embed(D_texts))); Q=np.array(list(e.query_embed(qs)))
    D/=np.linalg.norm(D,axis=1,keepdims=True); Q/=np.linalg.norm(Q,axis=1,keepdims=True)
    print("==",label)
    for q,row in zip(qs,Q@D.T):
        r=sorted(zip(row,docs),reverse=True); print(f"  {q[:40]:40s} "+"  ".join(f"{k}:{s:.2f}" for s,k in r[:4]))
base=list(docs.values())
run("A: query expansion (concept map)", base, ["address proof utility bill bank statement lease agreement council tax", "proof of residence utility bill bank statement lease agreement"])
enrich={"utility":"Document type: utility bill. Useful as: proof of address, KYC.","utility2":"Document type: utility bill. Useful as: proof of address, KYC.","bank":"Document type: bank statement. Useful as: proof of address, proof of income, KYC.","passport":"Document type: passport. Useful as: proof of identity, KYC.","lease":"Document type: lease agreement. Useful as: proof of address.","tax":"Document type: tax return. Useful as: proof of income.","portfolio":"Document type: portfolio review.","kyc":"Document type: KYC questionnaire. Useful as: risk profile.","meeting":"Document type: meeting notes."}
run("B: LLM-style enrichment at ingest", [enrich[k]+" "+v for k,v in docs.items()], ["address proof","proof of residence","identity document","income verification"])
