"""Fabrique de PDF de test qui imitent la mise en page des états financiers publiés à la BVMT.

Sociétés fictives ; les montants sont cohérents entre eux (le bilan s'équilibre),
ce qui permet de tester aussi les contrôles comptables. Trois cas :
- une société commerciale, états consolidés, montants en dinars, note « 3.19 » ;
- une banque, montants en milliers de dinars (K.TND), codes A1, P1, PR1,
  intitulé sur deux lignes et montants dont le premier groupe a trois chiffres ;
- la même société commerciale, mais scannée (pages images, lues par OCR).
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

W, H = A4
LABEL_X, NOTE_X, COL1_X, COL2_X = 50, 330, 455, 545

CORPORATE_BILAN = [
    ("ACTIFS", None, None, None, True),
    ("Actifs non courants", None, None, None, True),
    ("Immobilisations incorporelles", "3.1", "22 664 816", "21 230 398", False),
    ("Moins : amortissements", None, "(20 975 359)", "(19 275 240)", False),
    ("Total des actifs non courants", None, "694 959 848", "672 351 181", False),
    ("Stocks", "3.4", "310 000 000", "290 000 000", False),
    ("Total des actifs courants", None, "1 427 302 917", "1 332 295 926", False),
    ("TOTAL DES ACTIFS", None, "2 122 262 765", "2 004 647 107", True),
    ("CAPITAUX PROPRES ET PASSIFS", None, None, None, True),
    ("Capital social", "3.9", "300 000 000", "300 000 000", False),
    ("Total des capitaux propres part du groupe", None, "1 336 214 867", "1 255 205 172", False),
    ("Intérêts minoritaires", None, "83 263 463", "75 237 021", False),
    ("Total des capitaux propres", None, "1 419 478 330", "1 330 442 193", True),
    ("Total des passifs non courants", None, "150 000 000", "140 000 000", False),
    ("Total des passifs courants", None, "552 784 435", "534 204 914", False),
    ("Total des passifs", None, "702 784 435", "674 204 914", True),
    ("TOTAL DES CAPITAUX PROPRES ET DES PASSIFS", None, "2 122 262 765", "2 004 647 107", True),
]

CORPORATE_RESULTAT = [
    ("PRODUITS D'EXPLOITATION", None, None, None, True),
    ("Revenus", "3.19", "1 396 203 653", "1 369 328 653", False),
    ("Autres produits d'exploitation", None, "12 000 000", "10 500 000", False),
    ("Total des produits d'exploitation", None, "1 408 203 653", "1 379 828 653", True),
    ("Achats consommés", None, "(600 000 000)", "(590 000 000)", False),
    ("Résultat d'exploitation", None, "340 662 832", "322 046 995", True),
    ("Impôt sur les sociétés", None, "(71 780 914)", "(47 322 081)", False),
    ("Résultat net de l'ensemble consolidé", None, "296 441 388", "295 579 729", True),
    ("Intérêts minoritaires", None, "13 489 711", "13 898 687", False),
    ("Résultat net revenant à la société consolidante", None, "282 951 677", "281 681 042", True),
]

BANK_BILAN = [
    ("ACTIF", None, None, None, True),
    ("Caisse et avoirs auprès de la BCT, CCP et", None, None, None, False),
    ("TGT", "A1", "665 693", "193 170", False),
    ("Créances sur les établissements bancaires et financiers", "A2", "547 064", "486 303", False),
    ("Créances sur la clientèle", "A3", "6 120 450", "5 870 220", False),
    ("Portefeuille-titres commercial", "A4", "212 300", "198 450", False),
    ("Portefeuille d'investissement", "A5", "1 450 200", "1 380 100", False),
    ("Valeurs immobilisées", "A6", "180 400", "175 300", False),
    ("Autres actifs", "A7", "210 893", "195 457", False),
    ("TOTAL ACTIF", None, "9 387 000", "8 499 000", True),
    ("PASSIF", None, None, None, True),
    ("Banque Centrale et CCP", "P1", "120 000", "95 000", False),
    ("Dépôts et avoirs des établissements bancaires et financiers", "P2", "310 500", "290 300", False),
    ("Dépôts et avoirs de la clientèle", "P3", "7 450 000", "6 780 000", False),
    ("Emprunts et ressources spéciales", "P4", "160 000", "150 000", False),
    ("Autres passifs", "P5", "236 500", "211 700", False),
    ("TOTAL PASSIF", None, "8 277 000", "7 527 000", True),
    ("CAPITAUX PROPRES", None, None, None, True),
    ("Capital", "C1", "180 000", "180 000", False),
    ("Réserves", "C2", "830 000", "702 000", False),
    ("Résultat de l'exercice", "C6", "100 000", "90 000", False),
    ("TOTAL CAPITAUX PROPRES", None, "1 110 000", "972 000", True),
    ("TOTAL PASSIF ET CAPITAUX PROPRES", None, "9 387 000", "8 499 000", True),
]

BANK_RESULTAT = [
    ("Intérêts et revenus assimilés", "PR1", "720 400", "655 300", False),
    ("Commissions (en produits)", "PR2", "98 600", "91 200", False),
    ("Intérêts encourus et charges assimilées", "CH1", "(380 200)", "(341 900)", False),
    ("PRODUIT NET BANCAIRE", None, "438 800", "404 600", True),
    ("Frais de personnel", "CH6", "(140 300)", "(131 100)", False),
    ("Charges générales d'exploitation", "CH7", "(52 400)", "(49 800)", False),
    ("Dotations aux amortissements et aux provisions sur immobilisations", "CH8", "(15 600)", "(14 900)", False),
    ("RESULTAT D'EXPLOITATION", None, "160 500", "146 200", True),
    ("RESULTAT NET DE L'EXERCICE", None, "100 000", "90 000", True),
]


def _table(c: canvas.Canvas, y: float, header: tuple[str, str, str], rows, size: float = 8.5) -> float:
    c.setFont("Helvetica-Bold", size)
    c.drawString(NOTE_X, y, header[0])
    c.drawRightString(COL1_X, y, header[1])
    c.drawRightString(COL2_X, y, header[2])
    y -= 16
    for label, note, v1, v2, bold in rows:
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(LABEL_X, y, label)
        c.setFont("Helvetica", size)
        if note:
            c.drawString(NOTE_X, y, note)
        if v1:
            c.drawRightString(COL1_X, y, v1)
        if v2:
            c.drawRightString(COL2_X, y, v2)
        y -= 14
    return y


def _title(c: canvas.Canvas, lines: list[str], y: float = H - 60) -> float:
    for i, text in enumerate(lines):
        c.setFont("Helvetica-Bold", 12 if i == 0 else 10)
        c.drawCentredString(W / 2, y, text)
        y -= 18
    return y - 10


def corporate_pdf(path: Path) -> Path:
    c = canvas.Canvas(str(path), pagesize=A4)
    y = _title(
        c,
        [
            "AVIS DES SOCIETES",
            "ETATS FINANCIERS CONSOLIDES",
            "SOCIETE ALPHA BOISSONS",
            "BILAN CONSOLIDE AU 31 DECEMBRE 2024",
            "(Exprimé en dinar tunisien)",
        ],
    )
    _table(c, y, ("Notes", "31.12.2024", "31.12.2023"), CORPORATE_BILAN)
    c.showPage()
    y = _title(
        c,
        [
            "SOCIETE ALPHA BOISSONS",
            "ETAT DE RESULTAT CONSOLIDE",
            "Période du 1er janvier au 31 décembre 2024",
            "(Exprimé en dinar tunisien)",
        ],
    )
    _table(c, y, ("Notes", "31.12.2024", "31.12.2023"), CORPORATE_RESULTAT)
    c.showPage()
    y = _title(c, ["NOTES AUX ETATS FINANCIERS CONSOLIDES"])
    c.setFont("Helvetica", 9)
    text = [
        "Note 3.19 - Revenus. La hausse des revenus s'explique par la progression des volumes",
        "vendus sur le marché local et par une révision des prix de vente au deuxième semestre.",
    ]
    for line in text:
        c.drawString(LABEL_X, y, line)
        y -= 13
    y -= 10
    _table(
        c,
        y,
        ("", "31.12.2024", "31.12.2023"),
        [
            ("Revenus", None, "999 999 999", "888 888 888", False),  # tableau de note : ne doit pas être retenu
            ("Ventes locales", None, "1 100 000 000", "1 080 000 000", False),
        ],
    )
    c.showPage()
    c.save()
    return path


def bank_pdf(path: Path) -> Path:
    c = canvas.Canvas(str(path), pagesize=A4)
    y = _title(
        c,
        [
            "AVIS DES SOCIETES",
            "ETATS FINANCIERS INDIVIDUELS",
            "BANQUE EXEMPLE",
            "BILAN arrêté au 31 décembre 2024",
            "(En K.TND)",
        ],
    )
    _table(c, y, ("Note", "déc.-24", "déc.-23"), BANK_BILAN)
    c.showPage()
    y = _title(c, ["BANQUE EXEMPLE", "ETAT DE RESULTAT", "Période du 1er janvier au 31 décembre 2024", "(En K.TND)"])
    _table(c, y, ("Note", "déc.-24", "déc.-23"), BANK_RESULTAT)
    c.showPage()
    c.save()
    return path


def scanned_copy(source: Path, path: Path, dpi: int = 200) -> Path:
    """Copie « scannée » : chaque page devient une image, sans couche texte."""
    from pdf2image import convert_from_path

    images = [img.convert("L") for img in convert_from_path(str(source), dpi=dpi)]
    images[0].save(path, "PDF", resolution=dpi, save_all=True, append_images=images[1:])
    return path


REPORT_LINES = """\
EVOLUTION DES RESULTATS ANNUELS DES SOCIETES COTEES : 2025 VS. 2024
Montants en dinars
N° Société Résultat 2025 Résultat 2024 Variation
1 BANQUE EXEMPLE 120 450 300 100 000 000 20,5%
2 SOCIETE ALPHA BOISSONS 290 120 000 282 951 677 2,5%
55 ESSOUKNA 2 066 982 -2 501 388 -182,6%
56 MPBS 8 061 767 8 365 882 -3,6%
57 AMBIGUE 665 693 193 170 244,6%
"""
