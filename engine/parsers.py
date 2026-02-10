# engine/parsers.py

from abc import ABC, abstractmethod
from typing import List, Dict, Any
import json
import csv
from pathlib import Path
from datetime import datetime


class ParserBase(ABC):
    """Classe de base pour tous les parsers"""
    
    @abstractmethod
    def parse(self, source: Any) -> List[Dict[str, Any]]:
        """
        Parse la source et retourne une liste de rejets
        
        Returns:
            List[Dict]: Liste de rejets au format standard JSON
        """
        pass
    
    def _normaliser_rejet(self, rejet: Dict) -> Dict[str, Any]:
        """
        Normalise un rejet vers le format standard
        Override cette méthode si besoin de traitement spécial
        """
        return {
            "id_rejet": rejet.get("id_rejet"),
            "type": rejet.get("type"),
            "organisme": rejet.get("organisme"),
            "code_rejet": rejet.get("code_rejet"),
            "libelle": rejet.get("libelle"),
            "id_facture": rejet.get("id_facture"),
            "id_patient": rejet.get("id_patient"),
            "historique_renvois": int(rejet.get("historique_renvois", 0)),
            "date_rejet": rejet.get("date_rejet"),
            "famille_attendue": rejet.get("famille_attendue"),
            "raison_attendue": rejet.get("raison_attendue"),
            "date_soins": rejet.get("date_soins"),
            "date_facturation": rejet.get("date_facturation"),
            "id_beneficiaire": rejet.get("id_beneficiaire"),
            "piece_manquante": rejet.get("piece_manquante", False),
            "attente_organisme": rejet.get("attente_organisme", False),
            "deja_acceptee": rejet.get("deja_acceptee", False),
            "deja_renvoyee_sans_changement": rejet.get("deja_renvoyee_sans_changement", False),
            "historique_rejets": int(rejet.get("historique_rejets", rejet.get("historique_renvois", 0))),
            "renvois_techniques_sans_progres": int(rejet.get("renvois_techniques_sans_progres", 0)),
            "motif_identique_apres_correction": rejet.get("motif_identique_apres_correction", False),
        }


class JSONParser(ParserBase):
    """Parser pour fichiers JSON"""
    
    def parse(self, source: str) -> List[Dict[str, Any]]:
        """
        Parse un fichier JSON ou une chaîne JSON
        
        Args:
            source: Chemin vers fichier JSON ou chaîne JSON
        
        Returns:
            List[Dict]: Liste de rejets
        """
        if isinstance(source, str):
            # Essayer comme JSON string d'abord
            try:
                data = json.loads(source)
            except (json.JSONDecodeError, ValueError):
                # Essayer comme chemin de fichier
                try:
                    with open(source, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                except FileNotFoundError:
                    raise ValueError(f"'{source}' n'est ni un JSON valide ni un chemin de fichier existant")
        else:
            data = source
        
        return [self._normaliser_rejet(r) for r in data]


class CSVParser(ParserBase):
    """Parser pour fichiers CSV"""
    
    def parse(self, source: str, delimiter: str = ',') -> List[Dict[str, Any]]:
        """
        Parse un fichier CSV
        
        Args:
            source: Chemin vers fichier CSV
            delimiter: Délimiteur CSV (par défaut ',')
        
        Returns:
            List[Dict]: Liste de rejets
        """
        rejets = []
        
        with open(source, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter=delimiter)
            for row in reader:
                # CSV ne contient souvent que le strict nécessaire
                rejet = {
                    "id_rejet": row.get("id_rejet") or row.get("ID_REJET") or f"R_{datetime.now().timestamp()}",
                    "type": row.get("type") or row.get("TYPE", "RO"),
                    "organisme": row.get("organisme") or row.get("ORGANISME"),
                    "code_rejet": row.get("code_rejet") or row.get("CODE_REJET"),
                    "libelle": row.get("libelle") or row.get("LIBELLE"),
                    "id_facture": row.get("id_facture") or row.get("FACTURE"),
                    "id_patient": row.get("id_patient") or row.get("PATIENT"),
                    "historique_renvois": int(row.get("historique_renvois", 0)),
                    "date_rejet": row.get("date_rejet") or datetime.now().isoformat(),
                    "famille_attendue": row.get("famille_attendue"),
                    "raison_attendue": row.get("raison_attendue")
                }
                rejets.append(self._normaliser_rejet(rejet))
        
        return rejets


class EDIParser(ParserBase):
    """
    Parser pour fichiers EDI (Échange de Données Informatisées)
    Format CPAM simplifié
    """
    
    def parse(self, source: str) -> List[Dict[str, Any]]:
        """
        Parse un fichier EDI
        
        Format exemple:
        HDR|FIC_REJET|20260209|CPAM75
        DTL|R001|F001|P001|201|Droits non ouverts|RO
        DTL|R002|F002|P002|202|Patient non assuré|RO
        FIN|2
        
        Args:
            source: Chemin vers fichier EDI ou contenu
        
        Returns:
            List[Dict]: Liste de rejets
        """
        rejets = []
        lines = []
        
        # Déterminer si c'est un chemin ou du contenu
        if isinstance(source, str) and source.startswith("HDR"):
            lines = source.split('\n')
        else:
            try:
                with open(source, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
            except FileNotFoundError:
                raise ValueError(f"Fichier EDI non trouvé: {source}")
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            parts = line.split('|')
            
            if parts[0] == "HDR":
                # Header: HDR|type_fichier|date|organisme
                continue
            
            elif parts[0] == "DTL":
                # Détail: DTL|id_rejet|id_facture|id_patient|code|libelle|type
                rejet = {
                    "id_rejet": parts[1] if len(parts) > 1 else None,
                    "id_facture": parts[2] if len(parts) > 2 else None,
                    "id_patient": parts[3] if len(parts) > 3 else None,
                    "code_rejet": parts[4] if len(parts) > 4 else None,
                    "libelle": parts[5] if len(parts) > 5 else None,
                    "type": parts[6] if len(parts) > 6 else "RO",
                    "organisme": "CPAM",  # À obtenir du header ou mapper
                    "historique_renvois": 0,
                    "date_rejet": datetime.now().isoformat(),
                    "famille_attendue": None,
                    "raison_attendue": None
                }
                rejets.append(self._normaliser_rejet(rejet))
            
            elif parts[0] == "FIN":
                # Footer: FIN|nombre_rejets
                continue
        
        return rejets


class APIParser(ParserBase):
    """
    Parser pour données provenant d'une API
    (ex: réponse JSON d'une API CPAM)
    """
    
    def parse(self, source: Dict[str, Any] | str) -> List[Dict[str, Any]]:
        """
        Parse une réponse API
        
        Args:
            source: Dict de réponse API ou JSON string
        
        Returns:
            List[Dict]: Liste de rejets
        """
        if isinstance(source, str):
            data = json.loads(source)
        else:
            data = source
        
        # Tenter différentes structures API courantes
        if isinstance(data, list):
            rejets_data = data
        elif "rejets" in data:
            rejets_data = data["rejets"]
        elif "data" in data:
            rejets_data = data["data"]
        elif "result" in data:
            rejets_data = data["result"]
        else:
            rejets_data = [data]
        
        return [self._normaliser_rejet(r) for r in rejets_data]


class ParserFactory:
    """Usine pour sélectionner le bon parser"""
    
    PARSERS = {
        "json": JSONParser,
        "csv": CSVParser,
        "edi": EDIParser,
        "api": APIParser
    }
    
    @classmethod
    def get_parser(cls, format_type: str) -> ParserBase:
        """
        Retourne le parser approprié
        
        Args:
            format_type: "json", "csv", "edi", "api"
        
        Returns:
            ParserBase: Instance du parser
        """
        if format_type.lower() not in cls.PARSERS:
            raise ValueError(f"Format '{format_type}' non supporté. Disponibles: {list(cls.PARSERS.keys())}")
        
        return cls.PARSERS[format_type.lower()]()
    
    @classmethod
    def parse(cls, source: Any, format_type: str) -> List[Dict[str, Any]]:
        """
        Parse directement une source avec le bon format
        
        Args:
            source: La source à parser
            format_type: Type de format
        
        Returns:
            List[Dict]: Liste de rejets normalisés
        """
        parser = cls.get_parser(format_type)
        return parser.parse(source)


def exporter_json(rejets: List[Dict[str, Any]], output_path: str) -> None:
    """
    Exporte une liste de rejets en JSON
    
    Args:
        rejets: Liste de rejets
        output_path: Chemin du fichier de sortie
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(rejets, f, indent=2, ensure_ascii=False)
