# Plateforme d’Analyse des Tendances du Marché avec Visualisation et Alertes

Projet d'analyse descriptive de séries temporelles de marché (120 relevés quotidiens sur 5 actifs fictifs), calcul de variations et moyennes mobiles (SMA 5 et SMA 10), détection de croisements sans doublons, comparaison sous deux seuils, visualisation interactive (Streamlit + Plotly), export illustré et alertes e-mail automatiques.

## Installation rapide

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Générer les données d'exemple

```bash
python3 data/generate_sample_data.py
```

## Sources de données

La source fictive (`sample`) est sélectionnée par défaut et conserve les cinq actifs pédagogiques ALPHA, BETA, GAMMA, DELTA et EPSILON avec 120 relevés quotidiens reproductibles. Yahoo Finance (`yahoo`) est une source optionnelle pour la recherche et l'éducation; les données sont mises en cache par ticker dans `data/cache/`, puis le cache ou les données fictives servent de repli si Yahoo est indisponible. yfinance s'appuie sur l'API Yahoo, réservée à un usage personnel. Ce projet reste pédagogique et sans visée commerciale.

La validation utilise `calendar_mode="calendar"` pour les données fictives, où chaque jour est attendu, et `calendar_mode="business"` pour les séries Yahoo, où les week-ends et jours fériés des marchés américains sont exclus du contrôle des trous.

## Lancer les tests

```bash
pytest -v
```

## Lancer le tableau de bord

```bash
streamlit run app.py
```

## Organisation de l'équipe

Voir le guide détaillé en français dans [GUIDE_EQUIPE.md](GUIDE_EQUIPE.md) pour la répartition des tâches entre les 2 membres, le workflow Git et les contrats d'interface.
