import json
from pathlib import Path
import pytest
from engine.models import Rejet, Decision, TypeRejet, FamilleRejet

def test_rejet_creation():
    """Test la création d'un rejet valide"""
    rejet = Rejet(
        id_rejet="R001",
        type="RO",
        organisme="CPAM",
        code_rejet="201",
        libelle="Droits non ouverts",
        id_facture="F123",
        id_patient="P456",
        historique_renvois=0,
        famille_attendue="DROITS",
        raison_attendue="Test rejet"
    )
    
    assert rejet.id_rejet == "R001"
    assert rejet.libelle == "Droits non ouverts"
    assert rejet.historique_renvois == 0
    assert rejet.type == "RO"

def test_rejet_type_invalide():
    """Test qu'un type invalide lève une exception"""
    with pytest.raises(ValueError, match="Type.*invalide"):
        Rejet(
            id_rejet="R001",
            type="INVALID",
            organisme="CPAM",
            code_rejet="201",
            libelle="Test",
            id_facture="F123",
            id_patient="P456",
            historique_renvois=0
        )

def test_rejet_famille_invalide():
    """Test qu'une famille invalide lève une exception"""
    with pytest.raises(ValueError, match="Famille.*invalide"):
        Rejet(
            id_rejet="R001",
            type="RO",
            organisme="CPAM",
            code_rejet="201",
            libelle="Test",
            id_facture="F123",
            id_patient="P456",
            historique_renvois=0,
            famille_attendue="INVALIDE"
        )

def test_rejet_id_vide():
    """Test qu'on ne peut pas créer un rejet sans id"""
    with pytest.raises(ValueError, match="id_rejet"):
        Rejet(
            id_rejet="",
            type="RO",
            organisme="CPAM",
            code_rejet="201",
            libelle="Test",
            id_facture="F123",
            id_patient="P456",
            historique_renvois=0
        )

def test_decision_creation():
    """Test la création d'une décision"""
    decision = Decision(
        id_rejet="R001",
        famille="DROITS",
        statut="À rédiscuter",
        action_recommandee="Renvoyer avec justificatif",
        actions_autorisees=["renvoi_avec_justificatif"],
        actions_interdites=["renvoi_automatique"],
        raison="Code 201 = droits non ouverts."
    )
    
    assert decision.famille == "DROITS"
    assert "renvoi_avec_justificatif" in decision.actions_autorisees
    assert "renvoi_automatique" in decision.actions_interdites


def test_charger_rejets_exemples():
    """Test le chargement et la validation des rejets exemples"""
    json_path = Path(__file__).parent.parent / "data" / "rejets_exemples.json"
    
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    assert isinstance(data, list)
    assert len(data) > 0, "Aucun rejet trouvé"
    
    # Valider chaque rejet
    for rejet_data in data:
        rejet = Rejet(
            id_rejet=rejet_data["id_rejet"],
            type=rejet_data["type"],
            organisme=rejet_data["organisme"],
            code_rejet=rejet_data["code_rejet"],
            libelle=rejet_data["libelle"],
            id_facture=rejet_data["id_facture"],
            id_patient=rejet_data["id_patient"],
            historique_renvois=rejet_data["historique_renvois"],
            date_rejet=rejet_data.get("date_rejet"),
            famille_attendue=rejet_data.get("famille_attendue"),
            raison_attendue=rejet_data.get("raison_attendue")
        )
        
        # Vérifications
        assert rejet.type in ["RO", "AMC"], f"Type invalide: {rejet.type}"
        assert rejet.famille_attendue in [e.value for e in FamilleRejet], \
            f"Famille invalide: {rejet.famille_attendue}"
        assert rejet.historique_renvois >= 0, "historique_renvois doit être >= 0"


def test_rejets_exemples_couverture_familles():
    """Test que les exemples couvrent toutes les familles"""
    json_path = Path(__file__).parent.parent / "data" / "rejets_exemples.json"
    
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    familles_presentes = {rejet["famille_attendue"] for rejet in data}
    familles_attendues = {e.value for e in FamilleRejet}
    
    # Vérifie qu'on a au moins un exemple pour chaque famille
    for famille in familles_attendues:
        assert famille in familles_presentes, \
            f"Pas d'exemple pour la famille '{famille}'"


def test_rejets_exemples_structure():
    """Test que tous les champs requis sont présents"""
    json_path = Path(__file__).parent.parent / "data" / "rejets_exemples.json"
    
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    champs_requis = {
        "id_rejet", "type", "organisme", "code_rejet", "libelle",
        "id_facture", "id_patient", "historique_renvois", "date_rejet",
        "famille_attendue", "raison_attendue"
    }
    
    for i, rejet in enumerate(data):
        assert isinstance(rejet, dict), f"Rejet {i} n'est pas un dictionnaire"
        for champ in champs_requis:
            assert champ in rejet, f"Rejet {i} manque le champ '{champ}'"