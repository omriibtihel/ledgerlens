"""Diagnostic : que renvoie le site de la BVMT pour la première URL du manifeste ?

    python scripts/diagnose_download.py [data/documents.csv] [--debug-dir data/raw/_debug]

Une seule requête GET, avec le même client que scripts/download.py (User-Agent
LedgerLens, proxy système, redirections suivies). Le script affiche le code HTTP,
l'URL finale, les en-têtes, le Content-Type, le titre et le début du corps, puis
enregistre le corps dans data/raw/_debug/ pour pouvoir l'examiner.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import sys
from pathlib import Path

import httpx

_SPEC = importlib.util.spec_from_file_location("download_script", Path(__file__).with_name("download.py"))
download_script = importlib.util.module_from_spec(_SPEC)
# Inscrit avant exécution : les dataclasses du script cherchent leur module dans sys.modules
# (sinon AttributeError jusqu'à Python 3.13).
sys.modules[_SPEC.name] = download_script
_SPEC.loader.exec_module(download_script)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("manifest", type=Path, nargs="?", default=Path("data/documents.csv"))
    parser.add_argument("--debug-dir", type=Path, default=Path("data/raw/_debug"))
    args = parser.parse_args()

    with open(args.manifest, newline="", encoding="utf-8") as fh:
        row = next(csv.DictReader(fh))
    url = row["url"].strip()
    print(f"URL demandée : {url}")
    proxy = download_script.system_proxy()
    print(f"Proxy        : {proxy or 'aucun'}")
    print(f"User-Agent   : {download_script.USER_AGENT}")

    with download_script.make_client(proxy) as client:
        try:
            response = client.get(url)
        except httpx.HTTPError as exc:
            print(f"\nÉchec de la requête : {type(exc).__name__} : {exc}")
            return 1

    for step in response.history:
        print(f"Redirection  : {step.status_code} {step.url} -> {step.headers.get('location')}")
    print(f"Code HTTP    : {response.status_code} {response.reason_phrase}")
    print(f"URL finale   : {response.url}")
    print(f"Content-Type : {response.headers.get('content-type')}")
    print(f"Taille       : {len(response.content)} octets")
    print(f"Début %PDF   : {response.content.startswith(b'%PDF')}")
    print(f"Titre        : {download_script.page_title(response.content) or '(aucun)'}")
    print("\nEn-têtes :")
    for key, value in response.headers.multi_items():
        print(f"  {key}: {value}")
    print("\n500 premiers caractères du corps :")
    print(response.content[:2000].decode("utf-8", errors="replace")[:500])

    args.debug_dir.mkdir(parents=True, exist_ok=True)
    suffix = ".pdf" if response.content.startswith(b"%PDF") else ".html"
    out = args.debug_dir / (Path(row["fichier"].strip()).stem + suffix)
    out.write_bytes(response.content)
    print(f"\nCorps enregistré dans {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
