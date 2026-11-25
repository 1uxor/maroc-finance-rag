"""Generate small synthetic PDF fixtures for tests and CI.

These PDFs mimic the structure of real annual reports with known content
so tests can assert exact retrieval and extraction results.
"""

import fitz  # pymupdf


def _create_pdf(path: str, pages: list[dict[str, str]]) -> None:
    """Create a simple PDF with the given pages.

    Each page dict has 'title' and 'body' keys.
    """
    doc = fitz.open()
    for page_data in pages:
        page = doc.new_page(width=595, height=842)  # A4
        # Title
        page.insert_text(
            (50, 60),
            page_data["title"],
            fontsize=16,
            fontname="helv",
        )
        # Body text — split into lines to handle long text
        y = 100
        for line in page_data["body"].split("\n"):
            if y > 780:
                break
            page.insert_text((50, y), line, fontsize=10, fontname="helv")
            y += 14
    doc.save(path)
    doc.close()


def generate_fixtures(output_dir: str = "tests/fixtures") -> None:
    from pathlib import Path

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    # Fixture 1: fake Attijariwafa report
    _create_pdf(
        str(out / "ATW_2023_rapport_annuel.pdf"),
        [
            {
                "title": "Attijariwafa Bank - Rapport Annuel 2023",
                "body": (
                    "Faits marquants de l'exercice 2023\n\n"
                    "Le Produit Net Bancaire consolide s'est etabli a 30,2 milliards MAD,\n"
                    "en hausse de 8,5% par rapport a 2022.\n\n"
                    "Le Resultat Net Part du Groupe atteint 8,1 milliards MAD,\n"
                    "en progression de 12,3% par rapport a l'exercice precedent.\n\n"
                    "Le total bilan consolide s'eleve a 720 milliards MAD\n"
                    "au 31 decembre 2023."
                ),
            },
            {
                "title": "Strategie et perspectives",
                "body": (
                    "Attijariwafa Bank poursuit sa strategie de developpement\n"
                    "en Afrique avec une presence dans 15 pays.\n\n"
                    "La banque vise un coefficient d'exploitation inferieur a 45%\n"
                    "a horizon 2025.\n\n"
                    "Les investissements dans la transformation digitale\n"
                    "representent 1,5 milliard MAD sur la periode 2023-2025."
                ),
            },
            {
                "title": "Gestion des risques",
                "body": (
                    "Le cout du risque s'etablit a 1,8% des encours de credit,\n"
                    "en amelioration de 20 points de base.\n\n"
                    "Le ratio de solvabilite Tier 1 atteint 12,5%,\n"
                    "bien au-dessus du minimum reglementaire de 9%.\n\n"
                    "La banque maintient un ratio LCR de 145%."
                ),
            },
        ],
    )

    # Fixture 2: fake Maroc Telecom report
    _create_pdf(
        str(out / "IAM_2023_rapport_annuel.pdf"),
        [
            {
                "title": "Maroc Telecom - Rapport Annuel 2023",
                "body": (
                    "Chiffres cles 2023\n\n"
                    "Chiffre d'affaires consolide : 36,8 milliards MAD\n"
                    "en croissance de 1,2% a base comparable.\n\n"
                    "EBITDA : 18,4 milliards MAD, soit une marge de 50,0%.\n\n"
                    "Resultat Net Ajuste Part du Groupe : 5,9 milliards MAD.\n\n"
                    "Le parc total de clients atteint 77 millions d'abonnes\n"
                    "dans l'ensemble des filiales."
                ),
            },
            {
                "title": "Activites au Maroc",
                "body": (
                    "Le parc Mobile au Maroc compte 20,5 millions de clients.\n\n"
                    "Le parc Fixe atteint 2,1 millions de lignes,\n"
                    "dont 1,9 million d'abonnes Fibre (FTTH).\n\n"
                    "Les revenus Data Mobile progressent de 7,2%\n"
                    "et representent desormais 42% du chiffre d'affaires Mobile."
                ),
            },
        ],
    )

    # Fixture 3: fake Cosumar report
    _create_pdf(
        str(out / "CSR_2023_rapport_annuel.pdf"),
        [
            {
                "title": "Cosumar - Rapport Annuel 2023",
                "body": (
                    "Performance financiere 2023\n\n"
                    "Le chiffre d'affaires consolide atteint 9,8 milliards MAD,\n"
                    "en hausse de 15,3% par rapport a 2022.\n\n"
                    "Le Resultat Net consolide s'eleve a 1,2 milliard MAD.\n\n"
                    "La capacite de raffinage atteint 2,2 millions de tonnes\n"
                    "de sucre par an.\n\n"
                    "Cosumar exporte vers 30 pays en Afrique et au Moyen-Orient."
                ),
            },
        ],
    )

    print(f"Fixtures generated in {out}/")
    for f in sorted(out.glob("*.pdf")):
        print(f"  - {f.name} ({f.stat().st_size:,} bytes)")


if __name__ == "__main__":
    generate_fixtures()
