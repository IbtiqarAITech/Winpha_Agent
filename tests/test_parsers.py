import json
import csv
from pathlib import Path
import pytest
from engine.parsers import JSONParser, CSVParser, EDIParser, APIParser, ParserFactory, exporter_json


# Tests JSONParser
def test_json_parser_fichier():
    """Test JSONParser avec un fichier"""
    parser = JSONParser()
    json_path = Path(__file__).parent.parent / "data" / "rejets_exemples.json"
    
    rejets = parser.parse(str(json_path))
    
    assert len(rejets) > 0
    assert rejets[0]["id_rejet"] == "R001"
    assert rejets[0]["type"] in ["RO", "AMC"]


def test_json_parser_string():
    """Test JSONParser avec une chaîne JSON"""
    parser = JSONParser()
    json_string = '''[
        {"id_rejet": "R001", "type": "RO", "organisme": "CPAM", "code_rejet": "201", 
         "libelle": "Test", "id_facture": "F001", "id_patient": "P001", "historique_renvois": 0}
    ]'''
    
    rejets = parser.parse(json_string)
    
    assert len(rejets) == 1
    assert rejets[0]["id_rejet"] == "R001"


# Tests CSVParser
def test_csv_parser():
    """Test CSVParser avec un fichier CSV créé à la volée"""
    parser = CSVParser()
    
    # Créer un fichier CSV de test
    csv_path = Path(__file__).parent / "test_rejets.csv"
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'id_rejet', 'type', 'organisme', 'code_rejet', 'libelle',
            'id_facture', 'id_patient', 'historique_renvois'
        ])
        writer.writeheader()
        writer.writerow({
            'id_rejet': 'R001',
            'type': 'RO',
            'organisme': 'CPAM',
            'code_rejet': '201',
            'libelle': 'Droits non ouverts',
            'id_facture': 'F001',
            'id_patient': 'P001',
            'historique_renvois': '0'
        })
    
    try:
        rejets = parser.parse(str(csv_path))
        
        assert len(rejets) == 1
        assert rejets[0]["id_rejet"] == "R001"
        assert rejets[0]["type"] == "RO"
    finally:
        csv_path.unlink()  # Nettoyer


# Tests EDIParser
def test_edi_parser():
    """Test EDIParser avec un contenu EDI"""
    parser = EDIParser()
    
    edi_content = """HDR|FIC_REJET|20260209|CPAM75
DTL|R001|F001|P001|201|Droits non ouverts|RO
DTL|R002|F002|P002|202|Patient non assuré|RO
FIN|2"""
    
    rejets = parser.parse(edi_content)
    
    assert len(rejets) == 2
    assert rejets[0]["id_rejet"] == "R001"
    assert rejets[0]["code_rejet"] == "201"
    assert rejets[1]["id_rejet"] == "R002"


def test_edi_parser_fichier():
    """Test EDIParser avec un fichier EDI"""
    parser = EDIParser()
    
    # Créer un fichier EDI de test
    edi_path = Path(__file__).parent / "test_rejet.edi"
    with open(edi_path, 'w', encoding='utf-8') as f:
        f.write("""HDR|FIC_REJET|20260209|CPAM75
DTL|R001|F001|P001|201|Droits non ouverts|RO
FIN|1""")
    
    try:
        rejets = parser.parse(str(edi_path))
        assert len(rejets) == 1
        assert rejets[0]["code_rejet"] == "201"
    finally:
        edi_path.unlink()


# Tests APIParser
def test_api_parser_liste():
    """Test APIParser avec une liste directe"""
    parser = APIParser()
    
    api_response = [
        {"id_rejet": "R001", "type": "RO", "organisme": "CPAM", "code_rejet": "201",
         "libelle": "Droits non ouverts", "id_facture": "F001", "id_patient": "P001",
         "historique_renvois": 0}
    ]
    
    rejets = parser.parse(api_response)
    assert len(rejets) == 1


def test_api_parser_dict_avec_clé_rejets():
    """Test APIParser avec dict et clé 'rejets'"""
    parser = APIParser()
    
    api_response = {
        "rejets": [
            {"id_rejet": "R001", "type": "RO", "organisme": "CPAM", "code_rejet": "201",
             "libelle": "Test", "id_facture": "F001", "id_patient": "P001", "historique_renvois": 0}
        ]
    }
    
    rejets = parser.parse(api_response)
    assert len(rejets) == 1
    assert rejets[0]["id_rejet"] == "R001"


def test_api_parser_dict_avec_clé_data():
    """Test APIParser avec dict et clé 'data'"""
    parser = APIParser()
    
    api_response = {
        "data": [
            {"id_rejet": "R002", "type": "AMC", "organisme": "AESIO", "code_rejet": "302",
             "libelle": "Bordereau invalide", "id_facture": "F004", "id_patient": "P004",
             "historique_renvois": 0}
        ]
    }
    
    rejets = parser.parse(api_response)
    assert len(rejets) == 1
    assert rejets[0]["id_rejet"] == "R002"


# Tests ParserFactory
def test_parser_factory_json():
    """Test ParserFactory avec JSON"""
    json_str = '[{"id_rejet": "R001", "type": "RO", "organisme": "CPAM", "code_rejet": "201", "libelle": "Test", "id_facture": "F001", "id_patient": "P001", "historique_renvois": 0}]'
    rejets = ParserFactory.parse(json_str, "json")
    
    assert len(rejets) == 1
    assert rejets[0]["id_rejet"] == "R001"


def test_parser_factory_edi():
    """Test ParserFactory avec EDI"""
    edi_str = """HDR|FIC_REJET|20260209|CPAM
DTL|R001|F001|P001|201|Droits non ouverts|RO
FIN|1"""
    rejets = ParserFactory.parse(edi_str, "edi")
    
    assert len(rejets) == 1


def test_parser_factory_format_invalide():
    """Test que ParserFactory lève une erreur pour un format invalide"""
    with pytest.raises(ValueError, match="Format.*non supporté"):
        ParserFactory.get_parser("format_invalide")


# Tests exporter_json
def test_exporter_json():
    """Test export en JSON"""
    rejets = [
        {"id_rejet": "R001", "type": "RO", "organisme": "CPAM", "code_rejet": "201",
         "libelle": "Test", "id_facture": "F001", "id_patient": "P001", "historique_renvois": 0,
         "date_rejet": "2026-02-09", "famille_attendue": "DROITS", "raison_attendue": "Test"}
    ]
    
    output_path = Path(__file__).parent / "test_output.json"
    
    try:
        exporter_json(rejets, str(output_path))
        
        assert output_path.exists()
        
        with open(output_path, 'r', encoding='utf-8') as f:
            loaded = json.load(f)
        
        assert len(loaded) == 1
        assert loaded[0]["id_rejet"] == "R001"
    finally:
        if output_path.exists():
            output_path.unlink()
