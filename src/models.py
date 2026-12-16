"""Modèles de données et structures de résultats partagés (Personne A & B)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal
import pandas as pd

REQUIRED_COLUMNS: tuple[str, str, str, str] = ("date", "asset", "price", "volume")

TrendPosition = Literal["ABOVE", "BELOW", "NEUTRAL"]
SignalAction = Literal["BUY", "SELL"]
CalendarMode = Literal["calendar", "business"]
DataSourceName = Literal["sample", "yahoo"]


@dataclass
class AssetValidationDetail:
    """Résultat détaillé du contrôle qualité pour un actif."""

    asset: str
    row_count: int
    invalid_price_count: int = 0
    negative_volume_count: int = 0
    nan_volume_count: int = 0
    duplicate_date_count: int = 0
    missing_date_count: int = 0
    missing_dates: list[str] = field(default_factory=list)


@dataclass
class ValidationReport:
    """Rapport global du contrôle qualité sur un jeu de données de marché."""

    is_valid: bool
    calendar_mode: CalendarMode
    total_rows: int
    assets: list[str] = field(default_factory=list)
    empty_dataset: bool = False
    empty_assets: list[str] = field(default_factory=list)
    invalid_prices: int = 0
    negative_volumes: int = 0
    nan_volumes: int = 0
    duplicate_dates: int = 0
    missing_dates: int = 0
    asset_details: dict[str, AssetValidationDetail] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SignalEvent:
    """Événement de changement d'état SMA courte vs SMA longue."""

    date: pd.Timestamp
    asset: str
    action: SignalAction
    previous_state: TrendPosition
    new_state: TrendPosition
    price: float
    sma_short: float
    sma_long: float
    relative_diff: float
    threshold: float


@dataclass
class ThresholdComparison:
    """Comparaison descriptive des signaux sous deux seuils distincts."""

    threshold_1: float
    threshold_2: float
    signals_1: list[SignalEvent]
    signals_2: list[SignalEvent]
    summary_df: pd.DataFrame
