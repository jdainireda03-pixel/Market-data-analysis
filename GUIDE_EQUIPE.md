# Guide d'équipe — Répartition et contrat d'interface

## Branches Git recommandées
- `main` : socle commun validé
- `feat/backend-analysis` (**Personne A**) : données, source Yahoo + cache, validation, calcul formel/numérique, signaux et tests unitaires
- `feat/dashboard-alerts` (**Personne B**) : visualisation Plotly/Matplotlib, exports CSV/Markdown, alertes SMTP, tableau de bord Streamlit (`app.py`)

---

## Contrat d'interface entre Personne A et Personne B

L'interface entre A et B est **inchangée** : le chargeur `src/data_loader.py` retourne toujours un `pandas.DataFrame` normalisé avec les quatre colonnes :

| Colonne  | Type            | Description                                  |
| -------- | --------------- | -------------------------------------------- |
| `date`   | `datetime64[ns]`| Date normalisée (sans composante horaire)    |
| `asset`  | `str`           | Nom de l'actif (`ALPHA`, `AAPL`, etc.)       |
| `price`  | `float`         | Prix (ou clôture ajustée pour Yahoo)         |
| `volume` | `float`         | Volume échangé                               |

### Appel côté Personne B (`app.py`)

```python
from src.data_loader import load_market_data
from src.validator import validate_market_data
from src.analyzer import analyze_market_data, get_symbolic_formulas
from src.signals import generate_signals, compare_thresholds

# Mode fictif (par défaut)
df = load_market_data(source="sample")
report = validate_market_data(df, calendar_mode="calendar")

# Mode Yahoo (optionnel)
df_yahoo = load_market_data(
    source="yahoo",
    tickers=["AAPL", "MSFT", "GOOGL"],
    period="6mo",
    interval="1d",
)
report_yahoo = validate_market_data(df_yahoo, calendar_mode="business")
```

### Rappel pour Personne B (barre latérale `app.py`)
- Ajouter un sélecteur **« Source »** (`Fictive` / `Yahoo`) dans la barre latérale Streamlit.
- Lorsque `Yahoo` est sélectionné, afficher un champ de saisie des tickers (ex. `AAPL, MSFT, GOOGL`) et passer `calendar_mode="business"` à `validate_market_data()`.
- Le reste du pipeline (`analyze_market_data`, `generate_signals`, `compare_thresholds`, graphiques et exports) consomme directement le `DataFrame` standard `date, asset, price, volume` sans modification.
