import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest

from dengue_alerts import privacy


def test_pseudonyms_are_keyed_and_stable():
    a = privacy.pseudonymise(["acc1", "acc2", "acc1", ""], "k1")
    b = privacy.pseudonymise(["acc1"], "k2")
    assert a[0] == a[2] and a[0] != a[1]
    assert a[3] == ""
    assert a[0] != b[0]
    assert "acc1" not in a[0]


def test_planar_laplace_mean_displacement():
    rng = np.random.default_rng(0)
    lat = np.full(20000, 23.8)
    lon = np.full(20000, 90.4)
    eps = 0.01
    plat, plon = privacy.planar_laplace(lat, lon, eps, rng)
    d = np.hypot((plat - lat) * privacy.METRES_PER_DEG_LAT,
                 (plon - lon) * privacy.METRES_PER_DEG_LAT * np.cos(np.radians(lat)))
    assert abs(d.mean() - privacy.expected_displacement_m(eps)) / privacy.expected_displacement_m(eps) < 0.03


def test_laplace_counts_nonnegative_and_unbiased_far_from_zero():
    rng = np.random.default_rng(1)
    noisy = privacy.laplace_counts(np.full(50000, 100), 1.0, rng)
    assert noisy.min() >= 0
    assert abs(noisy.mean() - 100) < 0.1


def test_publish_suppresses_small_cells():
    rng = np.random.default_rng(2)
    df = pd.DataFrame({"h3_cell": ["a"] * 50 + ["b"] * 2})
    out = privacy.publish_cell_counts(df, ["h3_cell"], k=10, epsilon=5.0, rng=rng)
    assert set(out["h3_cell"]) == {"a"}


def test_protect_reports_drops_identifiers_and_exact_points():
    rng = np.random.default_rng(3)
    rep = pd.DataFrame({"report_id": ["r1"], "account_id": ["u1"], "device_id": ["d1"], "facility_id": [""],
                        "lat": [23.8], "lon": [90.4], "age": [30], "case_status": ["suspected"]})
    out = privacy.protect_reports(rep, "key", 0.01, rng)
    for col in ("account_id", "device_id", "lat", "lon", "age"):
        assert col not in out.columns
    assert out["account_pseudonym"].iloc[0] != "u1"
    assert out["h3_cell"].iloc[0]


def _week_reports(n_people, reports_each=1, city="dhaka_north", cell="c1", when="2026-10-21T10:00:00+00:00"):
    rows = [{"account_pseudonym": f"p{i}", "submitted_at": when, "city": city, "h3_cell": cell}
            for i in range(n_people) for _ in range(reports_each)]
    return pd.DataFrame(rows)


def test_bound_contributions_keeps_earliest_reports_per_person():
    df = pd.DataFrame({"account_pseudonym": ["a", "a", "a", "b", "", ""],
                       "submitted_at": ["2026-01-03", "2026-01-01", "2026-01-02", "2026-01-01", "2026-01-01", "2026-01-01"]})
    out = privacy.bound_contributions(df, max_per_person=2)
    assert sorted(out.loc[out["account_pseudonym"] == "a", "submitted_at"]) == ["2026-01-01", "2026-01-02"]
    assert (out["account_pseudonym"] == "").sum() == 2


def test_keyed_laplace_is_deterministic_and_secret_dependent():
    a = privacy.keyed_laplace(["w|c1", "w|c2"], 1.0, b"s1")
    assert np.array_equal(a, privacy.keyed_laplace(["w|c1", "w|c2"], 1.0, b"s1"))
    assert not np.array_equal(a, privacy.keyed_laplace(["w|c1", "w|c2"], 1.0, b"s2"))
    assert a[0] != a[1]


def test_keyed_laplace_has_laplace_scale():
    x = privacy.keyed_laplace([f"l{i}" for i in range(20000)], 2.0, b"s")
    assert abs(np.mean(np.abs(x)) - 0.5) < 0.02


def test_weekly_release_counts_only_its_week():
    df = pd.concat([_week_reports(30), _week_reports(30, when="2026-10-28T10:00:00+00:00")])
    df["account_pseudonym"] = [f"p{i}" for i in range(len(df))]
    out, meta = privacy.weekly_release(df, "2026-W43", b"s", epsilon=1e6, k=1)
    assert out["n"].tolist() == [30] and meta["week"] == "2026-W43"


def test_weekly_release_bounds_each_person():
    out, meta = privacy.weekly_release(_week_reports(10, reports_each=5), "2026-W43", b"s", epsilon=1e6, k=1)
    assert out["n"].tolist() == [10] and meta["person_epsilon"] == 1e6


def test_weekly_release_with_domain_noises_empty_cells_and_is_pure():
    domain = pd.DataFrame({"city": ["dhaka_north"] * 3, "h3_cell": ["c1", "c2", "c3"]})
    out, meta = privacy.weekly_release(_week_reports(20), "2026-W43", b"s", epsilon=1e6, k=0, domain=domain)
    assert set(out["h3_cell"]) == {"c1", "c2", "c3"} and meta["delta"] == 0.0


def test_stability_delta():
    assert privacy.stability_delta(1.0, 5) == pytest.approx(0.5 * np.exp(-3.5))
    assert privacy.stability_delta(1.0, 1) == 1.0
    assert privacy.stability_delta(0.1, 10, max_per_person=3) == pytest.approx(0.5 * np.exp(-0.95) * 3 * np.exp(0.1))


def test_empirical_appearance_rate_matches_stability_delta():
    eps, k = 1.0, 3
    df = _week_reports(1)
    shown = np.mean([len(privacy.weekly_release(df, "2026-W43", f"s{i}".encode(), eps, k)[0]) for i in range(2000)])
    assert abs(shown - privacy.stability_delta(eps, k)) < 0.025


def test_role_views():
    df = pd.DataFrame({"report_id": ["r"], "account_pseudonym": ["p"], "lat_private": [1.0], "pregnant": ["no"]})
    assert "account_pseudonym" in privacy.view_for_role(df, "health_officer").columns
    assert "account_pseudonym" not in privacy.view_for_role(df, "analyst").columns
    with pytest.raises(PermissionError):
        privacy.view_for_role(df, "stranger")
