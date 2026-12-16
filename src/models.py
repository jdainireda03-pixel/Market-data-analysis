"""Structures de données partagées entre les modules (contrats d'interface)."""

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional


@dataclass
class ValidationReport:
    """Résultat du contrôle qualité d'une série temporelle pour un actif."""

    asset: str
    total_rows: int
    expected_rows: int
    invalid_prices_count: int = 0
    invalid_volumes_count: int = 0
    missing_dates: List[date] = field(default_factory=list)
    duplicate_dates: List[date] = field(default_factory=list)
    is_valid: bool = True


@dataclass
class SignalEvent:
    """Signal de croisement détecté entre la moyenne courte (SMA5) et longue (SMA10)."""

    date: date
    asset: str
    signal_type: str  # "BUY" (croisement haussier) ou "SELL" (croisement baissier)
    sma_short: float
    sma_long: float
    spread_pct: float
    threshold: float


@dataclass
class ThresholdComparison:
    """Comparaison descriptive des signaux détectés sous deux seuils."""

    asset: str
    threshold_1: float
    threshold_2: float
    signals_1: List[SignalEvent] = field(default_factory=list)
    signals_2: List[SignalEvent] = field(default_factory=list)

    @property
    def count_1(self) -> int:
        return len(self.signals_1)

    @property
    def count_2(self) -> int:
        return len(self.signals_2)
