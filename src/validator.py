"""Exigence 1 : Contrôle qualité des séries temporelles (prix, dates, volumes, trous)."""

from datetime import timedelta
import pandas as pd
from src.models import ValidationReport


def validate_asset_series(
    df: pd.DataFrame,
    asset: str,
    expected_rows: int = 120,
    ignore_weekends: bool = False,
) -> ValidationReport:
    """Contrôle les prix, volumes, doublons et trous dans la série d'un actif."""
    if df.empty:
        return ValidationReport(
            asset=asset,
            total_rows=0,
            expected_rows=expected_rows,
            is_valid=False,
        )

    ordered = df.sort_values("date").reset_index(drop=True)
    dates = pd.to_datetime(ordered["date"]).dt.date

    invalid_prices = int((ordered["price"].isna() | (ordered["price"] <= 0)).sum())
    invalid_volumes = int((ordered["volume"].isna() | (ordered["volume"] < 0)).sum())

    # Détection des doublons de dates
    dup_mask = dates.duplicated(keep="first")
    duplicate_dates = sorted(set(dates[dup_mask].tolist()))

    # Détection des trous calendaires entre min(date) et max(date)
    unique_dates = sorted(set(dates.tolist()))
    missing_dates = []
    for idx in range(1, len(unique_dates)):
        prev_d = unique_dates[idx - 1]
        curr_d = unique_dates[idx]
        gap = (curr_d - prev_d).days
        if gap > 1:
            for offset in range(1, gap):
                missing_day = prev_d + timedelta(days=offset)
                if ignore_weekends and missing_day.weekday() >= 5:
                    continue
                missing_dates.append(missing_day)

    is_valid = (
        len(ordered) == expected_rows
        and invalid_prices == 0
        and invalid_volumes == 0
        and len(missing_dates) == 0
        and len(duplicate_dates) == 0
    )

    return ValidationReport(
        asset=asset,
        total_rows=len(ordered),
        expected_rows=expected_rows,
        invalid_prices_count=invalid_prices,
        invalid_volumes_count=invalid_volumes,
        missing_dates=missing_dates,
        duplicate_dates=duplicate_dates,
        is_valid=is_valid,
    )
