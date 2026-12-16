"""Détection des changements de position SMA5/SMA10 sans doublons."""

from typing import List, Optional

import pandas as pd

from src.models import SignalEvent, ThresholdComparison


def detect_signals(
    df: pd.DataFrame,
    asset: str,
    threshold: float = 0.0,
) -> List[SignalEvent]:
    """Détecte les changements d'état; le premier état défini sert de référence."""
    if threshold < 0:
        raise ValueError("threshold doit être positif ou nul.")

    events: List[SignalEvent] = []
    last_state: Optional[str] = None
    ordered = df.sort_values("date")

    for _, row in ordered.iterrows():
        sma5 = row.get("sma_5")
        sma10 = row.get("sma_10")
        if pd.isna(sma5) or pd.isna(sma10) or sma10 == 0:
            continue

        spread_pct = (float(sma5) - float(sma10)) / abs(float(sma10))
        if spread_pct > threshold:
            current_state = "ABOVE"
        elif spread_pct < -threshold:
            current_state = "BELOW"
        else:
            current_state = "NEUTRAL"

        if current_state != last_state:
            if last_state is not None and current_state in ("ABOVE", "BELOW"):
                signal_type = "BUY" if current_state == "ABOVE" else "SELL"
                row_date = pd.to_datetime(row["date"]).date()
                events.append(
                    SignalEvent(
                        date=row_date,
                        asset=asset,
                        signal_type=signal_type,
                        sma_short=round(float(sma5), 4),
                        sma_long=round(float(sma10), 4),
                        spread_pct=round(spread_pct, 6),
                        threshold=threshold,
                    )
                )
            last_state = current_state

    return events


def compare_thresholds(
    df: pd.DataFrame,
    asset: str,
    threshold_1: float = 0.0,
    threshold_2: float = 0.005,
) -> ThresholdComparison:
    """Compare les listes de signaux sous deux seuils relatifs."""
    return ThresholdComparison(
        asset=asset,
        threshold_1=threshold_1,
        threshold_2=threshold_2,
        signals_1=detect_signals(df, asset=asset, threshold=threshold_1),
        signals_2=detect_signals(df, asset=asset, threshold=threshold_2),
    )
