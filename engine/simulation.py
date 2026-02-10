# engine/simulation.py
"""
SIMULATION COMPLÈTE : Workflow end-to-end
Démontre le système de transformation et validation de rejets
"""

from pathlib import Path
import json
from engine.parsers import ParserFactory, exporter_json
from engine.models import Rejet, FamilleRejet
from engine.analytics import build_exploration_report


def simulation_complete():
    """Simulation complète : charger → valider → afficher"""
    
    print("=" * 80)
    print("🔄 SIMULATION COMPLÈTE - WORKFLOW REJETS")
    print("=" * 80)
    print()
    
    # ÉTAPE 1 : CHARGER LES DONNÉES
    print("📥 ÉTAPE 1 : Chargement des données")
    print("-" * 80)
    
    json_path = Path("data/rejets_exemples.json")
    
    if not json_path.exists():
        print(f"❌ Fichier {json_path} non trouvé!")
        return
    
    print(f"Chargement depuis : {json_path}")
    rejets_bruts = ParserFactory.parse(str(json_path), "json")
    print(f"✅ {len(rejets_bruts)} rejets chargés\n")
    
    
    # ÉTAPE 2 : AFFICHER LES DONNÉES BRUTES
    print("📊 ÉTAPE 2 : Aperçu des données brutes")
    print("-" * 80)
    
    print(f"Format des données après parsing :")
    print(json.dumps(rejets_bruts[0], indent=2, ensure_ascii=False))
    print()
    
    
    # ÉTAPE 3 : VALIDER CHAQUE REJET
    print("✔️  ÉTAPE 3 : Validation des rejets")
    print("-" * 80)
    
    rejets_valides = []
    rejets_invalides = []
    
    for i, rejet_data in enumerate(rejets_bruts, 1):
        try:
            # Créer un objet Rejet (validation automatique en __post_init__)
            rejet = Rejet(**rejet_data)
            rejets_valides.append(rejet)
            
            print(f"  ✅ R{i:02d}: {rejet.id_rejet:10} | Type: {rejet.type:3} | "
                  f"Code: {rejet.code_rejet:3} | Famille: {rejet.famille_attendue}")
        
        except ValueError as e:
            rejets_invalides.append((rejet_data.get("id_rejet", "UNKNOWN"), str(e)))
            print(f"  ❌ R{i:02d}: {e}")
    
    print()
    print(f"Résumé validation:")
    print(f"  ✅ Valides   : {len(rejets_valides)}")
    print(f"  ❌ Invalides : {len(rejets_invalides)}")
    print()
    
    
    # ÉTAPE 4 : ANALYSE PAR FAMILLE
    print("📈 ÉTAPE 4 : Analyse par famille")
    print("-" * 80)
    
    familles_count = {}
    for rejet in rejets_valides:
        famille = rejet.famille_attendue or "NON_DÉFINIE"
        familles_count[famille] = familles_count.get(famille, 0) + 1
    
    print(f"Répartition par famille :")
    for famille in FamilleRejet:
        count = familles_count.get(famille.value, 0)
        percentage = (count / len(rejets_valides) * 100) if rejets_valides else 0
        bar = "█" * int(count / 2) if count > 0 else ""
        print(f"  {famille.value:15} : {count:2} rejets {bar} ({percentage:5.1f}%)")
    
    print()
    
    
    # ÉTAPE 5 : ANALYSE PAR TYPE
    print("🏷️  ÉTAPE 5 : Analyse par type (RO/AMC)")
    print("-" * 80)
    
    types_count = {}
    for rejet in rejets_valides:
        types_count[rejet.type] = types_count.get(rejet.type, 0) + 1
    
    for type_rejet in ["RO", "AMC"]:
        count = types_count.get(type_rejet, 0)
        percentage = (count / len(rejets_valides) * 100) if rejets_valides else 0
        print(f"  {type_rejet} : {count:2} rejets ({percentage:5.1f}%)")
    
    print()
    
    
    # ÉTAPE 6 : ANALYSE PAR CODE REJET
    print("🔢 ÉTAPE 6 : Top codes rejets (fréquence)")
    print("-" * 80)
    
    codes_count = {}
    for rejet in rejets_valides:
        key = f"{rejet.code_rejet} - {rejet.libelle[:30]}"
        codes_count[key] = codes_count.get(key, 0) + 1
    
    sorted_codes = sorted(codes_count.items(), key=lambda x: x[1], reverse=True)
    
    for code_info, count in sorted_codes[:10]:  # Top 10
        percentage = (count / len(rejets_valides) * 100)
        bar = "▪" * count
        print(f"  {code_info:40} : {count:2} ({percentage:5.1f}%) {bar}")
    
    print()
    
    
    # ÉTAPE 7 : ANALYSE PAR ORGANISME
    print("🏢 ÉTAPE 7 : Rejets par organisme")
    print("-" * 80)
    
    organismes_count = {}
    for rejet in rejets_valides:
        organismes_count[rejet.organisme] = organismes_count.get(rejet.organisme, 0) + 1
    
    for organisme, count in sorted(organismes_count.items(), key=lambda x: x[1], reverse=True):
        percentage = (count / len(rejets_valides) * 100)
        print(f"  {organisme:20} : {count:2} rejets ({percentage:5.1f}%)")
    
    print()
    
    
    # ÉTAPE 8 : EXPORT EN JSON
    print("💾 ÉTAPE 8 : Export des résultats")
    print("-" * 80)
    
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    
    # Convertir les objets Rejet en dicts
    rejets_dicts = [
        {
            "id_rejet": r.id_rejet,
            "type": r.type,
            "organisme": r.organisme,
            "code_rejet": r.code_rejet,
            "libelle": r.libelle,
            "id_facture": r.id_facture,
            "id_patient": r.id_patient,
            "historique_renvois": r.historique_renvois,
            "date_rejet": r.date_rejet,
            "famille_attendue": r.famille_attendue,
            "raison_attendue": r.raison_attendue
        }
        for r in rejets_valides
    ]
    
    # Export 1 : Tous les rejets
    output_path_1 = output_dir / "simulation_rejets_valides.json"
    exporter_json(rejets_dicts, str(output_path_1))
    print(f"✅ Rejets valides exportés : {output_path_1}")
    
    # Export 2 : Statistiques
    stats = {
        "total_rejets": len(rejets_bruts),
        "rejets_valides": len(rejets_valides),
        "rejets_invalides": len(rejets_invalides),
        "par_famille": familles_count,
        "par_type": types_count,
        "par_organisme": organismes_count,
        "date_export": Path(json_path).stat().st_mtime
    }
    
    output_path_2 = output_dir / "simulation_statistiques.json"
    with open(output_path_2, 'w', encoding='utf-8') as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)
    print(f"✅ Statistiques exportées : {output_path_2}")
    
    print()


    # ÉTAPE 8B : EXPLORATION ET RISQUE
    print("🧭 ÉTAPE 8B : Exploration qualité & risque")
    print("-" * 80)

    exploration_report = build_exploration_report(rejets_dicts)
    risk_distribution = exploration_report["renvoi_risk_distribution"]
    print(
        f"Risque de boucle renvoi -> faible: {risk_distribution['faible']}, "
        f"moyen: {risk_distribution['moyen']}, élevé: {risk_distribution['élevé']}"
    )

    quality = exploration_report["data_quality"]
    print(
        f"Qualité données -> champs manquants: {len(quality['missing_required_fields'])}, "
        f"factures dupliquées: {len(quality['duplicate_factures'])}, "
        f"patients dupliqués: {len(quality['duplicate_patients'])}"
    )

    output_path_3 = output_dir / "simulation_exploration.json"
    with open(output_path_3, 'w', encoding='utf-8') as f:
        json.dump(exploration_report, f, indent=2, ensure_ascii=False)
    print(f"✅ Rapport d'exploration exporté : {output_path_3}")

    print()

    # ÉTAPE 9 : RÉSUMÉ FINAL
    print("=" * 80)
    print("📋 RÉSUMÉ FINAL")
    print("=" * 80)
    
    print(f"""
    Total rejets traités    : {len(rejets_bruts)}
    ✅ Rejets valides       : {len(rejets_valides)} ({len(rejets_valides)/len(rejets_bruts)*100:.1f}%)
    ❌ Rejets invalides     : {len(rejets_invalides)} ({len(rejets_invalides)/len(rejets_bruts)*100:.1f}%)
    
    Famille dominante       : {max(familles_count, key=familles_count.get)}
    Type dominant           : {max(types_count, key=types_count.get)}
    Organisme dominant      : {max(organismes_count, key=organismes_count.get)}
    
    Fichiers générés        :
      • {output_path_1}
      • {output_path_2}
      • {output_path_3}
    """)
    
    print("=" * 80)
    print("✅ SIMULATION COMPLÈTEMENT TERMINÉE!")
    print("=" * 80)


if __name__ == "__main__":
    simulation_complete()
