import search_api


def test_package_is_importable_and_versioned():
    assert search_api.__version__ == "0.3.0"
