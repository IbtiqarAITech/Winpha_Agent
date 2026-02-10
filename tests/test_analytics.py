from engine.analytics import (
    compute_renvoi_risk_distribution,
    detect_data_quality_issues,
    build_exploration_report,
)
from engine.models import Rejet


def test_compute_renvoi_risk_distribution_with_dicts_and_dataclass():
    rejets = [
        {"historique_renvois": 0},
        {"historique_renvois": 2},
        Rejet(
            id_rejet="R003",
            type="RO",
            organisme="CPAM",
            code_rejet="201",
            libelle="Droits non ouverts",
            id_facture="F003",
            id_patient="P003",
            historique_renvois=3,
        ),
    ]

    distribution = compute_renvoi_risk_distribution(rejets)

    assert distribution == {"faible": 1, "moyen": 1, "élevé": 1}


def test_detect_data_quality_issues_identifies_duplicates_and_missing_fields():
    rejets = [
        {
            "id_rejet": "R001",
            "organisme": "CPAM",
            "id_facture": "F001",
            "id_patient": "P001",
        },
        {
            "id_rejet": "R002",
            "organisme": "CPAM",
            "id_facture": "F001",
            "id_patient": "P002",
        },
        {
            "id_rejet": "R003",
            "organisme": "",
            "id_facture": None,
            "id_patient": "P002",
        },
    ]

    issues = detect_data_quality_issues(rejets)

    assert issues["missing_required_fields"] == ["R003"]
    assert issues["duplicate_factures"] == ["F001"]
    assert issues["duplicate_patients"] == ["P002"]


def test_build_exploration_report_manual_review_flag():
    rejets = [
        {
            "id_rejet": "R001",
            "organisme": "CPAM",
            "id_facture": "F001",
            "id_patient": "P001",
            "historique_renvois": 4,
        }
    ]

    report = build_exploration_report(rejets)

    assert report["total_rejets"] == 1
    assert report["renvoi_risk_distribution"]["élevé"] == 1
    assert report["requires_manual_review"] is True
