"""Model size counts the files the model loads. Two fastembed models can share one Hugging Face
snapshot (nomic v1.5 and its quantized -Q): the other variant's weights are not this model's."""

from pathlib import Path

from evals.embeddings.worker import model_bytes


def _snapshot(tmp_path: Path, files: dict[str, int]) -> Path:
    for name, size in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * size)
    return tmp_path


def test_only_the_models_own_weights_and_the_shared_tokenizer_files_count(tmp_path):
    snapshot = _snapshot(
        tmp_path,
        {
            "onnx/model.onnx": 500,
            "onnx/model_quantized.onnx": 130,
            "tokenizer.json": 7,
            "config.json": 3,
        },
    )

    assert model_bytes(snapshot, "onnx/model_quantized.onnx") == 140
    assert model_bytes(snapshot, "onnx/model.onnx") == 510


def test_external_weight_data_belongs_to_its_model_file(tmp_path):
    snapshot = _snapshot(tmp_path, {"model.onnx": 2, "model.onnx_data": 2000, "tokenizer.json": 5})

    assert model_bytes(snapshot, "model.onnx") == 2007
