"""Générateur reproductible de 120 relevés quotidiens pour cinq actifs fictifs."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

ASSETS: tuple[str, ...] = ("ALPHA", "BETA", "GAMMA", "DELTA", "EPSILON")
NUM_DAYS: int = 120
START_DATE: str = "2026-01-01"
DEFAULT_OUTPUT_PATH: Path = Path(__file__).resolve().parent / "market_data.csv"


def generate_sample_market_data(
    num_days: int = NUM_DAYS,
    start_date: str = START_DATE,
    seed: int = 42,
    output_path: str | Path | None = DEFAULT_OUTPUT_PATH,
) -> pd.DataFrame:
    """Génère un jeu de données fictif déterministe au format date, asset, price, volume.

    Paramètres
    ----------
    num_days : int
        Nombre de relevés quotidiens par actif (120 par défaut).
    start_date : str
        Date de départ au format ISO YYYY-MM-DD.
    seed : int
        Graine aléatoire pour assurer la reproductibilité.
    output_path : str | Path | None
        Chemin CSV de sortie. Si None, n'écrit pas de fichier sur disque.
    """
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start=start_date, periods=num_days, freq="D")

    asset_configs = {
        "ALPHA": {"base": 100.0, "drift": 0.12, "amp": 8.0, "period": 28.0, "vol_base": 15000},
        "BETA": {"base": 220.0, "drift": -0.05, "amp": 15.0, "period": 22.0, "vol_base": 9500},
        "GAMMA": {"base": 55.0, "drift": 0.08, "amp": 5.5, "period": 34.0, "vol_base": 28000},
        "DELTA": {"base": 340.0, "drift": 0.03, "amp": 20.0, "period": 25.0, "vol_base": 6200},
        "EPSILON": {"base": 145.0, "drift": 0.15, "amp": 11.0, "period": 19.0, "vol_base": 12400},
    }

    rows: list[dict[str, object]] = []
    t = np.arange(num_days, dtype=float)

    for idx, asset in enumerate(ASSETS):
        cfg = asset_configs[asset]
        phase = idx * 0.9
        cycle = cfg["amp"] * np.sin(2.0 * np.pi * t / cfg["period"] + phase)
        noise = rng.normal(loc=0.0, scale=cfg["base"] * 0.008, size=num_days)
        prices = np.maximum(cfg["base"] + cfg["drift"] * t + cycle + noise, 1.0)

        vol_noise = rng.integers(low=-2000, high=3500, size=num_days)
        volumes = np.maximum(cfg["vol_base"] + vol_noise, 0)

        for day, price, volume in zip(dates, prices, volumes):
            rows.append(
                {
                    "date": day.strftime("%Y-%m-%d"),
                    "asset": asset,
                    "price": round(float(price), 2),
                    "volume": int(volume),
                }
            )

    df = pd.DataFrame(rows, columns=["date", "asset", "price", "volume"])

    if output_path is not None:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out, index=False)

    return df


if __name__ == "__main__":
    generated = generate_sample_market_data()
    print(f"Jeu généré : {len(generated)} lignes pour {generated['asset'].nunique()} actifs.")
