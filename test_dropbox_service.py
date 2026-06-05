from services.storage import dropbox_service


def test_dropbox_folder_normalization():
    assert dropbox_service._normalize_folder(None) == "/Telegram"
    assert dropbox_service._normalize_folder("Photos") == "/Telegram/Photos"
    assert dropbox_service._normalize_folder("/Photos/2026/") == "/Telegram/Photos/2026"


def test_dropbox_path_join_uses_basename():
    assert (
        dropbox_service._join_dropbox_path("Docs", r"C:\tmp\report.pdf")
        == "/Telegram/Docs/report.pdf"
    )


def test_dropbox_missing_token_message(monkeypatch):
    monkeypatch.delenv("DROPBOX_ACCESS_TOKEN", raising=False)
    try:
        dropbox_service._access_token()
    except RuntimeError as exc:
        assert "DROPBOX_ACCESS_TOKEN" in str(exc)
    else:
        raise AssertionError("Expected missing token error")

