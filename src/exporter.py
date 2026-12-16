"""Export de l'historique des signaux et de l'analyse descriptive illustrée."""

import base64
from html import escape
from pathlib import Path
from typing import Dict, List
import pandas as pd
from src.models import SignalEvent, ThresholdComparison


def compute_descriptive_stats(df: pd.DataFrame, asset: str) -> Dict[str, float | str]:
    """Calcule les statistiques descriptives de la série de prix."""
    prices = df["price"].dropna()
    volumes = df["volume"].dropna() if "volume" in df.columns else pd.Series(dtype=float)

    if prices.empty:
        return {
            "asset": asset,
            "observations": 0,
            "mean_price": 0.0,
            "median_price": 0.0,
            "std_price": 0.0,
            "min_price": 0.0,
            "max_price": 0.0,
            "total_return_pct": 0.0,
            "mean_volume": 0.0,
        }

    first_price = float(prices.iloc[0])
    last_price = float(prices.iloc[-1])
    total_return_pct = ((last_price - first_price) / first_price * 100.0) if first_price > 0 else 0.0

    return {
        "asset": asset,
        "observations": int(len(prices)),
        "mean_price": round(float(prices.mean()), 2),
        "median_price": round(float(prices.median()), 2),
        "std_price": round(float(prices.std(ddof=0)), 2),
        "min_price": round(float(prices.min()), 2),
        "max_price": round(float(prices.max()), 2),
        "total_return_pct": round(total_return_pct, 2),
        "mean_volume": round(float(volumes.mean()), 0) if not volumes.empty else 0.0,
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
- **Prix moyen / médian :** {stats['mean_price']} / {stats['median_price']}
- **Écart-type :** {stats['std_price']}
- **Minimum / Maximum :** {stats['min_price']} / {stats['max_price']}
- **Variation sur la période :** {stats['total_return_pct']}%
- **Volume moyen :** {stats['mean_volume']}

## Comparaison sous deux seuils
- **Seuil 1 ({comparison.threshold_1:.2%}) :** {comparison.count_1} signaux uniques
- **Seuil 2 ({comparison.threshold_2:.2%}) :** {comparison.count_2} signaux uniques

## Historique illustré
![Historique {comparison.asset}]({chart_path.name})
"""
    out.write_text(content, encoding="utf-8")
    return out


def export_html_report(
    stats: Dict[str, float | str],
    comparison: ThresholdComparison,
    chart_path: Path,
    output_path: str | Path,
) -> Path:
    """Génère un rapport HTML autonome illustré aligné sur DESIGN.md."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    img_b64 = ""
    if chart_path.exists():
        img_b64 = base64.b64encode(chart_path.read_bytes()).decode("ascii")

    signal_rows = "".join(
        f"<tr><td>{s.date.isoformat()}</td><td>{escape(s.signal_type)}</td>"
        f"<td>{s.sma_short:.2f}</td><td>{s.sma_long:.2f}</td><td>{s.spread_pct:.2%}</td></tr>"
        for s in comparison.signals_1
    ) or "<tr><td colspan='5'>Aucun signal détecté pour le seuil 1.</td></tr>"

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <title>Analyse Descriptive — {escape(comparison.asset)}</title>
  <style>
    body {{ font-family: 'IBM Plex Sans', system-ui, sans-serif; background: #F7F9FB; color: #0F1E2E; margin: 0; padding: 32px; }}
    .container {{ max-width: 960px; margin: 0 auto; background: #FFFFFF; border: 1px solid #D6E0EA; padding: 32px; }}
    h1 {{ margin: 0 0 8px; font-size: 24px; }}
    .note {{ color: #52657A; border-left: 3px solid #1B4D89; padding-left: 12px; margin: 16px 0 24px; font-size: 14px; }}
    .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 24px; }}
    .stat {{ border: 1px solid #D6E0EA; padding: 12px; }}
    .stat-label {{ font-size: 12px; color: #52657A; }}
    .stat-val {{ font-family: 'IBM Plex Mono', monospace; font-size: 18px; font-weight: 600; margin-top: 4px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 14px; }}
    th, td {{ border-bottom: 1px solid #D6E0EA; padding: 8px 10px; text-align: left; }}
    th {{ color: #52657A; font-weight: 600; }}
    td {{ font-family: 'IBM Plex Mono', monospace; }}
    img {{ max-width: 100%; border: 1px solid #D6E0EA; margin-top: 12px; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Rapport d'analyse descriptive — {escape(comparison.asset)}</h1>
    <p class="note">Analyse descriptive historique des séries de prix et moyennes mobiles. Aucun conseil en investissement.</p>
    <div class="grid">
      <div class="stat"><div class="stat-label">Observations</div><div class="stat-val">{stats['observations']}</div></div>
      <div class="stat"><div class="stat-label">Prix moyen / médian</div><div class="stat-val">{stats['mean_price']} / {stats['median_price']}</div></div>
      <div class="stat"><div class="stat-label">Variation période</div><div class="stat-val">{stats['total_return_pct']}%</div></div>
      <div class="stat"><div class="stat-label">Écart-type</div><div class="stat-val">{stats['std_price']}</div></div>
      <div class="stat"><div class="stat-label">Min / Max</div><div class="stat-val">{stats['min_price']} / {stats['max_price']}</div></div>
      <div class="stat"><div class="stat-label">Signaux (Seuil 1 vs Seuil 2)</div><div class="stat-val">{comparison.count_1} vs {comparison.count_2}</div></div>
    </div>
    <h2>Historique illustré</h2>
    {f'<img src="data:image/png;base64,{img_b64}" alt="Historique {escape(comparison.asset)}">' if img_b64 else '<p>Graphique indisponible.</p>'}
    <h2>Signaux enregistrés (Seuil 1 : {comparison.threshold_1:.2%})</h2>
    <table>
      <thead><tr><th>Date</th><th>Type</th><th>SMA 5</th><th>SMA 10</th><th>Écart</th></tr></thead>
      <tbody>{signal_rows}</tbody>
    </table>
  </div>
</body>
</html>
"""
    out.write_text(html, encoding="utf-8")
    return out
