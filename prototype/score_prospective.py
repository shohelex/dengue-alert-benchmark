import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from dengue_alerts import forecast

QCOLS = [f"q{int(q * 100):02d}" for q in forecast.QUANTILES]
FORECAST_FILES = ("forecast.csv", "forecast_full_history.csv")
REFRESH_COMMAND = "python -I data/scripts/dengue_dghs_dashboard.py"
BASELINE = "seasonal_naive"


class FrozenFileError(RuntimeError):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_sums(fdir):
    path = Path(fdir) / "SHA256SUMS"
    if not path.is_file():
        raise FrozenFileError(f"{path} not found")
    sums = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9A-Fa-f]{64}) [ *](.+)", line.strip())
        name = match.group(2) if match else ""
        if not match or Path(name).name != name or name in (".", ".."):
            raise FrozenFileError(f"bad SHA256SUMS line: {line!r}")
        sums[name] = match.group(1).lower()
    if not sums:
        raise FrozenFileError(f"{path} is empty")
    return sums


def verify_checksums(fdir):
    fdir = Path(fdir)
    sums = read_sums(fdir)
    problems = []
    for name, digest in sums.items():
        p = fdir / name
        if not p.is_file():
            problems.append(f"{name}: missing")
        elif sha256(p) != digest:
            problems.append(f"{name}: checksum differs from SHA256SUMS")
    if "forecast.csv" not in sums:
        problems.append("forecast.csv: not listed in SHA256SUMS")
    if problems:
        raise FrozenFileError("refusing to score, frozen files changed: " + "; ".join(problems))
    return sums


def realized_series():
    from dengue_alerts import realdata
    return realdata.national_monthly()


def score_rows(fc, series):
    fc = fc.copy()
    fc["target_month"] = pd.to_datetime(fc["target_month"])
    fc["origin"] = pd.to_datetime(fc["origin"])
    obs = series[["city", "month", "y"]].rename(columns={"month": "target_month"}).copy()
    obs["target_month"] = pd.to_datetime(obs["target_month"])
    obs = obs.dropna(subset=["y"]).drop_duplicates(["city", "target_month"], keep="last")
    m = fc.merge(obs, on=["city", "target_month"], how="inner")
    m = m[(m["target_month"] > m["origin"]) & m[QCOLS].notna().all(axis=1)].reset_index(drop=True)
    if m.empty:
        return m.assign(abs_err=[], wis=[], covered_50=[], covered_90=[])
    q = m[QCOLS].to_numpy(float)
    y = m["y"].to_numpy(float)
    m["abs_err"] = np.abs(y - q[:, 2])
    m["wis"] = forecast.wis(y, q)
    m["covered_50"] = (y >= q[:, 1]) & (y <= q[:, 3])
    m["covered_90"] = (y >= q[:, 0]) & (y <= q[:, 4])
    return m


def summarize(rows):
    cols = ["run", "model", "h", "n", "first_target", "last_target", "mae", "wis", "rel_wis",
            "coverage_50", "coverage_90"]
    if rows.empty:
        return pd.DataFrame(columns=cols)
    agg = dict(n=("y", "size"), first_target=("target_month", "min"), last_target=("target_month", "max"),
               mae=("abs_err", "mean"), wis=("wis", "mean"), coverage_50=("covered_50", "mean"),
               coverage_90=("covered_90", "mean"))
    by_h = rows.groupby(["run", "model", "h"]).agg(**agg).reset_index()
    by_h["h"] = by_h["h"].astype(int).astype(str)
    overall = rows.groupby(["run", "model"]).agg(**agg).reset_index().assign(h="all")
    out = pd.concat([overall, by_h], ignore_index=True)
    base = rows[rows["model"] == BASELINE][["run", "city", "target_month", "h", "wis"]].rename(
        columns={"wis": "base_wis"})
    rel = rows.merge(base, on=["run", "city", "target_month", "h"], how="inner")
    rel_all = rel.groupby(["run", "model"])[["wis", "base_wis"]].sum().reset_index().assign(h="all")
    rel_h = rel.groupby(["run", "model", "h"])[["wis", "base_wis"]].sum().reset_index()
    rel_h["h"] = rel_h["h"].astype(int).astype(str)
    rel = pd.concat([rel_all, rel_h], ignore_index=True)
    rel["rel_wis"] = np.where(rel["base_wis"] > 0, rel["wis"] / rel["base_wis"].where(rel["base_wis"] > 0), np.nan)
    out = out.merge(rel[["run", "model", "h", "rel_wis"]], on=["run", "model", "h"], how="left")
    out["_overall"] = out["h"] != "all"
    out["_h"] = pd.to_numeric(out["h"], errors="coerce").fillna(0)
    out = out.sort_values(["run", "_overall", "_h", "wis"]).drop(columns=["_overall", "_h"])
    for c in ("first_target", "last_target"):
        out[c] = pd.to_datetime(out[c]).dt.strftime("%Y-%m")
    return out[cols].reset_index(drop=True)


def _md_table(df):
    def fmt(v):
        if isinstance(v, (float, np.floating)):
            return "" if np.isnan(v) else (f"{v:.2f}" if abs(v) < 10 else f"{v:,.0f}")
        return str(v)
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    lines += ["| " + " | ".join(fmt(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(lines)


def markdown_report(summary, rows, fdir, snapshot, sums, config):
    snap = f"{pd.Timestamp(snapshot):%Y-%m-%d}"
    lines = [f"# Prospective forecast scores, data snapshot {snap}", "",
             f"- Frozen forecast: `{Path(fdir).as_posix()}`"
             + (f", origin {config.get('origin')}, created {config.get('created_utc')}" if config else ""),
             f"- Checksums verified for {len(sums)} frozen files: {', '.join(sorted(sums))}",
             f"- Realized data: national monthly admissions, DGHS dashboard last updated {snap}; "
             f"that month is partial and is not scored. Refresh with `{REFRESH_COMMAND}`.",
             "- WIS: weighted interval score with the median and the 50% and 90% intervals "
             "(Bracher et al. 2021, doi:10.1371/journal.pcbi.1008618); rel_wis is relative to "
             f"`{BASELINE}` on the same targets (below 1 is better).", ""]
    if rows.empty:
        lines += ["No target month of the frozen forecast has been observed yet.", ""]
        return "\n".join(lines)
    months = sorted(pd.to_datetime(rows["target_month"]).dt.strftime("%Y-%m").unique())
    lines += [f"Observed target months: {', '.join(months)}.", ""]
    for run, s in summary.groupby("run", sort=False):
        lines += [f"## {run}: all observed horizons", "",
                  _md_table(s[s["h"] == "all"].drop(columns=["run", "h"])), "",
                  f"## {run}: by horizon (months ahead)", "",
                  _md_table(s[s["h"] != "all"].drop(columns=["run"])), ""]
    obs = (rows[["target_month", "y"]].drop_duplicates("target_month").sort_values("target_month")
           .assign(target_month=lambda d: d["target_month"].dt.strftime("%Y-%m")))
    lines += ["## Realized values", "", _md_table(obs.rename(columns={"y": "admissions"})), ""]
    return "\n".join(lines)


def score_prospective(fdir, series=None, snapshot=None):
    fdir = Path(fdir)
    sums = verify_checksums(fdir)
    before = {name: sha256(fdir / name) for name in sums}
    if series is None:
        series, snapshot = realized_series()
    snapshot = pd.Timestamp(snapshot if snapshot is not None else series["month"].max())
    config = {}
    if "config.json" in sums:
        config = json.loads((fdir / "config.json").read_text(encoding="utf-8"))
    parts = []
    for name in FORECAST_FILES:
        if name in sums:
            fc = pd.read_csv(fdir / name)
            parts.append(score_rows(fc, series).assign(run=Path(name).stem))
    rows = pd.concat(parts, ignore_index=True)
    summary = summarize(rows)
    stem = f"scores_{snapshot:%Y-%m-%d}"
    csv_path, md_path = fdir / f"{stem}.csv", fdir / f"{stem}.md"
    for p in (csv_path, md_path):
        if p.name in sums or p.name == "SHA256SUMS":
            raise FrozenFileError(f"refusing to overwrite frozen file {p.name}")
    summary.to_csv(csv_path, index=False)
    md_path.write_text(markdown_report(summary, rows, fdir, snapshot, sums, config), encoding="utf-8")
    after = {name: sha256(fdir / name) for name in sums}
    if after != before:
        raise FrozenFileError("frozen files changed while scoring")
    return summary, csv_path, md_path


def main(argv):
    if len(argv) != 1:
        print("Usage: python -I prototype/score_prospective.py <frozen forecast dir>", file=sys.stderr)
        return 2
    try:
        summary, csv_path, md_path = score_prospective(argv[0])
    except FrozenFileError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"wrote {csv_path} and {md_path} ({int((summary['h'] == 'all').sum())} model rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
