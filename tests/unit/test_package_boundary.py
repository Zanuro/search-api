"""The runtime package ships only the API. Evaluation tooling lives beside its data in `evals/`."""

import ast
import importlib.util
from pathlib import Path

import search_api

RUNTIME = Path(search_api.__file__).parent


def test_runtime_package_has_no_eval_tooling():
    # The runtime image and the Vercel bundle copy `src/search_api` whole.
    assert importlib.util.find_spec("search_api.evals") is None
    assert not (RUNTIME / "evals").exists()


def test_eval_tooling_lives_beside_its_golden_dataset():
    golden = importlib.util.find_spec("evals.golden")
    assert golden is not None, "the eval harness must be importable as the top-level `evals`"
    package = Path(str(golden.origin)).parent
    assert package == Path("evals").resolve()
    assert (package / "datasets" / "search_golden.json").is_file()


def test_runtime_never_imports_eval_tooling():
    # A runtime import of `evals` would crash the image, which does not contain it.
    importers = []
    for path in sorted(RUNTIME.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            if any(name == "evals" or name.startswith("evals.") for name in names):
                importers.append(path.relative_to(RUNTIME).as_posix())
    assert importers == []
