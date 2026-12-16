"""Contrôle qualité des séries temporelles (prix, dates, volumes et trous)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

import pandas as pd

from src.models import ValidationReport


def _nth_weekday(year: int, month: int, weekday: int, occurrence: int) -> date:
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + 7 * (occurrence - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    last = next_month - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _easter_sunday(year: int) -> date:
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def _observed_fixed(year: int, month: int, day: int) -> date:
    holiday = date(year, month, day)
    if holiday.weekday() == 5:
        return holiday - timedelta(days=1)
    if holiday.weekday() == 6:
        return holiday + timedelta(days=1)
    return holiday


def _new_year_closure(year: int) -> date | None:
    new_year = date(year, 1, 1)
    if new_year.weekday() == 6:
        return new_year + timedelta(days=1)
    if new_year.weekday() == 5:
        return None
    return new_year


def _us_market_holidays(start: date, end: date) -> set[date]:
    holidays: set[date] = set()
    for year in range(start.year - 1, end.year + 2):
        new_year = _new_year_closure(year)
        if new_year is not None:
            holidays.add(new_year)
        holidays.update(
            {
                _nth_weekday(year, 1, 0, 3),
                _nth_weekday(year, 2, 0, 3),
                _easter_sunday(year) - timedelta(days=2),
                _last_weekday(year, 5, 0),
                _observed_fixed(year, 7, 4),
                _nth_weekday(year, 9, 0, 1),
                _nth_weekday(year, 11, 3, 4),
                _observed_fixed(year, 12, 25),
            }
        )
        if year >= 2022:
            holidays.add(_observed_fixed(year, 6, 19))
    return holidays


def validate_asset_series(
    df: pd.DataFrame,
    asset: str,
    expected_rows: int = 120,
    ignore_weekends: bool = False,
    calendar_mode: str | None = None,
    holidays: Iterable[date | str] | None = None,
) -> ValidationReport:
    """Retourne un rapport invalide pour une série vide ou avec des anomalies.

    ``calendar_mode='calendar'`` compte tous les jours; ``'business'`` exclut
    weekends et jours fériés courants des marchés actions américains. Le
    paramètre historique ``ignore_weekends`` reste compatible avec l'interface.
    """
    if calendar_mode is None:
        calendar_mode = "business" if ignore_weekends else "calendar"
    if calendar_mode not in {"calendar", "business"}:
        raise ValueError("calendar_mode doit valoir 'calendar' ou 'business'.")

    if df.empty:
        return ValidationReport(
            asset=asset,
            total_rows=0,
            expected_rows=expected_rows,
            is_valid=False,
        )

    ordered = df.sort_values("date").reset_index(drop=True)
    dates = pd.to_datetime(ordered["date"], errors="coerce").dt.date

    invalid_prices = int((ordered["price"].isna() | (ordered["price"] <= 0)).sum())
    invalid_volumes = int((ordered["volume"].isna() | (ordered["volume"] < 0)).sum())
    dup_mask = dates.duplicated(keep="first")
    duplicate_dates = sorted(set(dates[dup_mask].tolist()))
    unique_dates = sorted(set(dates.dropna().tolist()))
    missing_dates: list[date] = []

    if unique_dates:
        custom_holidays = {
            pd.Timestamp(day).date() for day in (holidays or ())
        }
        closed = _us_market_holidays(unique_dates[0], unique_dates[-1]) | custom_holidays
        for idx in range(1, len(unique_dates)):
            previous, current = unique_dates[idx - 1], unique_dates[idx]
            gap = (current - previous).days
            if gap <= 1:
                continue
            for offset in range(1, gap):
                missing_day = previous + timedelta(days=offset)
                if calendar_mode == "business":
                    if missing_day.weekday() >= 5 or missing_day in closed:
                        continue
                missing_dates.append(missing_day)

    is_valid = (
        len(ordered) == expected_rows
        and invalid_prices == 0
        and invalid_volumes == 0
        and len(missing_dates) == 0
        and len(duplicate_dates) == 0
        and not dates.isna().any()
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
