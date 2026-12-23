"""Script de téléchargement : bascule entre domaines, pare-feu, téléchargement manuel assisté."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import httpx
import pytest

_SPEC = importlib.util.spec_from_file_location(
    "download_script", Path(__file__).resolve().parents[2] / "scripts" / "download.py"
)
download_script = importlib.util.module_from_spec(_SPEC)
# Inscrit avant exécution : les dataclasses du script cherchent leur module dans sys.modules
# (sinon AttributeError jusqu'à Python 3.13).
sys.modules[_SPEC.name] = download_script
_SPEC.loader.exec_module(download_script)

PDF = b"%PDF-1.7 ..."
REJECTED = (
    b"<html><head><title>Request Rejected</title></head><body>The requested URL was rejected. "
    b"Please consult with your administrator.<br><br>Your support ID is: 11610016686737522272"
    b"<br><br><a href='javascript:history.back();'>[Go Back]</a></body></html>"
)
BASE = "https://www.tunis-stockexchange.com/sites/default/files/societes"


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture
def manifest(tmp_path) -> Path:
    path = tmp_path / "documents.csv"
    path.write_text(
        "code,exercice,periode,base,url,fichier\n"
        f"bt,2024,annual,individuel,{BASE}/bt/a.pdf,a.pdf\n"
        f"SFBT,2024,annual,consolide,{BASE}/sfbt/b.pdf,b.pdf\n"
        f"SMD,2024,annual,individuel,{BASE}/smd/c.pdf,c.pdf\n",
        encoding="utf-8",
    )
    return path


@pytest.fixture
def no_sleep(monkeypatch) -> list[float]:
    pauses: list[float] = []
    monkeypatch.setattr(download_script.time, "sleep", pauses.append)
    return pauses


# --- fetch --------------------------------------------------------------------------


def test_falls_back_to_the_other_domain_when_the_first_one_times_out():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "www.bvmt.com.tn":
            raise httpx.ConnectTimeout("timed out", request=request)
        return httpx.Response(200, content=PDF)

    with _client(handler) as client:
        content, used = download_script.fetch_pdf(client, "https://www.bvmt.com.tn/sites/a.pdf")
    assert content.startswith(b"%PDF")
    assert used == "https://www.tunis-stockexchange.com/sites/a.pdf"


def test_reports_every_domain_when_all_fail():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"<html><title>Maintenance</title></html>")

    with _client(handler) as client, pytest.raises(RuntimeError) as exc:
        download_script.fetch_pdf(client, "https://www.tunis-stockexchange.com/sites/a.pdf")
    message = str(exc.value)
    assert "www.tunis-stockexchange.com" in message and "www.bvmt.com.tn" in message


def test_not_a_pdf_message_gives_status_content_type_and_title():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, headers={"Content-Type": "text/html"}, content=b"<title>Maintenance</title>")

    with _client(handler) as client, pytest.raises(download_script.FetchError) as exc:
        download_script.fetch_pdf(client, "https://example.org/a.pdf")
    assert str(exc.value) == "example.org : pas un PDF : HTTP 503, Content-Type text/html, page « Maintenance »"
    assert not exc.value.rejected


def test_firewall_rejection_is_recognised_with_its_support_id():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"Content-Type": "text/html; charset=utf-8"}, content=REJECTED)

    with _client(handler) as client, pytest.raises(download_script.FetchError) as exc:
        download_script.fetch_pdf(client, "https://example.org/a.pdf")
    message = str(exc.value)
    assert "HTTP 200" in message and "text/html; charset=utf-8" in message and "« Request Rejected »" in message
    assert "support ID 11610016686737522272" in message
    assert exc.value.rejected


def test_a_domain_that_timed_out_is_not_tried_again(manifest, tmp_path, no_sleep):
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        if request.url.host == "www.bvmt.com.tn":
            raise httpx.ConnectTimeout("timed out", request=request)
        return httpx.Response(404, headers={"Content-Type": "text/html"}, content=b"<title>Not found</title>")

    raw = tmp_path / "raw"
    with _client(handler) as client:
        report = download_script.download(manifest, raw, delay=1.5, client=client)
    assert calls.count("www.bvmt.com.tn") == 1
    assert calls.count("www.tunis-stockexchange.com") == 3
    assert len(report.missing) == 3 and not report.rejected
    assert no_sleep == [1.5, 1.5]  # une pause entre deux téléchargements, pas après le dernier


def test_after_a_firewall_rejection_the_site_is_left_alone(manifest, tmp_path, no_sleep, capsys):
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        return httpx.Response(200, headers={"Content-Type": "text/html"}, content=REJECTED)

    raw = tmp_path / "raw"
    with _client(handler) as client:
        report = download_script.download(manifest, raw, delay=1.5, client=client)
    assert calls == ["www.tunis-stockexchange.com", "www.bvmt.com.tn"]
    assert report.rejected and len(report.missing) == 3
    assert no_sleep == []  # aucune requête après la première ligne, donc aucune pause
    assert not (raw / "BT").exists()  # rien n'est écrit, pas même un dossier vide
    assert "ignoré (pare-feu du site" in capsys.readouterr().err


def test_downloads_missing_files_and_keeps_existing_ones(manifest, tmp_path, no_sleep):
    raw = tmp_path / "raw"
    (raw / "BT").mkdir(parents=True)
    (raw / "BT" / "a.pdf").write_bytes(PDF)
    (raw / "SFBT").mkdir()
    (raw / "SFBT" / "b.pdf").write_bytes(REJECTED)  # page d'erreur enregistrée lors d'un essai précédent
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return httpx.Response(200, headers={"Content-Type": "application/pdf"}, content=PDF)

    with _client(handler) as client:
        report = download_script.download(manifest, raw, delay=0.5, client=client)
    assert report.missing == []
    assert calls == ["/sites/default/files/societes/sfbt/b.pdf", "/sites/default/files/societes/smd/c.pdf"]
    assert (raw / "SFBT" / "b.pdf").read_bytes() == PDF and (raw / "SMD" / "c.pdf").read_bytes() == PDF
    assert no_sleep == [0.5]


def test_client_identifies_ledgerlens():
    with download_script.make_client() as client:
        assert client.headers["User-Agent"].startswith("LedgerLens/")


# --- open / import / check ----------------------------------------------------------


def test_open_launches_the_browser_for_missing_files_only(manifest, tmp_path, no_sleep):
    raw = tmp_path / "raw"
    (raw / "BT").mkdir(parents=True)
    (raw / "BT" / "a.pdf").write_bytes(PDF)
    opened: list[str] = []
    docs = download_script.read_manifest(manifest)
    download_script.open_missing(docs, raw, delay=3.0, opener=opened.append)
    assert opened == [f"{BASE}/sfbt/b.pdf", f"{BASE}/smd/c.pdf"]
    assert no_sleep == [3.0]


def test_import_copies_pdfs_found_by_name(manifest, tmp_path):
    downloads, raw = tmp_path / "Téléchargements", tmp_path / "raw"
    downloads.mkdir()
    (downloads / "a.pdf").write_bytes(PDF)
    (downloads / "B (1).pdf").write_bytes(PDF + b" v2")  # copie renommée par le navigateur
    (downloads / "c.pdf").write_bytes(REJECTED)  # page d'erreur enregistrée sous le nom du PDF
    (downloads / "autre.pdf").write_bytes(PDF)

    missing = download_script.import_downloads(download_script.read_manifest(manifest), raw, downloads)
    assert [d.name for d in missing] == ["c.pdf"]
    assert (raw / "BT" / "a.pdf").read_bytes() == PDF
    assert (raw / "SFBT" / "b.pdf").read_bytes() == PDF + b" v2"
    assert not (raw / "SMD" / "c.pdf").exists()
    assert (downloads / "a.pdf").exists()  # copié, pas déplacé


def test_import_prefers_the_most_recent_valid_copy(manifest, tmp_path):
    downloads, raw = tmp_path / "dl", tmp_path / "raw"
    downloads.mkdir()
    old, new = downloads / "a.pdf", downloads / "a (2).pdf"
    old.write_bytes(PDF + b" ancien")
    new.write_bytes(PDF + b" recent")
    os.utime(old, (1_000_000, 1_000_000))
    download_script.import_downloads(download_script.read_manifest(manifest)[:1], raw, downloads)
    assert (raw / "BT" / "a.pdf").read_bytes() == PDF + b" recent"


def test_check_reports_each_state_and_fails_when_something_is_missing(manifest, tmp_path, capsys):
    raw = tmp_path / "raw"
    (raw / "BT").mkdir(parents=True)
    (raw / "BT" / "a.pdf").write_bytes(PDF)
    (raw / "SFBT").mkdir()
    (raw / "SFBT" / "b.pdf").write_bytes(REJECTED)

    states = download_script.check(download_script.read_manifest(manifest), raw)
    assert [s for _, s in states] == ["présent", "invalide", "absent"]
    assert download_script.main(["check", str(manifest), "--raw-dir", str(raw)]) == 1
    assert "1 présent(s), 1 absent(s), 1 invalide(s)" in capsys.readouterr().out

    (raw / "SFBT" / "b.pdf").write_bytes(PDF)
    (raw / "SMD").mkdir()
    (raw / "SMD" / "c.pdf").write_bytes(PDF)
    assert download_script.main(["check", str(manifest), "--raw-dir", str(raw)]) == 0


def test_import_command_reads_the_given_folder(manifest, tmp_path):
    downloads, raw = tmp_path / "dl", tmp_path / "raw"
    downloads.mkdir()
    for name in ("a.pdf", "b.pdf", "c.pdf"):
        (downloads / name).write_bytes(PDF)
    args = ["import", str(manifest), "--raw-dir", str(raw), "--from", str(downloads)]
    assert download_script.main(args) == 0
    assert download_script.main(["import", str(manifest), "--from", str(tmp_path / "absent")]) == 2


def test_legacy_invocation_still_means_fetch():
    args = download_script.parse_args(["data/documents.csv", "--raw-dir", "x"])
    assert args.command == "fetch" and args.manifest == Path("data/documents.csv") and args.raw_dir == Path("x")
    assert download_script.parse_args([]).command == "fetch"
    assert download_script.parse_args(["import"]).source is None


def test_downloads_dir_is_a_path():
    assert isinstance(download_script.downloads_dir(), Path)


# --- ledgerlens extract -------------------------------------------------------------


def test_extract_on_a_missing_file_prints_a_clear_message(monkeypatch, tmp_path, capsys):
    from ledgerlens.interfaces import cli

    monkeypatch.setattr(cli, "build_container", lambda settings: object())
    missing = tmp_path / "BT" / "a.pdf"
    assert cli.main(["extract", str(missing)]) == 1
    err = capsys.readouterr().err
    assert f"fichier introuvable : {missing}" in err
    assert "python scripts/download.py fetch" in err and "Traceback" not in err

    html = tmp_path / "page.pdf"
    html.write_bytes(REJECTED)
    assert cli.main(["extract", str(html)]) == 1
    assert "n'est pas un PDF" in capsys.readouterr().err
