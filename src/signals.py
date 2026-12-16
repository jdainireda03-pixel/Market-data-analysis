"""Exigence 3 & 4 : Détection des croisements SMA5/SMA10 sans doublons et comparaison de seuils."""

from typing import List, Optional
import pandas as pd
from src.models import SignalEvent, ThresholdComparison


def detect_signals(
    df: pd.DataFrame,
    asset: str,
    threshold: float = 0.0,
) -> List[SignalEvent]:
    """Détecte les changements de position de SMA5 par rapport à SMA10.

    N'enregistre un signal que lors d'un changement effectif de position :
    deux jours consécutifs sans changement ne créent pas deux alertes.
    """
    events: List[SignalEvent] = []
    last_state: Optional[str] = None

    for _, row in df.iterrows():
        sma5 = row.get("sma_5")
        sma10 = row.get("sma_10")

        if pd.isna(sma5) or pd.isna(sma10) or sma10 == 0:
            continue

        spread_pct = (float(sma5) - float(sma10)) / float(sma10)

        if spread_pct > threshold:
            current_state = "ABOVE"
        elif spread_pct < -threshold:
            current_state = "BELOW"
        else:
            current_state = "NEUTRAL"

        if current_state in ("ABOVE", "BELOW") and current_state != last_state:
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
    """Compare les signaux générés sous deux seuils de sensibilité."""
    return ThresholdComparison(
        asset=asset,
        threshold_1=threshold_1,
        threshold_2=threshold_2,
        signals_1=detect_signals(df, asset=asset, threshold=threshold_1),
        signals_2=detect_signals(df, asset=asset, threshold=threshold_2),
    )
