# POC — Agent IA de traitement des rejets RO / AMC (Winpharma)

## 1. Objectif du POC

Ce POC a pour but de **prouver la capacité de raisonnement métier** d'un agent logiciel chargé de traiter les rejets de facturation en officine.

### Hors périmètre du POC

Il ne cherche **PAS** à :
- ✗ S'intégrer techniquement à Winpharma
- ✗ Renvoyer des factures automatiquement
- ✗ Remplacer le pharmacien

### Dans le périmètre du POC

Il cherche **UNIQUEMENT** à démontrer que :
- ✓ Les rejets sont bien compris
- ✓ Les décisions sont cohérentes
- ✓ Les actions proposées sont sûres
- ✓ Tout est traçable et explicable

---

## 2. Problème métier réel

### Contexte

Une pharmacie télétransmet des factures :
- au **Régime Obligatoire (RO)** – Sécurité sociale
- aux **complémentaires santé (AMC)** – mutuelles

Une partie de ces factures est **rejetée**.

### Situation actuelle

Le traitement des rejets est :
- 🔴 Manuel et répétitif
- 🔴 Peu tracé et source d'erreurs
- 🔴 Causant des blocages financiers inutiles

Les messages de rejet sont souvent :
- Techniques et incomplets
- Ambigus et différents selon l'organisme

👉 **Résultat** : perte de temps, stress, renvois inutiles, boucles de rejet.

---

## 3. Principe du POC (métaphore simple)

Ce POC est **un atelier de tri**, **pas une usine automatique**.

**Flux simple :**
1. Les rejets entrent
2. L'agent les observe
3. Il explique ce qu'il voit
4. Il dit ce qu'il faudrait faire
5. Il dit aussi ce qu'il **ne doit PAS** faire

⚠️ L'agent **ne touche jamais directement aux factures**.

---

## 4. Périmètre fonctionnel du POC

### Ce que le POC FAIT ✓

- ✓ Lire une liste de rejets simulés
- ✓ Construire un objet métier `Rejet`
- ✓ Classer chaque rejet dans une **famille métier**
- ✓ Appliquer des règles de sécurité strictes
- ✓ Produire une décision claire et justifiée
- ✓ Tracer toutes les décisions dans un journal d'audit

### Ce que le POC NE FAIT PAS ✗

- ✗ Connexion Winpharma
- ✗ Renvoi réel de facture
- ✗ Modification des données patient
- ✗ Messages envoyés (patient / organisme)
- ✗ Intelligence artificielle avancée (pas d'IA générative)

---

## 5. Architecture du projet

```
poc-rejets-winpharma/
│
├── README.md
├── requirements.txt
│
├── data/
│   └── rejets_exemples.json
│
├── engine/
│   ├── __init__.py
│   ├── models.py          # Objets métier
│   ├── parsers.py         # Parseurs multi-formats (JSON/CSV/EDI/API)
│   ├── simulation.py      # Workflow de validation + export
│   └── analytics.py       # Exploration qualité et risque de renvoi
│
├── audit/
│   └── audit.log          # Journal d'audit (append-only)
│
├── output/
│   └── decisions.json     # Résultat final
│
└── main.py                # Point d'entrée / orchestrateur
```

---

## 6. Description détaillée des composants

### 6.1 `data/rejets_exemples.json`

**Rôle** : Données d'entrée du POC (rejets simulés)

Chaque rejet représente **un retour RO ou AMC réel**, simplifié. C'est la **matière première**.

**Exemple de structure :**

```json
{
  "id_rejet": "R001",
  "type": "RO",
  "organisme": "CPAM",
  "code_rejet": "201",
  "libelle": "Droits non ouverts",
  "id_facture": "F123",
  "id_patient": "P456",
  "historique_renvois": 0
}
```

### 6.2 `engine/models.py` — Le langage métier

**Objectif** : Définir les objets métier fondamentaux

**Contient :**
- `Rejet` – Un rejet brut depuis RO/AMC
- `Decision` – La décision de l'agent
- `ActionRecommandee` – L'action à proposer

⚠️ **Règle fondamentale** : Aucune logique métier ici. Uniquement des structures claires et explicites.

> **Pourquoi c'est critique** : Si le langage métier est mauvais, tout le système est faux.

### 6.3 `engine/classifier.py` — La qualification métier

**Rôle** : Traduire un rejet brut en **famille métier**

**Familles métier du POC :**
- `DROITS` – Problème de droits du patient
- `ORGANISME` – Problème administratif avec RO/AMC
- `PRESCRIPTION` – Dépassement de délai
- `TECHNIQUE` – Erreur de format/transmission
- `INCONNU` – Impossible à classer

**Approche** : Volontairement simple et **déterministe** (pas de magie IA)

### 6.4 `engine/rules.py` — Les garde-fous non négociables

**Rôle** : Contenir les règles strictes, sans interprétation

**Exemples de règles :**
- 🔴 Interdiction de renvoi si information manquante
- 🔴 Anti-doublon : pas 2 renvois identiques
- 🔴 Blocage après N rejets identiques
- 🔴 Arrêt automatique en cas de boucle

> **Métaphore** : Ce sont les **freins et les airbags**, pas le moteur.

Ces règles ont **priorité absolue** sur toute décision.

### 6.5 `engine/decision.py` — Le cerveau métier

**Rôle** : Produire une décision finale

**Entrées :**
- Classification (famille)
- Règles applicables
- Contexte du rejet

**Sortie : `Decision` contenant :**
- Statut métier (ex: "À rédiscuter avec l'organisme")
- Action recommandée (ex: "Renvoyer avec justificatif")
- Action **interdite** (ce qu'on ne doit PAS faire)
- Raison explicite et lisible

⚠️ **Règle critique** : Aucune décision sans justification.

### 6.6 `audit/audit.log` — Journal d'audit

**Format** : Fichier append-only (on ajoute, on ne modifie pas)

**Chaque ligne trace :**
```
[timestamp] | état_avant | état_après | décision | raison
```

**Objectif :**
- 📋 Audit complet
- 🔍 Compréhension du parcours
- ↩️ Rollback futur si nécessaire

### 6.7 `output/decisions.json` — Résultat final

**Format** : Fichier JSON lisible par humain

**Contient pour chaque rejet :**
- Sa famille métier
- Son statut
- La décision proposée
- La raison
- La prochaine action

C'est le **tableau de bord opérationnel** du POC.

**Exemple :**

```json
{
  "id_rejet": "R001",
  "famille": "DROITS",
  "statut": "À rédiscuter",
  "decision": "Renvoyer avec preuve de droits",
  "raison": "Code 201 = droits non ouverts. Demander à patient.",
  "actions_autorisees": ["renvoi_avec_justificatif"],
  "actions_interdites": ["renvoi_automatique"],
  "timestamp": "2026-02-09T14:32:00Z"
}
```

### 6.8 `main.py` — Orchestrateur

**Rôle** : Diriger l'exécution

**Responsabilités :**
1. Charger les rejets depuis `rejets_exemples.json`
2. Appeler le moteur de décision (`decision.py`)
3. Sauvegarder les résultats dans `decisions.json`
4. Enregistrer chaque étape dans `audit.log`

⚠️ **Aucune logique métier ici** – C'est de l'orchestration pure.

---

## 7. Règles fondamentales du POC

| Règle | Justification |
|-------|--------------|
| Une décision = une raison écrite | Traçabilité et compréhension |
| Si doute → statut "À arbitrer" | Éviter les erreurs |
| Jamais de renvoi automatique | Sécurité absolue |
| Pas de renvoi si pièce manquante | Éviter les boucles infinies |
| **Tout est traçable** | Audit pour la CNIL / CFT |
| **Les règles bloquantes ont priorité** | Les freins avant l'accélérateur |

---

## 8. Critères de réussite du POC

Le POC est **réussi** si :

✓ On peut ouvrir et lire `decisions.json`

✓ Pour **chaque rejet**, on comprend :
- Pourquoi il est classé dans cette famille
- Ce qu'il faut faire
- Ce qu'il **ne doit PAS** faire

✓ **Aucune action dangereuse** n'est proposée

✓ Le journal d'audit permet de **rejouer chaque décision**

> Si ces critères sont remplis, le raisonnement métier est **validé**.

---

## 9. Ce que ce POC prépare pour la suite

Ce POC **pose les fondations** pour :

- 🔵 Intégration Winpharma (API ou alternative)
- 🔵 Assistance IA à la classification (LLM)
- 🔵 Automatisation partielle et sécurisée
- 🔵 Reporting quotidien
- 🔵 Gestion des relances

⚠️ **Rien de tout cela n'est dans le POC.**

---

## 10. Philosophie finale

### Priorités du projet

Ce projet place en **1er, 2e et 3e** :

1. **🔒 Sécurité** – Aucune action dangereuse
2. **📋 Traçabilité** – Chaque décision est loggée
3. **🧠 Compréhension métier** – Pas de magie, de l'explicable

### Principe fondateur

> **Avant d'automatiser, on doit comprendre et expliquer.**

C'est la **seule approche acceptable** en facturation santé.

---

## 11. Points de contact et maintenance

- **Responsable métier** : [À remplir]
- **Responsable technique** : [À remplir]
- **Dernière mise à jour** : 2026-02-09

---

## Prochaines étapes

Pour faire évoluer le POC :

1. ✏️ Écrire **`models.py` complet** (aligné avec ce README)
2. 📝 Implémenter **`classifier.py`**
3. 🛑 Ajouter **`rules.py`** avec les garde-fous
4. 🧠 Coder **`decision.py`** (cœur du moteur)
5. 🔄 Tester le flux complet dans **`main.py`**

**Commande de démarrage :**
```bash
python main.py
```

Qui génère :
- `output/decisions.json`
- `audit/audit.log` (mis à jour)



## Annexe A — Restructuration architecture (mission client)

Le moteur opérationnel est désormais centré sur `engine/workflow.py` pour couvrir les besoins client de fiabilité, sécurité et performance :

- **Classification métier** en 4 familles prioritaires : droits/filiation, organisme, prescription, technique.
- **Priorisation opérationnelle** en P1/P2/P3/P4 avec blocage automatique du renvoi en attente de pièces/clarification.
- **Garde-fous obligatoires** intégrés : anti-doublon, arrêt des boucles (>=3 rejets), stop renvoi technique sans progrès, arbitrage forcé.
- **Audit trail structuré** avec entrées avant/après (champ, raison, horodatage, id facture/rejet).
- **Rollback** via reconstitution des valeurs antérieures à partir du patch d'audit.
- **Templates de messages** patient et organisme conformes au périmètre métier.

Ce design permet un traitement autonome tout en conservant des limites strictes pour éviter les renvois dangereux ou inutiles.

## 12. Commandes pour tester et exécuter le workflow

### Pré-requis
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Lancer les tests
```bash
pytest -q
```

### Exécuter le workflow sur un lot de rejets
```bash
python -m engine.workflow_runner --input data/rejets_exemples.json --output output/workflow_decisions.json
```

### Vérifier rapidement la sortie
```bash
python -c "import json; d=json.load(open('output/workflow_decisions.json', encoding='utf-8')); print('Nombre de rejets traités:', len(d)); print('Exemple première décision:', d[0]['resultat']['statut'])"
```

---

## 7. Scénario réel "grande base factures" + workflow détaillé + dashboard temps réel

Le module `engine/real_scenario.py` ajoute un **cas d'usage proche production** pour simuler un volume massif, expliquer le fonctionnement par sous-bloc, puis monitorer le traitement en continu.

### Sous-bloc A — Génération d'une base volumineuse

**But :** reproduire une pharmacie multi-organismes avec beaucoup de factures et un pourcentage réaliste de rejets.

**Entrées :**
- `num_invoices` (ex: 10 000)
- `rejection_ratio` (ex: 18%)
- `seed` (reproductibilité)

**Sorties :**
- `factures[]` : base facturation simulée (montants, patients, dates, organisme)
- `rejets[]` : événements de rejet enrichis (historique, pièces manquantes, signaux de boucle)

**Comment ça fonctionne :**
1. Création d'identifiants facture/patient réalistes.
2. Répartition RO/AMC et organismes (CPAM, MGEN, ALMERYS, ...).
3. Injection de motifs de rejet fréquents (`201`, `302`, `500`, ...).
4. Ajout de facteurs de risque utiles au workflow (historique, attente organisme, etc.).

### Sous-bloc B — Exécution workflow par lot glissant

**But :** traiter un flux important sans attendre la fin complète du lot.

**Mécanisme :**
- Les rejets sont découpés en **batches** (`batch_size`).
- Chaque rejet passe dans `RejetWorkflowEngine.process_rejet`.
- Après chaque batch, un snapshot KPI est calculé.

**KPI calculés à chaque snapshot :**
- volumétrie traitée (`processed/total`)
- nombre de dossiers "prêts à renvoyer"
- nombre de dossiers bloqués (arbitrage)
- dossiers en attente patient / organisme
- top 3 organismes les plus contributeurs

### Sous-bloc C — Dashboard de monitoring temps réel

Le dashboard est rendu en console par `render_console_dashboard(snapshot)`.

Exemple de lecture opérationnelle :
- si "Bloqués à arbitrer" monte vite → escalade métier immédiate,
- si "Attente organisme" est dominant → besoin de relance concentrée,
- si "Prêts à renvoyer" est élevé → prioriser l'équipe de correction/renvoi.

### Lancer le scénario complet

```bash
python -m engine.real_scenario
```

Fichiers produits :
- `output/scenario_factures_massif.json`
- `output/dashboard_snapshots.json`

Vous pouvez aussi piloter les paramètres depuis Python :

```python
from engine.real_scenario import export_scenario_and_dashboard

export_scenario_and_dashboard(
    output_dir="output",
    num_invoices=20000,
    rejection_ratio=0.22,
    batch_size=500,
)
```

---

## 13. Commandes complètes (application + dashboard GUI + tests)

### Installation
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 1) Lancer le workflow standard (lot JSON exemple)
```bash
python -m engine.workflow_runner \
  --input data/rejets_exemples.json \
  --output output/workflow_decisions.json
```

### 2) Lancer la simulation massive en console (centaines/milliers de factures)
```bash
python -m engine.real_scenario
```

Fichiers générés:
- `output/scenario_factures_massif.json`
- `output/dashboard_snapshots.json`
- `output/workflow_decisions_massif.json`

### 3) Lancer le Dashboard GUI Streamlit temps réel
```bash
streamlit run app_streamlit.py
```

Puis ouvrir l'URL affichée par Streamlit (par défaut: `http://localhost:8501`).

### 4) Lancer tous les tests
```bash
pytest -q
```

### 5) Lancer uniquement les tests du scénario massif
```bash
pytest -q tests/test_real_scenario.py
```

---

## 14. Pipeline factures synthétiques en base + agent IA/LLM + JSON protocole

Cette extension ajoute un **pipeline automatique complet** :
1. génération de factures fictives mais cohérentes,
2. stockage en base SQLite,
3. extraction IA/LLM vers objets JSON au format du projet,
4. passage dans le workflow de qualification existant.

### Composants
- `engine/synthetic_invoices.py` : génération et persistance SQLite des factures.
- `engine/llm_agent.py` : agent d'extraction structuré vers le protocole `Rejet`.
- `engine/synthetic_pipeline.py` : orchestration de bout en bout.

### Commande complète (E2E)
```bash
python -m engine.synthetic_pipeline \
  --db output/synthetic_invoices.db \
  --count 1500 \
  --seed 42 \
  --extracted-output output/extracted_rejets_from_invoices.json \
  --workflow-output output/workflow_decisions_from_invoices.json
```

### Fichiers produits
- Base SQLite : `output/synthetic_invoices.db`
- JSON extrait par l'agent : `output/extracted_rejets_from_invoices.json`
- Décisions workflow : `output/workflow_decisions_from_invoices.json`

### Lancer les tests de ce pipeline
```bash
pytest -q tests/test_synthetic_pipeline.py
```

### Astuce observabilité (showcase + diagramme blocs)

Pour suivre toute l'exécution de bout en bout, la pipeline génère maintenant :
- une **trace JSON horodatée** (`--trace-output`) avec les stages, statuts, durées et compteurs,
- un **diagramme Mermaid** (`--diagram-output`) montrant la connexion entre chaque bloc.

Commande exemple :
```bash
python -m engine.synthetic_pipeline \
  --db output/synthetic_invoices.db \
  --count 1000 \
  --extracted-output output/extracted_rejets_from_invoices.json \
  --workflow-output output/workflow_decisions_from_invoices.json \
  --trace-output output/pipeline_trace.json \
  --diagram-output output/pipeline_diagram.mmd
```

Le dashboard Streamlit affiche aussi le diagramme showcase et la dernière trace si le fichier `output/pipeline_trace.json` est présent.

### Flowchart détaillé (exécution complète + entrées/sorties)

Le fichier `--diagram-output` contient désormais un **flowchart détaillé** de toute l'application, avec:
- le code appelé à chaque bloc (`synthetic_invoices.py`, `llm_agent.py`, `workflow_runner.py`, `pipeline_observability.py`, `app_streamlit.py`),
- les **entrées** (arguments CLI) et les **sorties** (DB/JSON/dashboard),
- la connexion de bout en bout entre génération, extraction, workflow et visualisation.

Astuce: ouvrez `output/pipeline_diagram.mmd` dans un viewer Mermaid pour un rendu showcase en présentation.

### Data Flow Diagram (DFD) — comportement d'exécution

Un DFD Mermaid est disponible pour expliquer le comportement de l'application complète:
- **Entités externes** : utilisateur / CLI,
- **Processus** : génération, persistance DB, extraction agent, workflow, observabilité, visualisation,
- **Data stores** : SQLite + JSON d'extraction + JSON décisions + trace + diagramme.

Le DFD est visible dans `app_streamlit.py` (section showcase) et peut être exporté via les utilitaires de `engine/pipeline_observability.py`.

---

## 15. Architecture cible pour flux PDF entrant (agent IA spécialisé, sans perte)

### Objectif
Intégrer des **factures PDF réelles** en garantissant :
- extraction intelligente (agent IA spécialisé),
- traçabilité complète,
- **zéro perte d'information** (conservation binaire + hash + provenance des champs).

### Architecture proposée (rétablie)

**Bloc A — Intake & Archivage PDF (sans perte)**
- Entrée : PDFs déposés par opérateur ou batch scheduler.
- Action : copie binaire immuable des PDFs + calcul SHA256.
- Sortie : `archive/` + métadonnées (`sha256`, taille, nom source).

**Bloc B — Agent IA/OCR d'extraction**
- Entrée : bytes PDF archivés + texte OCR/PDF.
- Action : extraction des champs (facture, patient, organisme, montant, dates, flux).
- Sortie : structure enrichie avec **confiance** + **anchors** (page, positions, snippet).

**Bloc C — Validation & normalisation protocole projet**
- Entrée : champs extraits.
- Action : mapping strict vers le JSON normalisé utilisé par le workflow actuel.
- Sortie : objets `rejet_payload` exploitables directement par `workflow_runner`.

**Bloc D — Classification et workflow métier**
- Entrée : objets normalisés.
- Action : qualification/priorisation/décision via moteur existant.
- Sortie : décisions, alertes, actions recommandées.

**Bloc E — Monitoring / Audit / DFD**
- Entrée : événements des blocs A→D.
- Action : traces d'exécution + diagrammes de flux.
- Sortie : `pipeline_trace.json`, `pipeline_diagram.mmd` et DFD de référence.

### Module ajouté
- `engine/pdf_pipeline.py`
  - `SpecializedPdfExtractionAgent` : agent spécialisé PDF (extensible OCR/LLM),
  - `process_pdf_batch(...)` : ingestion + extraction + classification + payload protocole,
  - `build_pdf_architecture_dfd()` : DFD Mermaid dédié au flux PDF.

### Commande type (flux PDF)
```bash
python - <<'PY'
from engine.pdf_pipeline import process_pdf_batch

process_pdf_batch(
    pdf_paths=["input/invoice1.pdf", "input/invoice2.pdf"],
    archive_dir="output/pdf_archive",
    extracted_output_json="output/pdf_extracted_payloads.json",
)
PY
```

### Garantie "sans perte" implémentée
- conservation des bytes source,
- hash SHA256 pour intégrité,
- archive immuable horodatable,
- provenance par champ (anchors) dans l'output JSON.

### Suivi sessionnel des modèles (style autolog MLflow)

Pour suivre les performances des modèles d'extraction à chaque session (latence, confiance, fallback, risque d'hallucination),
la pipeline exporte automatiquement une trace dédiée :
- `output/model_session_trace.json`

Commande :
```bash
python -m engine.synthetic_pipeline \
  --db output/synthetic_invoices.db \
  --count 1000 \
  --extracted-output output/extracted_rejets_from_invoices.json \
  --workflow-output output/workflow_decisions_from_invoices.json \
  --trace-output output/pipeline_trace.json \
  --diagram-output output/pipeline_diagram.mmd \
  --model-trace-output output/model_session_trace.json
```

Le dashboard Streamlit affiche ensuite :
- le résumé de session modèle,
- la table détaillée des événements (stage, latence, confiance, fallback, hallucination_risk).

---

## 16. AgentOps KPI Tracking + SQL + Dashboard complet

Cette section introduit une couche complète de monitoring AgentOps pour suivre performances, sécurité, coûts, mentoring et valeur business.

### 16.1 Schéma SQL intégré

Le schéma SQL est versionné dans :
- `engine/agentops_schema.sql`

Tables créées :
- `agent_sessions`
- `agent_events`
- `tool_calls`
- `safety_incidents`
- `mentoring_goals`
- `user_feedback`

### 16.2 Couche logging / repository

Modules :
- `engine/agentops_db.py` : init DB + connexions SQLite.
- `engine/agentops_logger.py` : logging applicatif des sessions, événements, tools, safety, goals, feedback.

Fonction utile pour démo dashboard :
```python
from engine.agentops_logger import seed_agentops_demo_data
seed_agentops_demo_data("output/agentops.db", sessions=50)
```

### 16.3 Moteur KPI

Module :
- `engine/agentops_kpis.py`

KPIs calculés :
- Agent Performance & Autonomy,
- User Mentoring & Outcomes,
- Reliability & Safety,
- Cost & Efficiency,
- Business Value,
- AgentOps / MLOps (traces, versions modèle, prompt drift, retrieval quality).

Inclut les fenêtres temporelles L7/L30 et séries historiques.

### 16.4 API analytics

Module :
- `engine/agentops_api.py`

Endpoints :
- `GET /health`
- `GET /kpis/realtime?days=7`
- `GET /kpis/history?days=30`
- `GET /traces/session/<session_id>`

Lancer l'API :
```bash
python -m engine.agentops_api
```

### 16.5 Intégration pipeline existante

`engine/synthetic_pipeline.py` exporte désormais :
- `pipeline_trace.json`
- `pipeline_diagram.mmd`
- `model_session_trace.json`
- `agentops.db`

Commande complète :
```bash
python -m engine.synthetic_pipeline \
  --db output/synthetic_invoices.db \
  --count 1000 \
  --extracted-output output/extracted_rejets_from_invoices.json \
  --workflow-output output/workflow_decisions_from_invoices.json \
  --trace-output output/pipeline_trace.json \
  --diagram-output output/pipeline_diagram.mmd \
  --model-trace-output output/model_session_trace.json \
  --agentops-db output/agentops.db
```

### 16.6 Dashboard Streamlit

`app_streamlit.py` expose maintenant des onglets :
- Agent Performance Dashboard
- Mentoring Outcomes Dashboard
- Cost & Efficiency Dashboard
- Safety & Drift Dashboard
- Business & ROI Dashboard
- Trace Viewer (timeline + tool-call waterfall)

avec filtres de fenêtre (L7/L30) et visualisations séries/funnel.
