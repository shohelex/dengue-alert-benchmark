import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest

import score_prospective as sp
from dengue_alerts import forecast

ORIGIN = pd.Timestamp("2026-09-01")
SNAPSHOT = pd.Timestamp("2027-01-15")


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def make_frozen(tmp_path, horizons=6):
    fdir = tmp_path / "prospective" / "2026-10-20"
    fdir.mkdir(parents=True)
    rows = []
    for h in range(1, horizons + 1):
        tm = ORIGIN + pd.DateOffset(months=h)
        rows.append({"model": "seasonal_naive", "city": "bangladesh", "origin": ORIGIN, "target_month": tm, "h": h,
                     "q05": 50, "q25": 80, "q50": 100, "q75": 120, "q95": 150})
        rows.append({"model": "ensemble", "city": "bangladesh", "origin": ORIGIN, "target_month": tm, "h": h,
                     "q05": 90, "q25": 95, "q50": 100, "q75": 105, "q95": 110})
    pd.DataFrame(rows).to_csv(fdir / "forecast.csv", index=False)
    pd.DataFrame({"month": pd.date_range("2025-01-01", ORIGIN, freq="MS"), "y": 100.0,
                  "city": "bangladesh"}).to_csv(fdir / "training_series.csv", index=False)
    (fdir / "config.json").write_text(json.dumps({"origin": "2026-09", "quantiles": forecast.QUANTILES}),
                                      encoding="utf-8")
    names = ["forecast.csv", "training_series.csv", "config.json"]
    (fdir / "SHA256SUMS").write_text("\n".join(f"{_sha(fdir / n)}  {n}" for n in names) + "\n", encoding="utf-8")
    return fdir


def realized():
    months = pd.date_range("2025-01-01", "2026-12-01", freq="MS")
    y = np.full(len(months), 100.0)
    y[-2], y[-1] = 130.0, 200.0
    return pd.DataFrame({"month": months, "y": y, "city": "bangladesh"})


def test_scores_observed_targets_by_horizon(tmp_path):
    fdir = make_frozen(tmp_path)
    summary, csv_path, md_path = sp.score_prospective(fdir, realized(), SNAPSHOT)
    assert csv_path.name == "scores_2027-01-15.csv" and md_path.name == "scores_2027-01-15.md"
    assert csv_path.is_file() and md_path.is_file()
    s = summary[summary["run"] == "forecast"].set_index(["model", "h"])
    assert set(s.index.get_level_values("h")) == {"all", "1", "2", "3"}
    ens, naive = s.loc[("ensemble", "all")], s.loc[("seasonal_naive", "all")]
    assert ens["n"] == 3 and ens["mae"] == pytest.approx((0 + 30 + 100) / 3)
    assert ens["coverage_50"] == pytest.approx(1 / 3) and ens["coverage_90"] == pytest.approx(1 / 3)
    assert naive["coverage_50"] == pytest.approx(1 / 3) and naive["coverage_90"] == pytest.approx(2 / 3)
    q = np.array([[90, 95, 100, 105, 110]] * 3, float)
    assert ens["wis"] == pytest.approx(forecast.wis(np.array([100, 130, 200.0]), q).mean())
    assert naive["rel_wis"] == pytest.approx(1.0)
    assert ens["rel_wis"] == pytest.approx(ens["wis"] / naive["wis"])
    assert s.loc[("ensemble", "1"), "wis"] == pytest.approx((0.25 * 10 + 0.05 * 20) / 2.5)
    back = pd.read_csv(csv_path)
    assert len(back) == len(summary)
    text = md_path.read_text(encoding="utf-8")
    assert "2026-10, 2026-11, 2026-12" in text and sp.REFRESH_COMMAND in text


def test_frozen_files_untouched(tmp_path):
    fdir = make_frozen(tmp_path)
    before = {p.name: p.read_bytes() for p in fdir.iterdir()}
    sp.score_prospective(fdir, realized(), SNAPSHOT)
    for name, data in before.items():
        assert (fdir / name).read_bytes() == data
    assert {p.name for p in fdir.iterdir()} - set(before) == {"scores_2027-01-15.csv", "scores_2027-01-15.md"}


def test_refuses_changed_or_missing_files(tmp_path):
    fdir = make_frozen(tmp_path)
    fc = fdir / "forecast.csv"
    fc.write_text(fc.read_text(encoding="utf-8").replace("100", "101", 1), encoding="utf-8")
    with pytest.raises(sp.FrozenFileError, match="forecast.csv"):
        sp.score_prospective(fdir, realized(), SNAPSHOT)
    assert not list(fdir.glob("scores_*"))
    fdir2 = make_frozen(tmp_path / "b")
    (fdir2 / "config.json").unlink()
    with pytest.raises(sp.FrozenFileError, match="config.json: missing"):
        sp.score_prospective(fdir2, realized(), SNAPSHOT)
    fdir3 = make_frozen(tmp_path / "c")
    (fdir3 / "SHA256SUMS").unlink()
    with pytest.raises(sp.FrozenFileError):
        sp.score_prospective(fdir3, realized(), SNAPSHOT)
    assert sp.main([str(fdir)]) == 1


def test_nothing_observed_yet(tmp_path):
    fdir = make_frozen(tmp_path)
    series = realized()
    series = series[series["month"] <= ORIGIN]
    summary, csv_path, md_path = sp.score_prospective(fdir, series, pd.Timestamp("2026-10-20"))
    assert summary.empty and csv_path.is_file()
    assert "has been observed yet" in md_path.read_text(encoding="utf-8")


def test_sums_formats_and_bad_lines(tmp_path):
    fdir = make_frozen(tmp_path)
    sums = (fdir / "SHA256SUMS").read_text(encoding="utf-8")
    (fdir / "SHA256SUMS").write_text(sums.replace("  ", " *"), encoding="utf-8")
    assert set(sp.read_sums(fdir)) == {"forecast.csv", "training_series.csv", "config.json"}
    for text in (sums + f"{'0' * 64}  ../forecast.csv\n", sums + f"{'z' * 64}  x.csv\n",
                 sums + f"{'0' * 64}  ..\n", "\n"):
        (fdir / "SHA256SUMS").write_text(text, encoding="utf-8")
        with pytest.raises(sp.FrozenFileError):
            sp.read_sums(fdir)


def test_unlisted_forecast_and_frozen_name_refused(tmp_path):
    fdir = make_frozen(tmp_path)
    lines = (fdir / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    (fdir / "SHA256SUMS").write_text("\n".join(l for l in lines if "forecast.csv" not in l) + "\n",
                                     encoding="utf-8")
    with pytest.raises(sp.FrozenFileError, match="not listed"):
        sp.score_prospective(fdir, realized(), SNAPSHOT)
    fdir2 = make_frozen(tmp_path / "b")
    (fdir2 / "scores_2027-01-15.csv").write_text("frozen\n", encoding="utf-8")
    with (fdir2 / "SHA256SUMS").open("a", encoding="utf-8") as f:
        f.write(f"{_sha(fdir2 / 'scores_2027-01-15.csv')}  scores_2027-01-15.csv\n")
    with pytest.raises(sp.FrozenFileError, match="overwrite"):
        sp.score_prospective(fdir2, realized(), SNAPSHOT)
    assert (fdir2 / "scores_2027-01-15.csv").read_text(encoding="utf-8") == "frozen\n"


def test_nan_quantiles_zero_counts_and_full_history_run(tmp_path):
    fdir = make_frozen(tmp_path)
    fc = pd.read_csv(fdir / "forecast.csv")
    fc.loc[(fc["model"] == "ensemble") & (fc["h"] == 1), "q95"] = np.nan
    fc.to_csv(fdir / "forecast.csv", index=False)
    fc.to_csv(fdir / "forecast_full_history.csv", index=False)
    names = ["forecast.csv", "forecast_full_history.csv", "config.json"]
    (fdir / "SHA256SUMS").write_text("\n".join(f"{_sha(fdir / n)}  {n}" for n in names) + "\n", encoding="utf-8")
    series = realized()
    series.loc[series["month"] == "2026-10-01", "y"] = 0.0
    series.loc[series["month"] == "2026-11-01", "y"] = np.nan
    summary, _, _ = sp.score_prospective(fdir, series, SNAPSHOT)
    assert set(summary["run"]) == {"forecast", "forecast_full_history"}
    s = summary[summary["run"] == "forecast"].set_index(["model", "h"])
    assert s.loc[("ensemble", "all"), "n"] == 1 and s.loc[("seasonal_naive", "all"), "n"] == 2
    assert not summary[["mae", "wis", "coverage_50", "coverage_90"]].isna().any().any()
    assert s.loc[("seasonal_naive", "1"), "mae"] == 100 and s.loc[("seasonal_naive", "1"), "coverage_90"] == 0
    assert s.loc[("ensemble", "3"), "rel_wis"] == pytest.approx(
        s.loc[("ensemble", "3"), "wis"] / s.loc[("seasonal_naive", "3"), "wis"])


def test_reads_real_freeze_output(tmp_path):
    pytest.importorskip("matplotlib")
    import real_forecast
    raw = real_forecast.REPO_DIR / "data" / "raw"
    if not all((raw / p).is_file() for p in ("dengue/opendengue_bangladesh.csv", "dengue/dghs_dashboard_series.csv",
                                            "weather/nasa_power_daily_cities.csv")):
        pytest.skip("raw inputs not present")
    fdir = make_frozen(tmp_path)
    fc = pd.read_csv(fdir / "forecast.csv")
    series = pd.read_csv(fdir / "training_series.csv")
    plans = {"prospective": ("2021-10-01", "2026-09-01", 6)}
    real_forecast.freeze(fc, fc, series, pd.Timestamp("2026-10-19"), plans, ["seasonal_naive"], fdir)
    assert set(sp.verify_checksums(fdir)) == {"forecast.csv", "forecast_full_history.csv", "training_series.csv",
                                              "config.json"}
    summary, _, md_path = sp.score_prospective(fdir, realized(), SNAPSHOT)
    assert set(summary["run"]) == {"forecast", "forecast_full_history"}
    assert "origin 2026-09" in md_path.read_text(encoding="utf-8")
