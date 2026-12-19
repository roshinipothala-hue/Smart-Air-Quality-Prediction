"""Feature engineering for coupled weather–chemistry ML forecasting."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from app.utils.meteorology import estimate_vertical_profile_and_inversion, wind_to_uv

POLLUTANT_TARGETS = ["pm25", "pm10", "nox", "o3"]

FEATURE_COLUMNS = [
    "hour_sin",
    "hour_cos",
    "doy_sin",
    "doy_cos",
    "temperature_c",
    "humidity_pct",
    "surface_pressure_hpa",
    "precipitation_mm",
    "cloud_cover_pct",
    "wind_speed_ms",
    "wind_u",
    "wind_v",
    "solar_radiation_wm2",
    "pbl_height_m",
    "inversion_strength",
    "aod_550",
    "pm25_lag1",
    "pm25_lag6",
    "pm25_lag24",
    "pm10_lag1",
    "pm10_lag24",
    "nox_lag1",
    "nox_lag24",
    "o3_lag1",
    "o3_lag24",
    "fire_proxy",
    "latitude",
    "longitude",
]


def build_feature_frame(
    rows: list[dict],
    latitude: float = 28.6139,
    longitude: float = 77.2090,
    fire_proxy: float = 0.0,
) -> pd.DataFrame:
    """Convert raw aligned hourly dicts into a feature DataFrame without future leakage."""
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).copy()
    df["dt"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.sort_values("dt").reset_index(drop=True)

    # IST cyclical encodings
    ist = df["dt"] + pd.Timedelta(hours=5, minutes=30)
    hour = ist.dt.hour + ist.dt.minute / 60.0
    doy = ist.dt.dayofyear
    df["hour_sin"] = np.sin(2 * np.pi * hour / 24.0)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24.0)
    df["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)

    for col in [
        "temperature_c",
        "humidity_pct",
        "surface_pressure_hpa",
        "precipitation_mm",
        "cloud_cover_pct",
        "wind_speed_ms",
        "wind_direction_deg",
        "solar_radiation_wm2",
        "aod_550",
        "pm25",
        "pm10",
        "nox",
        "o3",
    ]:
        if col not in df.columns:
            df[col] = np.nan
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Wind vector decomposition
    ws = df["wind_speed_ms"].fillna(2.0).to_numpy()
    wd = df["wind_direction_deg"].fillna(300.0).to_numpy()
    u_arr, v_arr = [], []
    for s, d in zip(ws, wd):
        u, v = wind_to_uv(float(s), float(d))
        u_arr.append(u)
        v_arr.append(v)
    df["wind_u"] = u_arr
    df["wind_v"] = v_arr

    # Derive PBL height & inversion strength estimates for each row if absent
    pbl_list, inv_list = [], []
    for idx in range(len(df)):
        t_val = df.at[idx, "temperature_c"]
        if pd.isna(t_val):
            pbl_list.append(np.nan)
            inv_list.append(np.nan)
            continue
        diag = estimate_vertical_profile_and_inversion(
            surface_temp_c=float(t_val),
            solar_wm2=None if pd.isna(df.at[idx, "solar_radiation_wm2"]) else float(df.at[idx, "solar_radiation_wm2"]),
            wind_speed_ms=None if pd.isna(df.at[idx, "wind_speed_ms"]) else float(df.at[idx, "wind_speed_ms"]),
            humidity_pct=None if pd.isna(df.at[idx, "humidity_pct"]) else float(df.at[idx, "humidity_pct"]),
            cloud_cover_pct=None if pd.isna(df.at[idx, "cloud_cover_pct"]) else float(df.at[idx, "cloud_cover_pct"]),
            hour_ist=int(ist.iloc[idx].hour),
            surface_pressure_hpa=None if pd.isna(df.at[idx, "surface_pressure_hpa"]) else float(df.at[idx, "surface_pressure_hpa"]),
        )
        pbl_list.append(diag["pbl_height_m"])
        inv_list.append(diag["inversion_strength_c_per_100m"])
    df["pbl_height_m"] = df["pbl_height_m"].fillna(pd.Series(pbl_list)) if "pbl_height_m" in df.columns else pbl_list
    df["inversion_strength"] = inv_list

    # Causal lags only (shift positive = past values)
    df["pm25_lag1"] = df["pm25"].shift(1)
    df["pm25_lag6"] = df["pm25"].shift(6)
    df["pm25_lag24"] = df["pm25"].shift(24)
    df["pm10_lag1"] = df["pm10"].shift(1)
    df["pm10_lag24"] = df["pm10"].shift(24)
    df["nox_lag1"] = df["nox"].shift(1)
    df["nox_lag24"] = df["nox"].shift(24)
    df["o3_lag1"] = df["o3"].shift(1)
    df["o3_lag24"] = df["o3"].shift(24)
    df["fire_proxy"] = float(fire_proxy)
    df["latitude"] = float(latitude)
    df["longitude"] = float(longitude)

    return df
