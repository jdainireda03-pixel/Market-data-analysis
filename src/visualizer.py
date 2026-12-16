"""Visualisation interactive (Plotly) et export graphique illustré (Matplotlib)."""

from pathlib import Path
from typing import List
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
from src.models import SignalEvent, ThresholdComparison


def build_price_sma_chart(
    df: pd.DataFrame,
    asset: str,
    signals: List[SignalEvent],
) -> go.Figure:
    """Construit un graphique Plotly interactif : Prix, SMA5, SMA10 et signaux."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(x=df["date"], y=df["price"], mode="lines", name="Prix")
    )
    fig.add_trace(
        go.Scatter(x=df["date"], y=df["sma_5"], mode="lines", name="SMA 5")
    )
    fig.add_trace(
        go.Scatter(x=df["date"], y=df["sma_10"], mode="lines", name="SMA 10")
    )

    buy_signals = [s for s in signals if s.signal_type == "BUY"]
    sell_signals = [s for s in signals if s.signal_type == "SELL"]

    if buy_signals:
        fig.add_trace(
            go.Scatter(
                x=[s.date for s in buy_signals],
                y=[s.sma_short for s in buy_signals],
                mode="markers",
                marker=dict(symbol="triangle-up", size=11, color="green"),
                name="Signal Haussier (BUY)",
            )
        )
    if sell_signals:
        fig.add_trace(
            go.Scatter(
                x=[s.date for s in sell_signals],
                y=[s.sma_short for s in sell_signals],
                mode="markers",
                marker=dict(symbol="triangle-down", size=11, color="red"),
                name="Signal Baissier (SELL)",
            )
        )

    fig.update_layout(
        title=f"Analyse descriptive — {asset} (Prix & Moyennes Mobiles)",
        xaxis_title="Date",
        yaxis_title="Prix",
        hovermode="x unified",
    )
    return fig


def build_threshold_comparison_chart(comparison: ThresholdComparison) -> go.Figure:
    """Compare le nombre de signaux détectés sous deux seuils."""
    fig = go.Figure(
        data=[
            go.Bar(
                x=[
                    f"Seuil 1 ({comparison.threshold_1:.2%})",
                    f"Seuil 2 ({comparison.threshold_2:.2%})",
                ],
                y=[comparison.count_1, comparison.count_2],
                text=[comparison.count_1, comparison.count_2],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        title=f"Comparaison des signaux sous deux seuils — {comparison.asset}",
        yaxis_title="Nombre de signaux uniques",
    )
    return fig


def export_illustrated_chart(
    df: pd.DataFrame,
    asset: str,
    signals: List[SignalEvent],
    output_path: str | Path,
) -> Path:
    """Exporte un graphique PNG annoté pour l'historique illustré."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(df["date"], df["price"], label="Prix", linewidth=1.5)
    ax.plot(df["date"], df["sma_5"], label="SMA 5", linestyle="--")
    ax.plot(df["date"], df["sma_10"], label="SMA 10", linestyle=":")

    for sig in signals:
        color = "green" if sig.signal_type == "BUY" else "red"
        marker = "^" if sig.signal_type == "BUY" else "v"
        ax.scatter(pd.to_datetime(sig.date), sig.sma_short, color=color, marker=marker, s=70, zorder=5)

    ax.set_title(f"Historique illustré (analyse descriptive) — {asset}")
    ax.set_xlabel("Date")
    ax.set_ylabel("Prix")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out
