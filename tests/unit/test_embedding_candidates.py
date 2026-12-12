"""`make eval-embeddings` runs the candidates the pinned fastembed lists and says why it skips the
rest. Metadata only: `list_supported_models()` reads a static table and downloads nothing."""

from fastembed import TextEmbedding

from evals.embeddings.candidates import (
    BASELINE,
    CANDIDATES,
    Candidate,
    SupportedModel,
    plan,
    supported_models,
)

VERSION = "0.9.1"


def _model(name: str, size_gb: float = 0.1, dim: int = 384) -> SupportedModel:
    return SupportedModel(
        model=name,
        dim=dim,
        size_gb=size_gb,
        license="mit",
        hf=f"hf/{name}",
        model_file="model.onnx",
    )


def test_the_production_model_is_the_baseline_and_runs_first_without_a_prefix():
    listing = supported_models(TextEmbedding.list_supported_models())

    runs = plan(listing, version=VERSION).runs

    assert runs[0].candidate == BASELINE
    assert (BASELINE.model, BASELINE.query_prefix, BASELINE.passage_prefix) == (
        "BAAI/bge-small-en-v1.5",
        "",
        "",
    )
    assert runs[0].spec.dim == 384


def test_every_model_the_pinned_fastembed_lists_is_run_or_skipped_with_a_reason():
    # A fastembed upgrade that lists a new model fails here until someone classifies it.
    listing = supported_models(TextEmbedding.list_supported_models())

    result = plan(listing, version=VERSION)

    ran = {run.candidate.model for run in result.runs}
    skipped = {item.model: item.reason for item in result.skipped}
    assert {model.model for model in listing} <= ran | set(skipped)
    assert not [model for model, reason in skipped.items() if reason == "not classified"]
    assert "BAAI/bge-m3" in skipped  # asked for, but not in this fastembed


def test_models_use_their_documented_prefixes():
    by_label = {candidate.label: candidate for candidate in CANDIDATES}

    e5 = by_label["intfloat/multilingual-e5-large"]
    nomic = by_label["nomic-ai/nomic-embed-text-v1.5"]
    assert (e5.query_prefix, e5.passage_prefix) == ("query: ", "passage: ")
    assert (nomic.query_prefix, nomic.passage_prefix) == ("search_query: ", "search_document: ")


def test_a_candidate_the_installed_fastembed_does_not_list_is_skipped_not_run():
    listing = [_model("BAAI/bge-small-en-v1.5")]
    wanted = Candidate(model="acme/gone", family="english")

    result = plan(listing, version=VERSION, candidates=(BASELINE, wanted))

    assert [run.candidate for run in result.runs] == [BASELINE]
    assert result.skipped[0].model == "acme/gone"
    assert "not in fastembed 0.9.1" in result.skipped[0].reason


def test_a_listed_model_without_a_recorded_reason_is_skipped_by_size_or_flagged():
    listing = [_model("BAAI/bge-small-en-v1.5"), _model("big/one", 1.5), _model("new/one")]

    result = plan(listing, version=VERSION, candidates=(BASELINE,), reasons={})

    reasons = {item.model: item.reason for item in result.skipped}
    assert reasons["big/one"] == "above the 0.6 GB base-size cap of this run (1.5 GB)"
    assert reasons["new/one"] == "not classified"


def test_a_custom_registration_runs_with_its_own_metadata():
    custom = next(candidate for candidate in CANDIDATES if candidate.custom is not None)

    result = plan([_model("BAAI/bge-small-en-v1.5")], version=VERSION, candidates=(custom,))

    assert custom.custom is not None
    assert (result.runs[0].spec.hf, result.runs[0].spec.dim) == (custom.custom.hf, 384)


def test_only_restricts_the_run_to_the_named_labels():
    listing = supported_models(TextEmbedding.list_supported_models())

    result = plan(listing, version=VERSION, only={"sentence-transformers/all-MiniLM-L6-v2"})

    assert [run.candidate.label for run in result.runs] == [
        "sentence-transformers/all-MiniLM-L6-v2"
    ]
    assert any(item.reason == "not selected by --models" for item in result.skipped)
