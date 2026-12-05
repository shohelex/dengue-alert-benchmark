import numpy as np
import pandas as pd


def trust_flags(rep, new_account_days=3.0, burst_min=5, device_accounts_min=3):
    r = rep[["stream", "reporter_type", "submitted_at", "account_created_at"]].copy()
    acc = rep["account_pseudonym"] if "account_pseudonym" in rep else rep["account_id"]
    dev = rep["device_pseudonym"] if "device_pseudonym" in rep else rep["device_id"]
    cell = rep["h3_cell"] if "h3_cell" in rep else rep["city"]
    age_days = (r["submitted_at"] - r["account_created_at"]).dt.total_seconds() / 86400.0
    citizen_case = (r["stream"] == "citizen") & (r["reporter_type"] != "citizen_breeding_site")
    new = citizen_case & (age_days < new_account_days)
    day = r["submitted_at"].dt.floor("D")
    burst = new.groupby([cell, day]).transform("sum")
    dev_accounts = acc.groupby(dev).transform("nunique")
    out = pd.DataFrame({
        "account_age_days": age_days.round(2),
        "new_account": new,
        "new_account_burst": burst.astype(int),
        "device_accounts": dev_accounts.astype(int),
    }, index=rep.index)
    out["suspicious"] = citizen_case & (
        (new & (out["new_account_burst"] >= burst_min)) | (out["device_accounts"] >= device_accounts_min))
    return out


def evaluate(flags, truth):
    is_fake = truth["is_fake"].to_numpy(bool)
    sybil = truth["sybil_campaign"].fillna("").to_numpy() != ""
    flag = flags["suspicious"].to_numpy(bool)
    tp = int((flag & is_fake).sum())
    return {
        "flagged": int(flag.sum()),
        "precision": tp / max(int(flag.sum()), 1),
        "recall_all_fakes": tp / max(int(is_fake.sum()), 1),
        "recall_sybil": int((flag & sybil).sum()) / max(int(sybil.sum()), 1),
        "recall_random_spam": int((flag & is_fake & ~sybil).sum()) / max(int((is_fake & ~sybil).sum()), 1),
        "false_flag_rate_genuine": int((flag & ~is_fake).sum()) / max(int((~is_fake).sum()), 1),
    }
