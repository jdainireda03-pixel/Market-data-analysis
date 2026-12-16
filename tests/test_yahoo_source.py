"""Mock Yahoo Finance responses; these tests never use the network."""

import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src import data_loader, yahoo_source
from src import real_data_fetcher
from src.yahoo_source import YahooDataError, YFRateLimitError, fetch_yahoo


class FakeYahoo:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def download(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class YahooSourceTests(unittest.TestCase):
    def test_multi_symbol_output_and_one_download(self):
        index = pd.date_range("2025-01-02", periods=2, name="Date")
        columns = pd.MultiIndex.from_tuples([
            ("Adj Close", "AAA"), ("Volume", "AAA"),
            ("Adj Close", "BBB"), ("Volume", "BBB"),
        ])
        response = pd.DataFrame([[10, 0, 20, 120], [11, 100, 21, 0]], index=index, columns=columns)
        fake = FakeYahoo(response)
        with patch.object(yahoo_source, "yf", fake):
            result = fetch_yahoo(["AAA", "BBB"], period="1mo", interval="1d")
        self.assertEqual(len(fake.calls), 1)
        self.assertTrue(fake.calls[0]["auto_adjust"])
        self.assertEqual(result.columns.tolist(), ["date", "asset", "price", "volume"])
        self.assertEqual(result.groupby("asset").size().to_dict(), {"AAA": 2, "BBB": 2})
        self.assertEqual(result.loc[result.asset == "AAA", "price"].tolist(), [10, 11])
        self.assertEqual(result.loc[result.asset == "AAA", "volume"].tolist(), [0, 100])

    def test_auto_adjusted_close_is_used_when_adj_close_is_absent(self):
        index = pd.date_range("2025-01-02", periods=1, name="Date")
        columns = pd.MultiIndex.from_tuples([("Close", "AAA"), ("Volume", "AAA")])
        fake = FakeYahoo(pd.DataFrame([[10.5, 0]], index=index, columns=columns))
        with patch.object(yahoo_source, "yf", fake):
            result = fetch_yahoo(["AAA"], period="1mo", interval="1d")
        self.assertEqual(result["price"].tolist(), [10.5])

    def test_empty_response_raises_clear_error(self):
        with patch.object(yahoo_source, "yf", FakeYahoo(pd.DataFrame())):
            with self.assertRaisesRegex(YahooDataError, "jeu vide"):
                fetch_yahoo(["AAA"], period="1mo", interval="1d")

    def test_rate_limit_reuses_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache = root / "cache"
            cache.mkdir()
            pd.DataFrame({
                "date": ["2025-01-02"], "asset": ["AAA"], "price": [10.0], "volume": [0],
            }).to_csv(cache / "AAA.csv", index=False)
            fake = FakeYahoo(YFRateLimitError())
            with patch.object(yahoo_source, "yf", fake):
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", RuntimeWarning)
                    result = data_loader.load_market_data(
                        source="yahoo", tickers=["AAA"], cache_dir=cache, force_refresh=True,
                    )
        self.assertEqual(result["price"].tolist(), [10.0])

    def test_rate_limit_without_cache_uses_sample_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake = FakeYahoo(YFRateLimitError())
            with patch.object(yahoo_source, "yf", fake):
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", RuntimeWarning)
                    result = data_loader.load_market_data(
                        source="yahoo", tickers=["AAA"], cache_dir=root / "cache",
                        sample_path=root / "sample.csv", force_refresh=True,
                    )
        self.assertEqual(set(result["asset"].unique()), {"ALPHA", "BETA", "GAMMA", "DELTA", "EPSILON"})

    def test_complete_cache_skips_yahoo(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "cache"
            cache.mkdir()
            pd.DataFrame({
                "date": ["2025-01-02"], "asset": ["AAA"], "price": [10.0], "volume": [0],
            }).to_csv(cache / "AAA.csv", index=False)
            fake = FakeYahoo(YFRateLimitError())
            with patch.object(yahoo_source, "yf", fake):
                result = data_loader.load_market_data(source="yahoo", tickers=["AAA"], cache_dir=cache)
        self.assertEqual(fake.calls, [])
        self.assertEqual(result["price"].tolist(), [10.0])

    def test_existing_app_fetcher_uses_shared_yahoo_loader(self):
        rows = pd.DataFrame({
            "date": pd.date_range("2025-01-01", periods=3),
            "asset": ["AAA"] * 3,
            "price": [10.0, 11.0, 12.0],
            "volume": [0, 1, 2],
        })
        with patch.object(real_data_fetcher, "load_market_data", return_value=rows) as loader:
            result = real_data_fetcher.fetch_real_market_data(
                tickers=["AAA"], num_days=2, output_csv=None,
            )
        loader.assert_called_once()
        self.assertTrue(loader.call_args.kwargs["force_refresh"])
        self.assertEqual(result["price"].tolist(), [11.0, 12.0])


if __name__ == "__main__":
    unittest.main()
