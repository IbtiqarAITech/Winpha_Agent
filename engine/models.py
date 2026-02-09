# engine/models.py

from dataclasses import dataclass
from typing import List
from datetime import datetime
from enum import Enum

class TypeRejet(str, Enum):
    """Types de rejet acceptés"""
    RO = "RO"
    AMC = "AMC"

class FamilleRejet(str, Enum):
    """Familles de rejet acceptées"""
    DROITS = "DROITS"
    ORGANISME = "ORGANISME"
    TECHNIQUE = "TECHNIQUE"
    PRESCRIPTION = "PRESCRIPTION"
    INCONNU = "INCONNU"

@dataclass
class Rejet:
    """Représente un rejet brut depuis RO/AMC"""
    id_rejet: str
    type: str                  # "RO" ou "AMC"
    organisme: str             # "CPAM", "AESIO", etc.
    code_rejet: str            # "201", "ERR_X", etc.
    libelle: str               # Message d'erreur
    id_facture: str
    id_patient: str
    historique_renvois: int    # Combien de fois déjà renvoyé
    date_rejet: str = None
    famille_attendue: str = None  # Catégorie attendue du rejet
    raison_attendue: str = None   # Raison attendue du rejet
    
    def __post_init__(self):
        """Valide les données du rejet"""
        if self.type not in [e.value for e in TypeRejet]:
            raise ValueError(f"Type '{self.type}' invalide. Doit être RO ou AMC")
        if self.famille_attendue and self.famille_attendue not in [e.value for e in FamilleRejet]:
            raise ValueError(f"Famille '{self.famille_attendue}' invalide")
        if not self.id_rejet:
            raise ValueError("id_rejet ne peut pas être vide")
        if not self.code_rejet:
            raise ValueError("code_rejet ne peut pas être vide")

@dataclass
class Decision:
    """Représente une décision de l'agent"""
    id_rejet: str
    famille: str               # "DROITS", "ORGANISME", "TECHNIQUE", etc.
    statut: str                # "À rédiscuter", "À arbitrer", "Bloqué", etc.
    action_recommandee: str    # Ce qu'on propose
    actions_autorisees: List[str]    # Ce qu'on peut faire
    actions_interdites: List[str]    # Ce qu'on NE DOIT PAS faire
    raison: str                # Pourquoi cette décision
    timestamp: str = datetime.now().isoformat()

@dataclass
class ActionRecommandee:
    """Représente une action"""
    nom: str                   # "renvoi_avec_justificatif"
    description: str           # Description lisible
    est_autorisee: bool        # True ou False