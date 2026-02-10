from engine.workflow import RejetWorkflowEngine, FamillePrioritaire, PrioriteOperationnelle, StatutSuivi


def test_workflow_corrigeable_immediat_renvoi_autorise():
    engine = RejetWorkflowEngine()
    rejet = {
        "id_rejet": "R100",
        "id_facture": "F100",
        "type": "RO",
        "code_rejet": "201",
        "libelle": "Droits non ouverts",
        "historique_renvois": 0,
    }

    plan = engine.process_rejet(rejet)

    assert plan.famille == FamillePrioritaire.DROITS_FILIATION
    assert plan.priorite == PrioriteOperationnelle.P1_CORRIGEABLE
    assert plan.statut == StatutSuivi.CORRIGE_PRET_A_RENVOYER
    assert plan.can_resend is True


def test_workflow_piece_manquante_bloque_renvoi():
    engine = RejetWorkflowEngine()
    rejet = {
        "id_rejet": "R200",
        "id_facture": "F200",
        "type": "AMC",
        "code_rejet": "302",
        "libelle": "Contrat AMC invalide",
        "piece_manquante": True,
        "historique_renvois": 1,
    }

    plan = engine.process_rejet(rejet)

    assert plan.priorite == PrioriteOperationnelle.P2_ATTENTE_PATIENT
    assert plan.can_resend is False
    assert "ne pas renvoyer" in plan.prochaine_action.lower()


def test_workflow_boucle_declenche_arbitrage():
    engine = RejetWorkflowEngine()
    rejet = {
        "id_rejet": "R300",
        "id_facture": "F300",
        "type": "RO",
        "code_rejet": "500",
        "libelle": "Erreur technique lot télétransmission",
        "historique_rejets": 4,
        "renvois_techniques_sans_progres": 4,
    }

    plan = engine.process_rejet(rejet)

    assert plan.famille == FamillePrioritaire.TECHNIQUE
    assert plan.statut == StatutSuivi.BLOQUE_ARBITRER
    assert plan.can_resend is False
    assert any("Boucle" in a for a in plan.alertes)


def test_workflow_rollback_restores_previous_values():
    engine = RejetWorkflowEngine()
    rejet = {
        "id_rejet": "R400",
        "id_facture": "F400",
        "type": "RO",
        "code_rejet": "201",
        "libelle": "Droits non ouverts",
        "statut_suivi": "Nouveau rejet (à qualifier)",
    }
    plan = engine.process_rejet(rejet)

    rollback_state = engine.rollback_patch(plan.audit_entries)

    assert rollback_state["statut_suivi"] == "Nouveau rejet (à qualifier)"


def test_workflow_templates_match_expected_channels():
    engine = RejetWorkflowEngine()

    patient_msg = engine.build_patient_message("attestation mutuelle", "application sécurisée", "48h", "Pharma Demo")
    organisme_msg = engine.build_organisme_message("F500", "2026-02-10", "302", "Contrat invalide", "Valider convention")

    assert "attestation mutuelle" in patient_msg
    assert "Clarification dossier tiers payant F500" == organisme_msg["objet"]
    assert "302 - Contrat invalide" in organisme_msg["corps"]
