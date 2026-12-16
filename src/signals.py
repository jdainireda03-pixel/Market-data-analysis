"""Détection des positions et signaux de croisement SMA 5 / SMA 10 et comparaison de seuils."""

from __future__ import annotations

from typing import Sequence
import numpy as np
import pandas as pd

from src.analyzer import analyze_market_data
from src.models import SignalAction, SignalEvent, ThresholdComparison, TrendPosition


def classify_position(
    sma_short: float,
    sma_long: float,
    threshold: float = 0.005,
) -> TrendPosition:
    """Détermine la position ABOVE / BELOW / NEUTRAL de SMA 5 par rapport à SMA 10."""
    if threshold < 0:
        raise ValueError("Le seuil relatif doit être positif ou nul.")
    if pd.isna(sma_short) or pd.isna(sma_long) or sma_long == 0.0:
        return "NEUTRAL"

    rel_diff = (float(sma_short) - float(sma_long)) / float(sma_long)
    if rel_diff > threshold:
        return "ABOVE"
    if rel_diff < -threshold:
        return "BELOW"
    return "NEUTRAL"


def detect_signals_from_states(
    states: Sequence[TrendPosition],
    dates: Sequence[pd.Timestamp] | None = None,
    asset: str = "ASSET",
    prices: Sequence[float] | None = None,
    sma_shorts: Sequence[float] | None = None,
    sma_longs: Sequence[float] | None = None,
    rel_diffs: Sequence[float] | None = None,
    defined_mask: Sequence[bool] | None = None,
    threshold: float = 0.005,
    emit_on_initial_transition: bool = False,
) -> list[SignalEvent]:
    """Détecte les SignalEvent uniquement lors d'un changement d'état vers ABOVE ou BELOW.

    Par défaut (`emit_on_initial_transition=False`), aucun signal n'est émis sur le
    tout premier état défini afin d'éviter un faux signal initial en sortie de fenêtre NaN.
    """
    events: list[SignalEvent] = []
    prev_state: TrendPosition | None = None

    for idx, state in enumerate(states):
        is_defined = True if defined_mask is None else bool(defined_mask[idx])
        if not is_defined:
            continue

        if prev_state is None:
            prev_state = state
            if emit_on_initial_transition and state in ("ABOVE", "BELOW"):
                action: SignalAction = "BUY" if state == "ABOVE" else "SELL"
                events.append(
                    SignalEvent(
                        date=pd.Timestamp(dates[idx]) if dates is not None else pd.Timestamp("2026-01-01") + pd.Timedelta(days=idx),
                        asset=asset,
                        action=action,
                        previous_state="NEUTRAL",
                        new_state=state,
                        price=float(prices[idx]) if prices is not None else float("nan"),
                        sma_short=float(sma_shorts[idx]) if sma_shorts is not None else float("nan"),
                        sma_long=float(sma_longs[idx]) if sma_longs is not None else float("nan"),
                        relative_diff=float(rel_diffs[idx]) if rel_diffs is not None else float("nan"),
                        threshold=threshold,
                    )
                )
            continue

        if state != prev_state and state in ("ABOVE", "BELOW"):
            action = "BUY" if state == "ABOVE" else "SELL"
            events.append(
                SignalEvent(
                    date=pd.Timestamp(dates[idx]) if dates is not None else pd.Timestamp("2026-01-01") + pd.Timedelta(days=idx),
                    asset=asset,
                    action=action,
                    previous_state=prev_state,
                    new_state=state,
                    price=float(prices[idx]) if prices is not None else float("nan"),
                    sma_short=float(sma_shorts[idx]) if sma_shorts is not None else float("nan"),
                    sma_long=float(sma_longs[idx]) if sma_longs is not None else float("nan"),
                    relative_diff=float(rel_diffs[idx]) if rel_diffs is not None else float("nan"),
                    threshold=threshold,
                )
            )
        prev_state = state

    return events


def generate_signals(
    df: pd.DataFrame,
    threshold: float = 0.005,
) -> tuple[pd.DataFrame, list[SignalEvent]]:
    """Calcule les positions et émet les SignalEvent uniquement sur changement d'état.

    Retourne `(df_enriched, events)` où `df_enriched` ajoute les colonnes `position` et `signal`.
    """
    if threshold < 0:
        raise ValueError("Le seuil relatif doit être positif ou nul.")

    if df is None or df.empty:
        empty_df = pd.DataFrame(columns=["date", "asset", "price", "volume", "position", "signal"])
        return empty_df, []

    work = df.copy()
    if "sma_5" not in work.columns or "sma_10" not in work.columns:
        work = analyze_market_data(work)

    work = work.sort_values(["asset", "date"]).reset_index(drop=True)
    work["position"] = [
        classify_position(s5, s10, threshold=threshold)
        for s5, s10 in zip(work["sma_5"], work["sma_10"])
    ]
    work["signal"] = pd.Series([None] * len(work), dtype="object")

    all_events: list[SignalEvent] = []
    for asset, group in work.groupby("asset", sort=True):
        defined_mask = (~group["sma_5"].isna()) & (~group["sma_10"].isna()) & (group["sma_10"] != 0.0)
        rel_diffs = np.where(
            defined_mask,
            (group["sma_5"] - group["sma_10"]) / group["sma_10"],
            np.nan,
        )
        events = detect_signals_from_states(
            states=group["position"].tolist(),
            dates=group["date"].tolist(),
            asset=str(asset),
            prices=group["price"].tolist(),
            sma_shorts=group["sma_5"].tolist(),
            sma_longs=group["sma_10"].tolist(),
            rel_diffs=rel_diffs.tolist(),
            defined_mask=defined_mask.tolist(),
            threshold=threshold,
            emit_on_initial_transition=False,
        )
        event_by_date = {ev.date: ev.action for ev in events}
        for row_idx in group.index:
            row_date = pd.Timestamp(work.loc[row_idx, "date"])
            if row_date in event_by_date:
                work.loc[row_idx, "signal"] = event_by_date[row_date]
        all_events.extend(events)

    all_events.sort(key=lambda ev: (ev.date, ev.asset))
    return work, all_events


def compare_thresholds(
    df: pd.DataFrame,
    threshold_1: float = 0.005,
    threshold_2: float = 0.02,
) -> ThresholdComparison:
    """Compare les signaux obtenus sous deux seuils relatifs distincts."""
    analyzed = df if ("sma_5" in df.columns and "sma_10" in df.columns) else analyze_market_data(df)
    df_1, signals_1 = generate_signals(analyzed, threshold=threshold_1)
    df_2, signals_2 = generate_signals(analyzed, threshold=threshold_2)

    assets = sorted(analyzed["asset"].unique().tolist()) if not analyzed.empty else []
    rows: list[dict[str, object]] = []

    for asset in assets:
        s1_asset = [ev for ev in signals_1 if ev.asset == asset]
        s2_asset = [ev for ev in signals_2 if ev.asset == asset]
        p1 = df_1[df_1["asset"] == asset]["position"]
        p2 = df_2[df_2["asset"] == asset]["position"]

        rows.append(
            {
                "asset": asset,
                "threshold_1": threshold_1,
                "signals_1_total": len(s1_asset),
                "signals_1_buy": sum(1 for e in s1_asset if e.action == "BUY"),
                "signals_1_sell": sum(1 for e in s1_asset if e.action == "SELL"),
                "days_neutral_1": int((p1 == "NEUTRAL").sum()),
                "threshold_2": threshold_2,
                "signals_2_total": len(s2_asset),
                "signals_2_buy": sum(1 for e in s2_asset if e.action == "BUY"),
                "signals_2_sell": sum(1 for e in s2_asset if e.action == "SELL"),
                "days_neutral_2": int((p2 == "NEUTRAL").sum()),
            }
        )

    summary_df = pd.DataFrame(rows)
    return ThresholdComparison(
        threshold_1=threshold_1,
        threshold_2=threshold_2,
        signals_1=signals_1,
        signals_2=signals_2,
        summary_df=summary_df,
    )
