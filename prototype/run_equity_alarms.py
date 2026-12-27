import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_equity
from dengue_alerts import equity, realcheck

RECORDS, SPANS = [], []
_original_eval = realcheck.evaluate_unit_season
_original_run_city = run_equity.run_city
FIELDS = ("epidemic", "detected", "lag", "detected_by_onset", "pre_onset_alarms", "pre_onset_weeks")


def _recording_eval(alarms, onset, *args, **kwargs):
    RECORDS.append(np.array(alarms, dtype=bool, copy=True))
    return _original_eval(alarms, onset, *args, **kwargs)


def _noting_run_city(city, *args, **kwargs):
    start = len(RECORDS)
    result = _original_run_city(city, *args, **kwargs)
    SPANS.append((city, start, len(RECORDS), result))
    return result


def _same(a, b):
    if pd.isna(a) and pd.isna(b):
        return True
    if pd.isna(a) or pd.isna(b):
        return False
    return float(a) == float(b)


def check(rows, records, label):
    assert len(rows) == len(records), (label, len(rows), len(records))
    for row, rec in zip(rows.itertuples(index=False), records):
        assert rec.shape == (equity.N_WEEKS,), (label, rec.shape)
        onset = None if pd.isna(row.onset_week) else int(row.onset_week)
        again = _original_eval(rec, onset)
        bad = [k for k in FIELDS if not _same(again[k], getattr(row, k))]
        if bad:
            raise SystemExit(f"{label}: record of {row.cell} {row.year} {row.rule} does not reproduce {bad}")


def main():
    realcheck.evaluate_unit_season = _recording_eval
    run_equity.run_city = _noting_run_city
    run_equity.main()
    out = Path(sys.argv[2]).expanduser()
    matched = "--match-false-alarms" in sys.argv
    det_alarms, m_alarms = [], []
    for city, start, end, (det, m_det, _) in SPANS:
        recs = RECORDS[start:end]
        n_det = len(det)
        check(det, recs[:n_det], f"{city} planned")
        det_alarms += recs[:n_det]
        if matched:
            n_cy = len(det.drop_duplicates(["cell", "year"]))
            quiet = recs[n_det:n_det + n_cy]
            assert all(not q.any() for q in quiet), f"{city}: the quiet-week calls of audit_matched were not all-zero"
            rest = recs[n_det + n_cy:]
            check(m_det, rest, f"{city} matched")
            m_alarms += rest
        else:
            assert end - start == n_det, city
    for sub, alarms in (("", det_alarms), ("matched", m_alarms)):
        if sub == "matched" and not matched:
            continue
        written = pd.read_csv(out / sub / "detail.csv.gz")
        mine = pd.concat([s[3][0 if sub == "" else 1] for s in SPANS], ignore_index=True)
        assert len(written) == len(mine) == len(alarms), (sub, len(written), len(mine), len(alarms))
        for col in ("cell", "year", "rule", "detected", "pre_onset_alarms"):
            w = written[col].astype(object).where(written[col].notna(), "NA").map(str).to_numpy()
            m = mine[col].astype(object).where(mine[col].notna(), "NA").map(str).to_numpy()
            assert (w == m).all(), (sub, col)
        np.savez_compressed(out / sub / "alarms.npz", alarms=np.vstack(alarms))
        print(f"alarms kept: {out / sub / 'alarms.npz'} ({len(alarms)} rows, all checked)", flush=True)


if __name__ == "__main__":
    main()
