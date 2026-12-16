"""Visualisation interactive (Plotly) et export graphique illustré (Matplotlib)."""

from pathlib import Path
from typing import List
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
from src.models import SignalEvent, ThresholdComparison

# Tokens alignés sur DESIGN.md (Swiss Institutional Financial Desk)
PALETTE = {
    "canvas": "#F7F9FB",
    "surface": "#FFFFFF",
    "ink": "#0F1E2E",
    "muted": "#52657A",
    "border": "#D6E0EA",
    "grid": "#E8EEF4",
    "price": "#1B4D89",
    "sma_5": "#D97706",
    "sma_10": "#64748B",
    "buy": "#0D7A5F",
    "sell": "#B8332A",
}


def build_price_sma_chart(
    df: pd.DataFrame,
    asset: str,
    signals: List[SignalEvent],
) -> go.Figure:
    """Construit un graphique Plotly interactif : Prix, SMA5, SMA10 et signaux."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["price"],
            mode="lines",
            name="Prix",
            line=dict(color=PALETTE["price"], width=2.2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["sma_5"],
            mode="lines",
            name="SMA 5",
            line=dict(color=PALETTE["sma_5"], width=1.7),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["sma_10"],
            mode="lines",
            name="SMA 10",
            line=dict(color=PALETTE["sma_10"], width=1.7, dash="dot"),
        )
    )

    buy_signals = [s for s in signals if s.signal_type == "BUY"]
    sell_signals = [s for s in signals if s.signal_type == "SELL"]

    if buy_signals:
        fig.add_trace(
            go.Scatter(
                x=[s.date for s in buy_signals],
                y=[s.sma_short for s in buy_signals],
                mode="markers",
                marker=dict(symbol="triangle-up", size=11, color=PALETTE["buy"], line=dict(width=1, color="#FFFFFF")),
                name="Signal Haussier (BUY)",
                customdata=[[s.spread_pct, s.threshold] for s in buy_signals],
                hovertemplate="BUY %{x}<br>SMA5: %{y:.2f}<br>Écart: %{customdata[0]:.2%}<extra></extra>",
            )
        )
    if sell_signals:
        fig.add_trace(
            go.Scatter(
                x=[s.date for s in sell_signals],
                y=[s.sma_short for s in sell_signals],
                mode="markers",
                marker=dict(symbol="triangle-down", size=11, color=PALETTE["sell"], line=dict(width=1, color="#FFFFFF")),
                name="Signal Baissier (SELL)",
                customdata=[[s.spread_pct, s.threshold] for s in sell_signals],
                hovertemplate="SELL %{x}<br>SMA5: %{y:.2f}<br>Écart: %{customdata[0]:.2%}<extra></extra>",
            )
        )

    fig.update_layout(
        title=dict(text=f"Série de prix et moyennes mobiles — {asset}", font=dict(size=16, color=PALETTE["ink"])),
        paper_bgcolor=PALETTE["surface"],
        plot_bgcolor=PALETTE["surface"],
        font=dict(family="IBM Plex Sans, system-ui, sans-serif", color=PALETTE["ink"]),
        xaxis=dict(
            title="Date",
            showgrid=False,
            linecolor=PALETTE["border"],
            rangeselector=dict(
                buttons=[
                    dict(count=30, label="30j", step="day", stepmode="backward"),
                    dict(count=60, label="60j", step="day", stepmode="backward"),
                    dict(step="all", label="Tout"),
                ],
                bgcolor=PALETTE["canvas"],
                activecolor=PALETTE["border"],
            ),
        ),
        yaxis=dict(
            title="Prix",
            gridcolor=PALETTE["grid"],
            linecolor=PALETTE["border"],
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=48, r=24, t=64, b=40),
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
                marker_color=[PALETTE["price"], PALETTE["sma_5"]],
                width=0.42,
            )
        ]
    )
    fig.update_layout(
        title=dict(text=f"Sensibilité aux seuils — {comparison.asset}", font=dict(size=15, color=PALETTE["ink"])),
        paper_bgcolor=PALETTE["surface"],
        plot_bgcolor=PALETTE["surface"],
        font=dict(family="IBM Plex Sans, system-ui, sans-serif", color=PALETTE["ink"]),
        yaxis=dict(title="Nombre de signaux uniques", gridcolor=PALETTE["grid"], linecolor=PALETTE["border"]),
        xaxis=dict(linecolor=PALETTE["border"]),
        margin=dict(l=48, r=24, t=56, b=40),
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

    fig, ax = plt.subplots(figsize=(10, 5), facecolor=PALETTE["surface"])
    ax.set_facecolor(PALETTE["surface"])
    ax.plot(df["date"], df["price"], label="Prix", color=PALETTE["price"], linewidth=1.8)
    ax.plot(df["date"], df["sma_5"], label="SMA 5", color=PALETTE["sma_5"], linewidth=1.4)
    ax.plot(df["date"], df["sma_10"], label="SMA 10", color=PALETTE["sma_10"], linestyle=":", linewidth=1.5)

    for sig in signals:
        color = PALETTE["buy"] if sig.signal_type == "BUY" else PALETTE["sell"]
        marker = "^" if sig.signal_type == "BUY" else "v"
        ax.scatter(pd.to_datetime(sig.date), sig.sma_short, color=color, marker=marker, s=70, zorder=5)

    ax.set_title(f"Historique illustré (analyse descriptive uniquement) — {asset}", color=PALETTE["ink"], fontsize=12)
    ax.set_xlabel("Date", color=PALETTE["muted"])
    ax.set_ylabel("Prix", color=PALETTE["muted"])
    ax.tick_params(colors=PALETTE["muted"])
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(PALETTE["border"])
    ax.legend(frameon=False)
    ax.grid(True, axis="y", color=PALETTE["grid"], linewidth=0.8)
    fig.tight_layout()
    fig.savefig(out, dpi=150, facecolor=PALETTE["surface"])
    plt.close(fig)
    return out
