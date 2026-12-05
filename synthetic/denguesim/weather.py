import warnings

import numpy as np
import pandas as pd

from .config import RAW_DIR
from .geo import normalise_city

COLUMN_ALIASES = {
    "t2m": "t_mean", "t2m_max": "t_max", "t2m_min": "t_min",
    "prectotcorr": "rain_mm", "prectot": "rain_mm", "rh2m": "rh", "ws2m": "wind",
}


def load_weather(city_keys):
    path = RAW_DIR / "weather" / "nasa_power_daily_cities.csv"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; run the data download scripts first.")
    df = pd.read_csv(path)
    df.columns = [COLUMN_ALIASES.get(c.lower(), c.lower()) for c in df.columns]
    df["city_key"] = df["city"].map(normalise_city)
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["city_key"].isin(city_keys)].copy()
    for col in ("t_mean", "t_max", "t_min", "rain_mm", "rh"):
        if col in df:
            df.loc[df[col] <= -900, col] = np.nan
            df[col] = df.groupby("city_key")[col].transform(lambda s: s.interpolate(limit_direction="both"))
    missing = set(city_keys) - set(df["city_key"])
    if missing:
        warnings.warn(f"No weather for {sorted(missing)}; borrowing the nearest city's series is not implemented.")
    return df.sort_values(["city_key", "date"]).reset_index(drop=True)


def _briere(T, c, T0, Tm):
    out = c * T * (T - T0) * np.sqrt(np.clip(Tm - T, 0, None))
    return np.where((T > T0) & (T < Tm), out, 0.0)


def _quadratic(T, c, T0, Tm):
    out = -c * (T - T0) * (T - Tm)
    return np.where((T > T0) & (T < Tm), out, 0.0)


def trait(T, spec):
    fn = _briere if spec["form"] == "briere" else _quadratic
    return fn(np.asarray(T, dtype=float), spec["c"], spec["T0"], spec["Tm"])


def city_drivers(weather_city, dates, params):
    tt = params("transmission.thermal_traits")
    w = weather_city.set_index("date")[["t_mean", "rain_mm"]].astype(float)
    span = pd.date_range(dates[0] - pd.Timedelta(days=90), dates[-1])
    w = w.reindex(span).interpolate(limit_direction="both")
    T = w["t_mean"].rolling(params("transmission.temperature_smoothing_days"), min_periods=1).mean()
    rain = w["rain_mm"].fillna(0)
    r30 = rain.rolling(params("transmission.rain_window_days"), min_periods=1).sum()
    r30 = r30.shift(params("transmission.rain_lag_days")).bfill()
    T, r30 = T.loc[dates].to_numpy(), r30.loc[dates].to_numpy()

    grid = np.linspace(10, 40, 601)
    abundance = lambda x: (trait(x, tt["EFD"]) * trait(x, tt["pEA"]) * trait(x, tt["MDR"])
                           * trait(x, tt["lf"]) ** 2)
    m_rel = abundance(T) / abundance(grid).max()
    floor = params("transmission.habitat_floor")
    habitat = floor + (1 - floor) * (1 - np.exp(-r30 / params("transmission.rain_half_saturation_mm")))
    lf = np.clip(trait(T, tt["lf"]), 1.0, None)
    return {
        "T": T, "rain30": r30,
        "a": trait(T, tt["a"]), "b": trait(T, tt["b"]), "c": trait(T, tt["c"]),
        "pdr": trait(T, tt["PDR"]), "mu": 1.0 / lf,
        "m_rel": m_rel, "habitat": habitat,
    }
