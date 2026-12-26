import secrets

from scripts import secret_scan


def test_scanner_rejects_private_files_and_filled_example_without_logging_values(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(secret_scan, "PROJECT_ROOT", tmp_path)
    example = tmp_path / ".env.example"
    example.write_text("WORKSPACE_PASSWORD=\nADMIN_API_KEY=\n", encoding="utf8")
    assert secret_scan.scan_repo() == 0
    private = secrets.token_hex(32)
    example.write_text("WORKSPACE_PASSWORD=" + private, encoding="utf8")
    (tmp_path / ".env.production").write_text("API_KEY=" + private, encoding="utf8")
    assert secret_scan.scan_repo() == 1
    report = capsys.readouterr().out
    assert "NONEMPTY_EXAMPLE_SECRET" in report
    assert "PRIVATE_FILE" in report
    assert private not in report
