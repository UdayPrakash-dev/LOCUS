from io import BytesIO

from src.services.storage import save_upload


def test_file_is_saved(tmp_path):
    path = save_upload(BytesIO(b"hello"), "pdf", tmp_path)

    assert path.read_bytes() == b"hello"
    assert path.suffix == ".pdf"


def test_same_file_twice_gets_two_names(tmp_path):
    path1 = save_upload(BytesIO(b"hello"), "pdf", tmp_path)
    path2 = save_upload(BytesIO(b"hello"), "pdf", tmp_path)
    # pytest automatically creates the tmp_path
    assert path1 != path2
