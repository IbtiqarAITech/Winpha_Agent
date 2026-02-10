import json
from pathlib import Path

from engine.workflow_runner import run_workflow_batch


def test_run_workflow_batch_creates_output_file(tmp_path: Path):
    input_payload = [
        {
            "id_rejet": "R900",
            "type": "RO",
            "organisme": "CPAM",
            "code_rejet": "201",
            "libelle": "Droits non ouverts",
            "id_facture": "F900",
            "id_patient": "P900",
            "historique_renvois": 0,
        }
    ]
    input_path = tmp_path / "input.json"
    output_path = tmp_path / "out.json"
    input_path.write_text(json.dumps(input_payload), encoding="utf-8")

    plans = run_workflow_batch(str(input_path), str(output_path))

    assert len(plans) == 1
    assert output_path.exists()

    saved = json.loads(output_path.read_text(encoding="utf-8"))
    assert saved[0]["id_rejet"] == "R900"
    assert saved[0]["resultat"]["famille"] == "DROITS_FILIATION"
    assert "prochaine_action" in saved[0]["resultat"]
