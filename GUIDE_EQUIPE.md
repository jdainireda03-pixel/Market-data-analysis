# Guide de Répartition et Plan de Développement (Équipe de 2 personnes)

Ce document détaille le plan du projet **24. Plateforme d’Analyse des Tendances du Marché avec Visualisation et Alertes** ainsi que la répartition exacte du travail entre deux personnes afin de développer en parallèle sans conflits.

---

## 1. Rappel des Exigences & Scénario de Validation

- **Exigence 1 (Données & Qualité)** : Analyser **120 relevés quotidiens** pour **5 produits/actifs fictifs** (`ALPHA`, `BETA`, `GAMMA`, `DELTA`, `EPSILON`). Contrôler les prix, les dates, les volumes et détecter les **trous dans les séries** (jours manquants).
- **Exigence 2 (Variations & Moyennes Mobiles)** : Calculer les **variations** et les **moyennes mobiles** sur **5 observations (SMA 5)** et **10 observations (SMA 10)** ; définir explicitement le traitement d'une **valeur précédente nulle** (zéro ou manquante).
- **Exigence 3 (Détection de Signaux sans Doublons)** : Détecter les changements de position de la moyenne courte (`SMA 5`) par rapport à la moyenne longue (`SMA 10`) ; **enregistrer uniquement les nouveaux signaux** (un changement d'état, pas une répétition quotidienne).
- **Exigence 4 (Comparaison de Seuils & Export Illustré)** : Comparer les signaux sous **deux seuils** (ex. `0.0 %` et `0.5 %`) et **exporter un historique illustré** ; présenter les résultats comme une **analyse descriptive**.
- **Scénario de Validation obligatoire** :
  1. Une série trop courte (< 10 observations) **ne produit pas** de moyenne sur 10 valeurs (`None` / `NaN`).
  2. Deux jours consécutifs sans changement de signal **ne créent pas** deux alertes.

---

## 2. Architecture & Contrat d'Interface

Les deux membres partagent les structures définies dans `src/models.py` :
- `ValidationReport` : résultat du contrôle qualité par actif (trous de dates, prix invalides, volumes négatifs, etc.).
- `SignalEvent` : événement de croisement (`date`, `asset`, `signal_type`, `sma_short`, `sma_long`, `spread_pct`, `threshold`).
- `ThresholdComparison` : résumé comparatif entre deux seuils pour l'analyse descriptive.

Ne modifiez `src/models.py` qu'en accord avec votre binôme.

---

## 3. Répartition des Tâches

### 👤 Personne A — Données, Validation, Calcul Formels & Moteur de Signaux (Backend)

**Fichiers sous votre responsabilité :**
1. `data/generate_sample_data.py` & `src/data_loader.py`
2. `src/validator.py`
3. `src/analyzer.py`
4. `src/signals.py`
5. `tests/test_validation_scenario.py` (et tests unitaires backend)

**Instructions détaillées :**
- **Étape A1 — Génération & Chargement (`data/generate_sample_data.py`, `src/data_loader.py`)**
  - Générer un CSV `data/market_data.csv` contenant 120 jours ouvrés (ou calendaires) pour 5 actifs fictifs (`ALPHA`, `BETA`, `GAMMA`, `DELTA`, `EPSILON`) avec colonnes : `date`, `asset`, `price`, `volume`.
  - Charger les données par actif, triées chronologiquement.
- **Étape A2 — Contrôle Qualité (`src/validator.py`)**
  - Vérifier que les prix sont strictement positifs (`price > 0`) et non nuls.
  - Vérifier que les volumes sont positifs ou nuls (`volume >= 0`).
  - Vérifier le format et l'ordre des dates, et détecter les **trous** (écarts > 1 jour calendaire ou jours manquants par rapport à la plage attendue).
  - Retourner un `ValidationReport` détaillé par actif.
- **Étape A3 — Calculs & Calcul Formel (`src/analyzer.py`)**
  - Implémenter les variations quotidiennes absolues et en pourcentage :
    $$\Delta_t = P_t - P_{t-1}, \quad r_t = \frac{P_t - P_{t-1}}{P_{t-1}}$$
  - **Traitement d'une valeur précédente nulle (`P_{t-1} == 0` ou `NaN`)** : retourner `None` / `NaN` pour la variation relative (éviter la division par zéro) et consigner un indicateur `prev_zero_flag = True`.
  - Implémenter `SMA 5` et `SMA 10` avec `min_periods=5` et `min_periods=10` : si la série contient moins de 10 points, `SMA 10` reste `NaN`/`None` sur toute la série.
  - Utiliser `sympy` dans une fonction dédiée (`get_symbolic_formulas()`) pour exposer les formules formelles (variation, SMA) à afficher dans l'analyse descriptive.
- **Étape A4 — Détection de Signaux & Seuils (`src/signals.py`)**
  - Déterminer la position relative : `ABOVE` (`SMA5 > SMA10 * (1 + threshold)`), `BELOW` (`SMA5 < SMA10 * (1 - threshold)`), ou `NEUTRAL`.
  - Maintenir l'état précédent (`last_position`) : n'émettre un `SignalEvent` (`BUY` / `SELL`) **que lorsque l'état change** par rapport au dernier état non neutre/précédent (empêche les doublons sur deux jours sans changement).
  - Implémenter `compare_thresholds(df, threshold_1=0.0, threshold_2=0.005)` pour comparer le nombre et la liste des signaux sous deux seuils.

---

### 👤 Personne B — Visualisation, Tableau de Bord, Exports & Alertes E-mail (Frontend & Automation)

**Fichiers sous votre responsabilité :**
1. `src/visualizer.py`
2. `src/exporter.py`
3. `src/alerter.py`
4. `app.py` (Tableau de bord Streamlit)
5. Tests unitaires pour l'export et les alertes

**Instructions détaillées :**
- **Étape B1 — Visualisation Interactive & Graphiques Exportables (`src/visualizer.py`)**
  - Créer un graphique Plotly interactif (`build_price_sma_chart`) affichant : Prix, `SMA 5`, `SMA 10`, et des marqueurs visuels pour les signaux `BUY` (triangle vert) et `SELL` (triangle rouge).
  - Créer un graphique comparatif (`build_threshold_comparison_chart`) montrant les signaux détectés sous le Seuil 1 vs Seuil 2.
  - Créer une fonction Matplotlib (`export_illustrated_chart`) générant une image PNG propre (Prix + SMA5 + SMA10 + annotations de signaux) prête à être intégrée dans l'historique illustré.
- **Étape B2 — Export & Analyse Descriptive (`src/exporter.py`)**
  - Calculer les statistiques descriptives par actif (moyenne, médiane, écart-type, min, max, variation totale, nombre de signaux sous chaque seuil).
  - Exporter l'historique des signaux en CSV (`exports/signals_history.csv`) et un **rapport illustré** HTML/Markdown (`exports/rapport_illustre.html` ou `.md`) contenant les tableaux descriptifs et les graphiques PNG générés.
  - Rappeler explicitement dans le rapport qu'il s'agit d'une **analyse descriptive** (aucune recommandation d'investissement).
- **Étape B3 — Automatisation des Alertes E-mail (`src/alerter.py`)**
  - Lire la configuration depuis `.env` (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `ALERT_RECIPIENT`, `ALERT_DRY_RUN`).
  - Envoyer un e-mail via `smtplib` uniquement pour les **nouveaux signaux** détectés.
  - En mode `ALERT_DRY_RUN=true` (par défaut pour les tests), journaliser l'e-mail formaté dans `exports/alerts.log` sans nécessiter de connexion SMTP.
- **Étape B4 — Tableau de Bord Streamlit (`app.py`)**
  - Barre latérale : choix de l'actif (`ALPHA`..`EPSILON`), réglage des deux seuils (`threshold_1`, `threshold_2`), bouton de génération d'export illustré, bouton de test d'alerte e-mail.
  - Onglet 1 : **Qualité des données** (affichage du `ValidationReport` : trous, prix/volumes anormaux).
  - Onglet 2 : **Tendances & Signaux** (courbes Plotly Prix + SMA5 + SMA10 + tableau des signaux).
  - Onglet 3 : **Comparaison des Seuils & Analyse Descriptive** (statistiques, formules SymPy, comparaison Seuil 1 vs Seuil 2).

---

## 4. Workflow Git & Jalons

### Workflow Git recommandé
1. Clonez le dépôt :
   ```bash
   git clone git@github.com:jdainireda03-pixel/Market-data-analysis.git
   cd Market-data-analysis
   ```
2. Chacun travaille sur sa branche dédiée :
   - Personne A : `git checkout -b feat/backend-analysis`
   - Personne B : `git checkout -b feat/dashboard-alerts`
3. Faites des commits clairs et fréquents, puis ouvrez une Pull Request vers `main` à la fin de chaque jalon.

### Jalons (Planning suggéré)
- **Jalon 1 (Fondations)** :
  - A : Génération des 120 relevés × 5 actifs + `validator.py`.
  - B : `visualizer.py` (graphiques de base sur données mockées) + squelette `app.py`.
- **Jalon 2 (Cœur métier)** :
  - A : `analyzer.py` (variations, SMA5, SMA10, cas valeur nulle, SymPy) + `signals.py` (déduplication, 2 seuils).
  - B : `exporter.py` (rapport illustré + stats descriptives) + `alerter.py` (SMTP + dry-run).
- **Jalon 3 (Intégration & Validation)** :
  - A + B : Connexion complète dans `app.py`, exécution de `pytest -v`, vérification des scénarios de validation, mise à jour du `README.md`.
