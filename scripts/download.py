"""Télécharge les PDF listés dans data/documents.csv vers data/raw/<CODE>/<fichier>.

Sous-commandes (le manifeste par défaut est data/documents.csv) :

    python scripts/download.py fetch     téléchargement automatique (commande par défaut)
    python scripts/download.py open      ouvre dans le navigateur les PDF encore absents
    python scripts/download.py import    copie les PDF enregistrés par le navigateur
                                         (dossier Téléchargements, ou --from DOSSIER)
    python scripts/download.py check     présent, absent ou invalide pour chaque document

La forme `python scripts/download.py data/documents.csv` lance toujours fetch.

La BVMT publie les mêmes fichiers sous deux noms de domaine, www.tunis-stockexchange.com
et www.bvmt.com.tn. Selon le réseau, l'un des deux peut ne pas répondre : fetch essaie
donc l'autre domaine avant de déclarer un échec, et n'insiste plus pendant le reste de
l'exécution auprès d'un domaine qui a dépassé le délai. Le proxy système (variables
d'environnement, sinon réglages Windows ou macOS) est pris en compte.

Le site est protégé par un pare-feu applicatif qui peut rejeter les requêtes
automatiques (page « Request Rejected » avec un « support ID »). LedgerLens ne
contourne pas ce filtrage : il s'identifie toujours par son propre User-Agent. Dans
ce cas, téléchargez les fichiers avec votre navigateur (open), puis rangez-les avec
import et vérifiez avec check.

Les fichiers déjà présents sont conservés ; une pause sépare deux téléchargements
(et deux ouvertures dans le navigateur) pour ne pas surcharger le site.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import os
import re
import shutil
import sys
import time
import urllib.request
import webbrowser
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx

USER_AGENT = "LedgerLens/0.1 (projet personnel d'analyse financiere; contact: voir README)"

# Domaines qui servent les mêmes fichiers, dans l'ordre où ils sont essayés.
MIRRORS = ("www.tunis-stockexchange.com", "www.bvmt.com.tn")
_ALIASES = {"bvmt.com.tn", "tunis-stockexchange.com", *MIRRORS}

DEFAULT_MANIFEST = Path("data/documents.csv")
DEFAULT_RAW_DIR = Path("data/raw")
COMMANDS = ("fetch", "open", "import", "check")

_TITLE = re.compile(rb"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_SUPPORT_ID = re.compile(rb"support ID is:?\s*([0-9]+)", re.IGNORECASE)

MANUAL_HINT = """\
Téléchargez-les depuis votre navigateur, puis rangez-les :
  python scripts/download.py open      ouvre chaque PDF manquant dans le navigateur
  python scripts/download.py import    les copie depuis Téléchargements vers data/raw/
  python scripts/download.py check     vérifie qu'il ne manque rien"""


# --- Manifeste et fichiers locaux ---------------------------------------------------


@dataclass(frozen=True)
class Document:
    code: str
    name: str
    url: str

    def target(self, raw_dir: Path) -> Path:
        return raw_dir / self.code / self.name


def read_manifest(path: Path) -> list[Document]:
    with open(path, newline="", encoding="utf-8") as fh:
        return [
            Document(row["code"].strip().upper(), row["fichier"].strip(), row["url"].strip())
            for row in csv.DictReader(fh)
        ]


def is_pdf(path: Path) -> bool:
    """Vrai si le fichier existe et commence par l'en-tête %PDF."""
    try:
        with open(path, "rb") as fh:
            return fh.read(4) == b"%PDF"
    except OSError:
        return False


def page_title(body: bytes) -> str:
    """Titre d'une page HTML, ou chaîne vide.

    >>> page_title(b"<html><head><title> Request\\n Rejected </title></head></html>")
    'Request Rejected'
    >>> page_title(b"%PDF-1.7")
    ''
    """
    match = _TITLE.search(body[:20000])
    return " ".join(match.group(1).decode("utf-8", errors="replace").split()) if match else ""


# --- Téléchargement automatique -----------------------------------------------------


def candidate_urls(url: str) -> list[str]:
    """Liste l'URL donnée puis ses équivalents sur les autres domaines de la BVMT.

    >>> candidate_urls("https://bvmt.com.tn/sites/a.pdf")
    ['https://bvmt.com.tn/sites/a.pdf', 'https://www.tunis-stockexchange.com/sites/a.pdf', 'https://www.bvmt.com.tn/sites/a.pdf']
    >>> candidate_urls("https://example.org/a.pdf")
    ['https://example.org/a.pdf']
    """
    parts = urlsplit(url)
    if parts.hostname not in _ALIASES:
        return [url]
    urls = [url]
    for host in MIRRORS:
        alt = urlunsplit(("https", host, parts.path, parts.query, ""))
        if alt not in urls:
            urls.append(alt)
    return urls


def system_proxy() -> str | None:
    """Proxy HTTPS à utiliser : variables d'environnement, sinon réglages du système.

    httpx ne lit pas les réglages de Windows ; urllib.request.getproxies() lit les
    variables HTTPS_PROXY et HTTP_PROXY puis, à défaut, le registre Windows.
    """
    proxies = urllib.request.getproxies()
    return proxies.get("https") or proxies.get("http")


def make_client(proxy: str | None = None) -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=httpx.Timeout(60.0, connect=15.0),
        follow_redirects=True,
        transport=httpx.HTTPTransport(retries=2, proxy=proxy),
    )


class NotPdf(Exception):
    """Réponse reçue, mais ce n'est pas un PDF : le message dit ce que le site a renvoyé."""

    def __init__(self, response: httpx.Response):
        self.status = response.status_code
        self.content_type = response.headers.get("content-type", "")
        self.title = page_title(response.content)
        match = _SUPPORT_ID.search(response.content[:20000])
        self.support_id = match.group(1).decode() if match else ""
        # Page de rejet d'un pare-feu applicatif (F5 BIG-IP ASM et équivalents).
        self.rejected = bool(self.support_id) or self.title.lower() == "request rejected"
        message = (
            f"pas un PDF : HTTP {self.status}, Content-Type {self.content_type or 'absent'}, "
            f"page « {self.title or 'sans titre'} »"
        )
        if self.rejected:
            message += " : requête rejetée par le pare-feu du site"
            if self.support_id:
                message += f" (support ID {self.support_id})"
        super().__init__(message)


class FetchError(RuntimeError):
    def __init__(self, errors: list[str], rejected: bool):
        super().__init__(" ; ".join(errors))
        self.rejected = rejected


def fetch_pdf(client: httpx.Client, url: str, skip: dict[str, str] | None = None) -> tuple[bytes, str]:
    """Essaie chaque domaine et renvoie (contenu, URL utilisée) ; lève FetchError sinon.

    `skip` associe un domaine à écarter à la raison de l'écarter. Il est complété ici :
    un domaine qui dépasse le délai, ou dont le pare-feu rejette la requête, n'est plus
    sollicité par les appels suivants qui partagent le même dictionnaire.
    """
    skip = {} if skip is None else skip
    errors: list[str] = []
    rejected = False
    for candidate in candidate_urls(url):
        host = urlsplit(candidate).hostname or candidate
        if host in skip:
            errors.append(f"{host} : ignoré ({skip[host]})")
            continue
        try:
            response = client.get(candidate)
            if not response.is_success or not response.content.startswith(b"%PDF"):
                raise NotPdf(response)
            return response.content, candidate
        except httpx.TimeoutException as exc:
            skip[host] = "délai dépassé sur un fichier précédent"
            errors.append(f"{host} : délai dépassé ({type(exc).__name__})")
        except NotPdf as exc:
            if exc.rejected:
                rejected = True
                skip[host] = "pare-feu du site : requêtes rejetées"
            errors.append(f"{host} : {exc}")
        except httpx.HTTPError as exc:
            errors.append(f"{host} : {type(exc).__name__} : {exc}")
    raise FetchError(errors, rejected)


@dataclass
class DownloadReport:
    missing: list[Path] = field(default_factory=list)
    rejected: bool = False


def download(manifest: Path, raw_dir: Path, delay: float, client: httpx.Client | None = None) -> DownloadReport:
    """Télécharge les fichiers manquants et indique ceux qui n'ont pas pu l'être."""
    documents = read_manifest(manifest)
    report = DownloadReport()
    skip: dict[str, str] = {}
    requested = False
    with contextlib.ExitStack() as stack:
        if client is None:
            proxy = system_proxy()
            if proxy:
                print(f"  proxy système : {proxy}")
            client = stack.enter_context(make_client(proxy))
        for doc in documents:
            target = doc.target(raw_dir)
            if is_pdf(target):
                print(f"  déjà là : {target}")
                continue
            hosts = {urlsplit(u).hostname for u in candidate_urls(doc.url)}
            will_request = not hosts <= skip.keys()
            if will_request and requested:
                time.sleep(delay)
            requested = requested or will_request
            try:
                content, used = fetch_pdf(client, doc.url, skip)
            except FetchError as exc:
                report.missing.append(target)
                report.rejected = report.rejected or exc.rejected
                print(f"  échec : {doc.name} ({exc})", file=sys.stderr)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                print(f"  ok : {target} ({len(content) // 1024} Ko, {urlsplit(used).hostname})")
    return report


# --- Téléchargement manuel assisté --------------------------------------------------


def open_missing(
    documents: Sequence[Document],
    raw_dir: Path,
    delay: float,
    opener: Callable[[str], object] = webbrowser.open,
) -> list[Document]:
    """Ouvre dans le navigateur chaque document absent, avec une pause entre deux."""
    todo = [doc for doc in documents if not is_pdf(doc.target(raw_dir))]
    for i, doc in enumerate(todo):
        if i:
            time.sleep(delay)
        print(f"  ouverture {i + 1}/{len(todo)} : {doc.name}")
        opener(doc.url)
    return todo


def downloads_dir() -> Path:
    """Dossier Téléchargements de l'utilisateur (même s'il a été déplacé, sous Windows)."""
    if sys.platform == "win32":
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            value, _ = winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")
            return Path(os.path.expandvars(value))
    return Path.home() / "Downloads"


def find_downloads(folder: Path, name: str) -> list[Path]:
    """Fichiers du dossier qui portent ce nom, y compris les copies renommées par le
    navigateur (« fichier (1).pdf »), du plus récent au plus ancien."""
    stem, suffix = Path(name).stem, Path(name).suffix
    pattern = re.compile(rf"{re.escape(stem)}(?: ?\(\d+\))?{re.escape(suffix)}", re.IGNORECASE)
    found = [p for p in folder.iterdir() if p.is_file() and pattern.fullmatch(p.name)]
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)


def import_downloads(documents: Sequence[Document], raw_dir: Path, folder: Path) -> list[Document]:
    """Copie vers data/raw/ les PDF du manifeste trouvés dans `folder` ; renvoie ceux qui manquent."""
    missing: list[Document] = []
    for doc in documents:
        target = doc.target(raw_dir)
        if is_pdf(target):
            print(f"  déjà là : {target}")
            continue
        candidates = find_downloads(folder, doc.name)
        valid = [p for p in candidates if is_pdf(p)]
        if valid:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(valid[0], target)
            print(f"  importé : {valid[0].name} -> {target}")
            continue
        missing.append(doc)
        if candidates:
            print(f"  invalide : {candidates[0]} ne commence pas par %PDF (page d'erreur ?)", file=sys.stderr)
        else:
            print(f"  absent : {doc.name}", file=sys.stderr)
    return missing


def check(documents: Sequence[Document], raw_dir: Path) -> list[tuple[Document, str]]:
    """État de chaque document : « présent », « absent » ou « invalide »."""
    states = []
    for doc in documents:
        target = doc.target(raw_dir)
        if is_pdf(target):
            state = "présent"
        elif target.exists():
            state = "invalide"
        else:
            state = "absent"
        states.append((doc, state))
    return states


# --- Ligne de commande --------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="download.py",
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    helps = {
        "fetch": "télécharger automatiquement les PDF manquants",
        "open": "ouvrir dans le navigateur les PDF manquants",
        "import": "copier vers data/raw/ les PDF enregistrés par le navigateur",
        "check": "dire pour chaque document s'il est présent, absent ou invalide",
    }
    for name in COMMANDS:
        p = sub.add_parser(name, help=helps[name], description=helps[name])
        p.add_argument("manifest", type=Path, nargs="?", default=DEFAULT_MANIFEST)
        p.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
        if name in ("fetch", "open"):
            default = 1.5 if name == "fetch" else 3.0
            p.add_argument("--delay", type=float, default=default, help=f"pause entre deux fichiers (s, {default})")
        if name == "import":
            p.add_argument(
                "--from", dest="source", type=Path, default=None, help="dossier où chercher (Téléchargements)"
            )
    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Forme historique : `download.py data/documents.csv [--raw-dir ...]` = fetch.
    if not argv or (argv[0] not in COMMANDS and argv[0] not in ("-h", "--help")):
        argv.insert(0, "fetch")
    return build_parser().parse_args(argv)


def _run_fetch(args: argparse.Namespace) -> int:
    report = download(args.manifest, args.raw_dir, args.delay)
    if not report.missing:
        return 0
    sys.stdout.flush()  # les « ok » (stdout) avant le récapitulatif (stderr)
    print(f"\n{len(report.missing)} fichier(s) non téléchargé(s) :", file=sys.stderr)
    for path in report.missing:
        print(f"  {path}", file=sys.stderr)
    if report.rejected:
        print(
            "\nLe pare-feu du site rejette les requêtes automatiques. LedgerLens ne contourne pas ce filtrage.",
            file=sys.stderr,
        )
    print("\n" + MANUAL_HINT, file=sys.stderr)
    return 1


def _run_open(args: argparse.Namespace) -> int:
    opened = open_missing(read_manifest(args.manifest), args.raw_dir, args.delay)
    if not opened:
        print("Tous les PDF du manifeste sont déjà présents.")
        return 0
    print(
        f"\nEnregistrez chaque PDF (Ctrl+S s'il s'affiche dans le navigateur) dans {downloads_dir()},"
        "\nsans changer son nom, puis lancez : python scripts/download.py import"
    )
    return 0


def _run_import(args: argparse.Namespace) -> int:
    folder = args.source or downloads_dir()
    if not folder.is_dir():
        print(f"dossier introuvable : {folder}", file=sys.stderr)
        return 2
    print(f"  recherche dans {folder}")
    missing = import_downloads(read_manifest(args.manifest), args.raw_dir, folder)
    if missing:
        print(f"\n{len(missing)} fichier(s) toujours manquant(s) : python scripts/download.py open", file=sys.stderr)
        return 1
    return 0


def _run_check(args: argparse.Namespace) -> int:
    states = check(read_manifest(args.manifest), args.raw_dir)
    for doc, state in states:
        print(f"  {state:<9} {doc.target(args.raw_dir)}")
    counts = {s: sum(1 for _, x in states if x == s) for s in ("présent", "absent", "invalide")}
    print(f"\n{counts['présent']} présent(s), {counts['absent']} absent(s), {counts['invalide']} invalide(s)")
    if counts["absent"] or counts["invalide"]:
        print("\n" + MANUAL_HINT)
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    run = {"fetch": _run_fetch, "open": _run_open, "import": _run_import, "check": _run_check}[args.command]
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
