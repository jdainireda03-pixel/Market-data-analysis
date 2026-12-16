"""Export de l'historique des signaux et de l'analyse descriptive illustrée."""

from pathlib import Path
from typing import Dict, List
import pandas as pd
from src.models import SignalEvent, ThresholdComparison


def compute_descriptive_stats(df: pd.DataFrame, asset: str) -> Dict[str, float | str]:
    """Calcule les statistiques descriptives de la série de prix."""
    prices = df["price"].dropna()
    return {
        "asset": asset,
        "observations": int(len(prices)),
        "mean_price": round(float(prices.mean()), 2),
        "std_price": round(float(prices.std()), 2),
        "min_price": round(float(prices.min()), 2),
        "max_price": round(float(prices.max()), 2),
    }


def export_signals_csv(
    signals: List[SignalEvent],
    output_path: str | Path,
) -> Path:
    """Exporte la liste des signaux détectés au format CSV."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "date": s.date.isoformat(),
            "asset": s.asset,
            "signal_type": s.signal_type,
            "sma_short": s.sma_short,
            "sma_long": s.sma_long,
            "spread_pct": s.spread_pct,
            "threshold": s.threshold,
        }
        for s in signals
    ]
    pd.DataFrame(rows).to_csv(out, index=False)
    return out


def export_descriptive_report(
    stats: Dict[str, float | str],
    comparison: ThresholdComparison,
    chart_path: Path,
    output_path: str | Path,
) -> Path:
    """Génère un rapport Markdown illustré présentant l'analyse descriptive."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    content = f"""# Rapport d'Analyse Descriptive — {comparison.asset}

> **Note méthodologique :** Ce document présente une analyse descriptive historique des séries de prix et moyennes mobiles. Il ne constitue pas un conseil en investissement.

## Statistiques descriptives
- **Observations :** {stats['observations']}
- **Prix moyen :** {stats['mean_price']}
- **Écart-type :** {stats['std_price']}
- **Minimum / Maximum :** {stats['min_price']} / {stats['max_price']}

## Comparaison sous deux seuils
- **Seuil 1 ({comparison.threshold_1:.2%}) :** {comparison.count_1} signaux uniques
- **Seuil 2 ({comparison.threshold_2:.2%}) :** {comparison.count_2} signaux uniques

## Historique illustré
![Historique {comparison.asset}]({chart_path.name})
"""
    out.write_text(content, encoding="utf-8")
    return out
