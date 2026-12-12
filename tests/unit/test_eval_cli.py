"""`python -m search_api.evals`: failures that stop the eval before it touches a database get a
labelled message and exit code 1 (the database paths run in tests/db/test_eval_cli.py)."""

import pytest

from search_api.evals.__main__ import main


def test_an_unusable_dataset_fails_with_a_labelled_message(tmp_path, capsys):
    code = main(["--database-url", "postgresql://unused", "--dataset", str(tmp_path / "no.json")])

    assert code == 1
    assert capsys.readouterr().err.startswith("eval failed: dataset not found:")


def test_the_database_url_is_required_so_the_dev_database_is_never_used_by_accident(capsys):
    with pytest.raises(SystemExit) as exit_:
        main([])

    assert exit_.value.code == 2
    assert "--database-url" in capsys.readouterr().err


def test_tag_eval_requires_a_key_before_database_or_network_access(monkeypatch, capsys):
    monkeypatch.setenv("SEARCH_API_GROQ_API_KEY", "")
    code = main(["--database-url", "postgresql://unused", "--with-tags"])
    assert code == 1
    assert "eval failed: --with-tags requires SEARCH_API_GROQ_API_KEY" in capsys.readouterr().err


def test_invalid_tag_eval_configuration_fails_without_exposing_values(monkeypatch, capsys):
    monkeypatch.setenv("SEARCH_API_GROQ_API_KEY", "bad token")
    code = main(["--database-url", "postgresql://unused", "--with-tags"])
    assert code == 1
    error = capsys.readouterr().err
    assert "eval failed: invalid configuration" in error
    assert "bad token" not in error
