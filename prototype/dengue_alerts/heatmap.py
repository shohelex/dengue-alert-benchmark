import folium
import h3
import numpy as np
import pandas as pd

from .privacy import laplace_counts, suppress_small


def cell_counts(rep, cells, start, end, statuses=("confirmed", "suspected")):
    sel = rep[(rep["submitted_at"] >= start) & (rep["submitted_at"] < end) & rep["case_status"].isin(statuses)]
    col = "h3_cell" if "h3_cell" in sel else None
    if col is None:
        sel = sel.assign(h3_cell=[h3.latlng_to_cell(a, b, 8) for a, b in zip(sel["lat"], sel["lon"])])
    cnt = sel.groupby("h3_cell").size().rename("count").reset_index()
    pop = cells.rename(columns={"h3": "h3_cell"})[["h3_cell", "city", "pop"]]
    out = pop.merge(cnt, on="h3_cell", how="left").fillna({"count": 0})
    out["rate_per_10k"] = out["count"] / out["pop"].clip(lower=1) * 1e4
    return out


def smoothed_rate(df, rings=1):
    idx = {c: i for i, c in enumerate(df["h3_cell"])}
    cnt, pop = df["count"].to_numpy(float), df["pop"].to_numpy(float)
    s_cnt, s_pop = np.zeros_like(cnt), np.zeros_like(pop)
    for i, c in enumerate(df["h3_cell"]):
        nb = [idx[x] for x in h3.grid_disk(c, rings) if x in idx]
        s_cnt[i], s_pop[i] = cnt[nb].sum(), pop[nb].sum()
    out = df.copy()
    out["smoothed_rate_per_10k"] = s_cnt / np.maximum(s_pop, 1) * 1e4
    return out


def public_layer(df, k, epsilon, rng):
    out = df.copy()
    out["count_public"] = laplace_counts(out["count"].to_numpy(), epsilon, rng)
    out.loc[~suppress_small(out["count_public"], k), "count_public"] = np.nan
    out["rate_public_per_10k"] = out["count_public"] / out["pop"].clip(lower=1) * 1e4
    return out


def hotspots(df, col, top_share=0.1):
    vals = df[col].fillna(-1).to_numpy()
    k = max(1, int(round(top_share * len(df))))
    order = np.argsort(-vals)[:k]
    return set(df["h3_cell"].to_numpy()[order])


def jaccard(a, b):
    return len(a & b) / max(len(a | b), 1)


def folium_map(df, value_col, title, path, center=None):
    df = df.dropna(subset=[value_col])
    if center is None:
        lat = np.mean([h3.cell_to_latlng(c)[0] for c in df["h3_cell"]]) if len(df) else 23.78
        lon = np.mean([h3.cell_to_latlng(c)[1] for c in df["h3_cell"]]) if len(df) else 90.40
        center = [lat, lon]
    m = folium.Map(location=center, zoom_start=11, tiles="OpenStreetMap", control_scale=True)
    vmax = max(df[value_col].quantile(0.98), 1e-9) if len(df) else 1.0
    for _, r in df.iterrows():
        v = min(r[value_col] / vmax, 1.0)
        color = f"#{int(255):02x}{int(255 * (1 - v)):02x}{int(80 * (1 - v)):02x}"
        boundary = [list(p) for p in h3.cell_to_boundary(r["h3_cell"])]
        folium.Polygon(boundary, color=None, fill=True, fill_color=color, fill_opacity=0.15 + 0.55 * v,
                       tooltip=f"{r['h3_cell']}: {r[value_col]:.2f}").add_to(m)
    title_html = f'<div style="position:fixed;top:10px;left:50px;z-index:9999;background:white;padding:6px;' \
                 f'border:1px solid #888;font-size:13px">{title}</div>'
    m.get_root().html.add_child(folium.Element(title_html))
    m.save(str(path))
    return path
