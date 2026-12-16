# Plateforme d'Analyse des Tendances du Marché (Sujet 24)

Application d'analyse de séries financières quotidiennes : chargement et validation de données de marché, calcul formel et numérique des variations et moyennes mobiles (SMA 5 / SMA 10), détection de signaux de tendance et comparaison sous deux seuils.

---

## 1. Sources de données & Cadre d'utilisation

### Mode `sample` (par défaut — Exigence 1)
Le mode **`sample`** génère et charge **120 relevés quotidiens** reproductibles pour cinq actifs fictifs : `ALPHA`, `BETA`, `GAMMA`, `DELTA` et `EPSILON`, au format standardisé :
`date, asset, price, volume`.

> **Conformité Exigence 1** : Le sujet demande d'analyser 120 relevés quotidiens pour cinq actifs fictifs. Le mode `sample` satisfait cette exigence telle quelle et reste la référence reproductible pour les tests et la validation.

### Mode `yahoo` (complément optionnel)
Le module `src/yahoo_source.py` permet de récupérer des données boursières réelles via `yfinance` (`yf.download()` en un seul appel multi-tickers) et de les convertir exactement vers le schéma `date, asset, price, volume` (`price` = clôture ajustée).

- **Mise en cache locale** : les données téléchargées sont mises en cache dans `data/cache/<ticker>.csv` afin d'éviter de retélécharger les barres journalières passées à chaque lancement.
- **Gestion des erreurs** : interception de `YFRateLimitError` (HTTP 429) et détection des `DataFrame` vides (blocage silencieux), avec levée d'une exception explicite puis repli automatique sur le cache local ou, à défaut, sur le jeu fictif `sample`.
- **Statut dans le rapport** : le mode `yahoo` est un **complément optionnel** à signaler clairement comme tel dans le rapport de projet.

> **Avertissement légal & pédagogique** : `yfinance` est destiné exclusivement à la **recherche et à l'éducation**, et l'API Yahoo Finance sous-jacente est réservée à un **usage personnel**. Ce projet s'inscrit strictement dans un cadre **pédagogique, sans aucune visée commerciale**.

---

## 2. Choix méthodologiques documentés

### Contrôle qualité et trous calendaires (`calendar_mode`)
Le validateur (`src/validator.py`) vérifie :
1. Le rejet d'un jeu de données vide ou d'un actif sans aucune ligne.
2. Les prix strictement positifs (`price > 0`).
3. Les volumes positifs ou nuls (`volume >= 0`).
4. L'absence de doublons `(asset, date)`.
5. La détection de trous calendaires selon le paramètre `calendar_mode` :
   - **`"calendar"`** (défaut pour le jeu fictif `sample`) : tous les jours calendaires (`freq="D"`) entre la date minimale et la date maximale sont attendus.
   - **`"business"`** (recommandé pour `yahoo`) : seuls les jours ouvrés (`freq="B"`, du lundi au vendredi) sont attendus, car les marchés financiers ferment le week-end et les jours fériés.

### Interprétation des deux seuils (Exigence 4)
Les signaux reposent sur l'écart relatif entre la moyenne mobile courte (`SMA 5`) et la moyenne mobile longue (`SMA 10`) :

$$\delta_{\text{SMA}}(t) = \frac{\text{SMA}_5(t) - \text{SMA}_{10}(t)}{\text{SMA}_{10}(t)}$$

- **Seuil 1 (sensible)** : `0.005` (**0,5 %**)
- **Seuil 2 (strict)** : `0.02` (**2,0 %**)

Positions :
- `ABOVE` si $\delta_{\text{SMA}}(t) > \text{seuil}$
- `BELOW` si $\delta_{\text{SMA}}(t) < -\text{seuil}$
- `NEUTRAL` sinon (ou lorsque `SMA 5` / `SMA 10` est `NaN`).

Un `SignalEvent` (`BUY` ou `SELL`) n'est émis **que lors d'un changement d'état** vers `ABOVE` ou `BELOW`, et **jamais sur le premier état défini** (pour éviter tout faux signal initial à la sortie de la fenêtre `NaN` des 9 premiers jours).

---

## 3. Structure du dépôt (Backend — Personne A)

```text
.
├── data/
│   ├── generate_sample_data.py   # Générateur déterministe (120 jours x 5 actifs)
│   ├── market_data.csv           # Jeu fictif généré
│   └── cache/                    # Cache CSV par ticker Yahoo (<ticker>.csv)
├── src/
│   ├── models.py                 # Structures de données et rapports
│   ├── yahoo_source.py           # Collecte yfinance, cache, gestion 429/vide
│   ├── data_loader.py            # Interface unifiée sample / yahoo
│   ├── validator.py              # Contrôle qualité (calendar / business)
│   ├── analyzer.py               # Variations, prev_zero_flag, SMA 5/10, SymPy
│   └── signals.py                # Détection de signaux & compare_thresholds
├── tests/
│   ├── test_validation_scenario.py
│   └── test_yahoo_source.py
├── requirements.txt
├── GUIDE_EQUIPE.md
└── README.md
```

---

## 4. Installation et exécution

```bash
python -m venv .venv
# Windows PowerShell :
.venv\Scripts\Activate.ps1
# Linux / macOS :
# source .venv/bin/activate

pip install -r requirements.txt
python data/generate_sample_data.py
pytest -v
```
