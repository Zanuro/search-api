"""Which embedding models `make eval-embeddings` runs, with which prefixes, and why it skips the
rest of what the pinned fastembed lists (`TextEmbedding.list_supported_models()`)."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Family = Literal["english", "multilingual"]

# The BGE / Arctic instruction for short queries against passages (model cards).
BGE_QUERY = "Represent this sentence for searching relevant passages: "
# Larger downloads are skipped to keep a run practical (the owner capped it at about base size).
BASE_SIZE_CAP_GB = 0.6
UNCLASSIFIED = "not classified"
NOT_SELECTED = "not selected by --models"


class CustomSource(BaseModel):
    """A model fastembed does not list, registered for this eval only (`add_custom_model`)."""

    model_config = ConfigDict(frozen=True)

    hf: str
    model_file: str
    dim: int
    license: str
    size_gb: float


class Candidate(BaseModel):
    model_config = ConfigDict(frozen=True)

    model: str
    family: Family
    variant: str = ""
    query_prefix: str = ""
    passage_prefix: str = ""
    custom: CustomSource | None = None

    @property
    def label(self) -> str:
        return f"{self.model} ({self.variant})" if self.variant else self.model


class SupportedModel(BaseModel):
    """One model of the pinned fastembed's list: what the report needs from it."""

    model: str
    dim: int
    size_gb: float
    license: str
    hf: str
    model_file: str


class PlannedRun(BaseModel):
    candidate: Candidate
    spec: SupportedModel


class Skipped(BaseModel):
    model: str
    reason: str


class Plan(BaseModel):
    runs: list[PlannedRun]
    skipped: list[Skipped]


def _e5_small(hf: str, model_file: str, size_gb: float, variant: str) -> Candidate:
    return Candidate(
        model=hf,
        family="multilingual",
        variant=variant,
        query_prefix="query: ",
        passage_prefix="passage: ",
        custom=CustomSource(hf=hf, model_file=model_file, dim=384, license="mit", size_gb=size_gb),
    )


BASELINE = Candidate(model="BAAI/bge-small-en-v1.5", family="english", variant="production")

CANDIDATES: tuple[Candidate, ...] = (
    BASELINE,
    Candidate(
        model="BAAI/bge-small-en-v1.5",
        family="english",
        variant="query instruction",
        query_prefix=BGE_QUERY,
    ),
    Candidate(model="BAAI/bge-base-en-v1.5", family="english", query_prefix=BGE_QUERY),
    Candidate(
        model="snowflake/snowflake-arctic-embed-xs", family="english", query_prefix=BGE_QUERY
    ),
    Candidate(model="snowflake/snowflake-arctic-embed-s", family="english", query_prefix=BGE_QUERY),
    Candidate(model="snowflake/snowflake-arctic-embed-m", family="english", query_prefix=BGE_QUERY),
    Candidate(
        model="snowflake/snowflake-arctic-embed-m-long", family="english", query_prefix=BGE_QUERY
    ),
    Candidate(model="sentence-transformers/all-MiniLM-L6-v2", family="english"),
    Candidate(
        model="nomic-ai/nomic-embed-text-v1.5",
        family="english",
        query_prefix="search_query: ",
        passage_prefix="search_document: ",
    ),
    Candidate(
        model="nomic-ai/nomic-embed-text-v1.5-Q",
        family="english",
        query_prefix="search_query: ",
        passage_prefix="search_document: ",
    ),
    Candidate(model="jinaai/jina-embeddings-v2-small-en", family="english"),
    Candidate(model="jinaai/jina-embeddings-v2-base-en", family="english"),
    Candidate(model="thenlper/gte-base", family="english"),
    Candidate(model="ibm-granite/granite-embedding-small-english-r2", family="english"),
    Candidate(model="minishlab/potion-retrieval-32M", family="english"),
    Candidate(model="minishlab/potion-base-8M", family="english"),
    Candidate(
        model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", family="multilingual"
    ),
    Candidate(model="minishlab/potion-multilingual-128M", family="multilingual"),
    _e5_small("intfloat/multilingual-e5-small", "onnx/model.onnx", 0.47, "custom, fp32"),
    _e5_small("Xenova/multilingual-e5-small", "onnx/model_quantized.onnx", 0.118, "custom, int8"),
    Candidate(
        model="intfloat/multilingual-e5-large",
        family="multilingual",
        query_prefix="query: ",
        passage_prefix="passage: ",
    ),
)

_STELLA = "query-side only: documents need stella-en-400M-v5-doc (1.75 GB)"
_SUPERSEDED = "superseded by the v1.5 model of the same family, which runs"
# Why each listed model that is not a candidate is skipped (size alone needs no entry).
SKIP_REASONS: Mapping[str, str] = {
    "BAAI/bge-small-en": _SUPERSEDED,
    "BAAI/bge-base-en": _SUPERSEDED,
    "nomic-ai/nomic-embed-text-v1": _SUPERSEDED,
    "BAAI/bge-small-zh-v1.5": "Chinese only",
    "jinaai/jina-embeddings-v2-base-zh": "Chinese-English only",
    "jinaai/jina-embeddings-v2-base-de": "German-English only",
    "jinaai/jina-embeddings-v2-base-es": "Spanish-English only",
    "jinaai/jina-embeddings-v2-base-code": "code search model",
    "jinaai/jina-clip-v1": "text tower of an image-text model",
    "Qdrant/clip-ViT-B-32-text": "text tower of an image-text model (77 tokens)",
    "google/siglip2-base-patch16-224": "text tower of an image-text model (64 tokens)",
    "Qdrant/constella-zero": _STELLA,
    "Qdrant/constella-nano": _STELLA,
    "Qdrant/stella-en-400M-v5-doc-onnx": "document side only, 1.75 GB",
    "jinaai/jina-embeddings-v3": "non-commercial licence (cc-by-nc-4.0), 2.29 GB",
    "google/embeddinggemma-300m": "Gemma licence terms, 1.24 GB",
}
# Asked for by the task, missing from the pinned fastembed: listed as skipped when absent.
REQUESTED: tuple[str, ...] = ("BAAI/bge-m3",)


def supported_models(listing: Iterable[Mapping[str, object]]) -> list[SupportedModel]:
    """`TextEmbedding.list_supported_models()` entries as typed rows."""
    return [
        SupportedModel.model_validate(
            {
                "model": entry["model"],
                "dim": entry["dim"],
                "size_gb": entry["size_in_GB"],
                "license": entry.get("license") or "unknown",
                "hf": _Sources.model_validate(entry["sources"]).hf,
                "model_file": entry["model_file"],
            }
        )
        for entry in listing
    ]


class _Sources(BaseModel):
    hf: str = Field(default="")


def plan(
    listing: Sequence[SupportedModel],
    *,
    version: str,
    only: Collection[str] = (),
    candidates: Sequence[Candidate] = CANDIDATES,
    reasons: Mapping[str, str] = SKIP_REASONS,
) -> Plan:
    """The candidates to run, in order, and every other model with the reason it does not run."""
    listed = {model.model: model for model in listing}
    runs: list[PlannedRun] = []
    skipped: list[Skipped] = []
    for candidate in candidates:
        spec = _spec(candidate) if candidate.custom else listed.get(candidate.model)
        if only and candidate.label not in only and candidate.model not in only:
            skipped.append(Skipped(model=candidate.label, reason=NOT_SELECTED))
        elif spec is None:
            skipped.append(Skipped(model=candidate.label, reason=_unlisted(version)))
        else:
            runs.append(PlannedRun(candidate=candidate, spec=spec))
    chosen = {candidate.model for candidate in candidates}
    skipped += [
        Skipped(model=model.model, reason=_reason(model, reasons))
        for model in listing
        if model.model not in chosen
    ]
    skipped += [
        Skipped(model=model, reason=_unlisted(version))
        for model in REQUESTED
        if model not in listed
    ]
    return Plan(runs=runs, skipped=skipped)


def _spec(candidate: Candidate) -> SupportedModel | None:
    source = candidate.custom
    if source is None:
        return None
    return SupportedModel(
        model=candidate.model,
        dim=source.dim,
        size_gb=source.size_gb,
        license=source.license,
        hf=source.hf,
        model_file=source.model_file,
    )


def _reason(model: SupportedModel, reasons: Mapping[str, str]) -> str:
    if model.model in reasons:
        return reasons[model.model]
    if model.size_gb > BASE_SIZE_CAP_GB:
        return f"above the {BASE_SIZE_CAP_GB} GB base-size cap of this run ({model.size_gb} GB)"
    return UNCLASSIFIED


def _unlisted(version: str) -> str:
    return f"not in fastembed {version} list_supported_models()"
