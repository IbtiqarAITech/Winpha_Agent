"""Génération de factures synthétiques cohérentes + persistance SQLite."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta
import random
import sqlite3
from typing import Dict, Iterable, List

ORGANISMES = ["CPAM", "MGEN", "ALMERYS", "VIAMEDIS", "MALAKOFF", "HARMONIE", "AG2R"]
PRESCRIPTEURS = ["DR DUPONT", "DR MARTIN", "DR LECLERC", "DR MASSIN", "DR BENALI"]
PRODUITS = ["AMOXICILLINE", "PARACETAMOL", "INSULINE", "VENTOLINE", "OMEPRAZOLE"]


@dataclass
class SyntheticInvoice:
    invoice_id: str
    patient_id: str
    organisme: str
    flux_type: str
    montant_ht: float
    tva: float
    montant_ttc: float
    date_soins: str
    date_facturation: str
    prescripteur: str
    produit: str
    quantity: int
    has_missing_piece: bool
    raw_invoice_text: str


def _build_raw_text(payload: Dict[str, object]) -> str:
    return (
        f"FACTURE={payload['invoice_id']}\n"
        f"PATIENT={payload['patient_id']}\n"
        f"ORGANISME={payload['organisme']}\n"
        f"TYPE_FLUX={payload['flux_type']}\n"
        f"MONTANT_TTC={payload['montant_ttc']}\n"
        f"DATE_SOINS={payload['date_soins']}\n"
        f"DATE_FACTURATION={payload['date_facturation']}\n"
        f"PRESCRIPTEUR={payload['prescripteur']}\n"
        f"PRODUIT={payload['produit']}\n"
        f"QTE={payload['quantity']}\n"
        f"PIECE_MANQUANTE={'OUI' if payload['has_missing_piece'] else 'NON'}"
    )


def generate_synthetic_invoices(count: int = 1000, seed: int = 42) -> List[SyntheticInvoice]:
    """Génère des factures fictives cohérentes et exploitables par le pipeline."""
    rng = random.Random(seed)
    base_day = date(2026, 1, 1)
    invoices: List[SyntheticInvoice] = []

    for idx in range(1, count + 1):
        montant_ht = round(rng.uniform(4.5, 350.0), 2)
        tva = round(montant_ht * 0.021, 2)
        montant_ttc = round(montant_ht + tva, 2)
        date_soins = (base_day + timedelta(days=rng.randint(0, 60))).isoformat()
        date_facturation = (base_day + timedelta(days=rng.randint(1, 90))).isoformat()

        payload = {
            "invoice_id": f"F{idx:07d}",
            "patient_id": f"P{rng.randint(1, max(2, count // 3)):07d}",
            "organisme": rng.choice(ORGANISMES),
            "flux_type": "RO" if rng.random() < 0.62 else "AMC",
            "montant_ht": montant_ht,
            "tva": tva,
            "montant_ttc": montant_ttc,
            "date_soins": date_soins,
            "date_facturation": date_facturation,
            "prescripteur": rng.choice(PRESCRIPTEURS),
            "produit": rng.choice(PRODUITS),
            "quantity": rng.randint(1, 3),
            "has_missing_piece": rng.random() < 0.15,
        }
        payload["raw_invoice_text"] = _build_raw_text(payload)
        invoices.append(SyntheticInvoice(**payload))

    return invoices


def init_invoice_db(db_path: str) -> None:
    """Initialise la base SQLite locale des factures synthétiques."""
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS synthetic_invoices (
                invoice_id TEXT PRIMARY KEY,
                patient_id TEXT NOT NULL,
                organisme TEXT NOT NULL,
                flux_type TEXT NOT NULL,
                montant_ht REAL NOT NULL,
                tva REAL NOT NULL,
                montant_ttc REAL NOT NULL,
                date_soins TEXT NOT NULL,
                date_facturation TEXT NOT NULL,
                prescripteur TEXT NOT NULL,
                produit TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                has_missing_piece INTEGER NOT NULL,
                raw_invoice_text TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def save_invoices_to_db(db_path: str, invoices: Iterable[SyntheticInvoice]) -> int:
    """Insère (ou remplace) les factures dans SQLite et retourne le nombre d'upserts."""
    rows = [asdict(inv) for inv in invoices]
    conn = sqlite3.connect(db_path)
    try:
        conn.executemany(
            """
            INSERT OR REPLACE INTO synthetic_invoices (
                invoice_id, patient_id, organisme, flux_type, montant_ht, tva, montant_ttc,
                date_soins, date_facturation, prescripteur, produit, quantity, has_missing_piece, raw_invoice_text
            ) VALUES (
                :invoice_id, :patient_id, :organisme, :flux_type, :montant_ht, :tva, :montant_ttc,
                :date_soins, :date_facturation, :prescripteur, :produit, :quantity, :has_missing_piece, :raw_invoice_text
            )
            """,
            rows,
        )
        conn.commit()
        return len(rows)
    finally:
        conn.close()


def read_invoice_texts_from_db(db_path: str, limit: int | None = None) -> List[Dict[str, str]]:
    """Retourne les factures sous forme texte brut pour l'agent d'extraction."""
    conn = sqlite3.connect(db_path)
    try:
        query = "SELECT invoice_id, raw_invoice_text FROM synthetic_invoices ORDER BY invoice_id"
        params: tuple = ()
        if limit is not None:
            query += " LIMIT ?"
            params = (limit,)
        cursor = conn.execute(query, params)
        return [{"invoice_id": row[0], "raw_invoice_text": row[1]} for row in cursor.fetchall()]
    finally:
        conn.close()
