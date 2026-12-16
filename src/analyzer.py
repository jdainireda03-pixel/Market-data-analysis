"""Exigence 2 : Calculs de variations, moyennes mobiles (SMA 5 et 10) et calcul formel."""

from typing import Dict
import numpy as np
import pandas as pd
import sympy as sp


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Calcule les variations et moyennes mobiles sur 5 et 10 observations.

    Traitement d'une valeur précédente nulle (0 ou NaN) :
    - `variation_pct` vaut NaN (évite la division par zéro)
    - `prev_zero_flag` vaut True si P_{t-1} == 0 ou NaN.
    Une série de moins de 10 observations produit uniquement des NaN pour `sma_10`.
    """
    result = df.sort_values("date").reset_index(drop=True).copy()
    prev_price = result["price"].shift(1)

    result["prev_zero_flag"] = prev_price.isna() | (prev_price == 0)
    result["variation_abs"] = np.where(
        prev_price.isna(), np.nan, result["price"] - prev_price
    )
    result["variation_pct"] = np.where(
        result["prev_zero_flag"], np.nan, (result["price"] - prev_price) / prev_price
    )

    result["sma_5"] = result["price"].rolling(window=5, min_periods=5).mean()
    result["sma_10"] = result["price"].rolling(window=10, min_periods=10).mean()
    return result


def get_symbolic_formulas() -> Dict[str, str]:
    """Retourne les expressions formelles (SymPy) utilisées dans l'analyse descriptive."""
    p_t, p_prev = sp.symbols("P_t P_{t-1}")
    variation_pct = (p_t - p_prev) / p_prev

    n = sp.Symbol("N", positive=True, integer=True)
    i = sp.Symbol("i", integer=True)
    p_i = sp.IndexedBase("P")
    sma_expr = sp.Sum(p_i[i], (i, 0, n - 1)) / n

    return {
        "variation_pct_latex": sp.latex(variation_pct),
        "sma_latex": sp.latex(sma_expr),
        "sma_5_str": "SMA_5(t) = (1/5) * sum_{k=0}^{4} P_{t-k}",
        "sma_10_str": "SMA_10(t) = (1/10) * sum_{k=0}^{9} P_{t-k}",
    }
