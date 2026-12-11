from ufi.platform.locks import file_lock


def test_lock_is_exclusive_and_released(tmp_path):
    path = tmp_path / "x.lock"
    with file_lock(path) as first:
        assert first
        with file_lock(path, wait=False) as second:
            assert not second
    with file_lock(path, wait=False) as third:
        assert third
