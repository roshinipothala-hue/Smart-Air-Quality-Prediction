from app.services.coupling_service import WeatherChemistryCoupler


def test_daytime_haze_negative_solar_feedback_and_accumulation():
    coupler = WeatherChemistryCoupler()
    res = coupler.couple_hour(
        met_state={
            "temperature_c": 16.0,
            "relative_humidity_pct": 78.0,
            "wind_speed_ms": 1.2,
            "wind_direction_deg": 310.0,
            "solar_radiation_wm2": 450.0,
            "precipitation_mm": 0.0,
            "cloud_cover_pct": 5.0,
            "pbl_height_m": 380.0,
            "inversion_strength_c_per_100m": 0.4,
        },
        chem_state={"pm25": 260.0, "pm10": 410.0, "nox": 90.0, "o3": 42.0},
        hour_ist=11,
        max_iterations=6,
    )
    assert res["coupling_mode"] == "physics_guided_ml_approximation"
    assert res["deltas"]["delta_solar_wm2"] < 0
    assert res["deltas"]["delta_surface_temp_c"] < 0
    assert res["deltas"]["delta_pbl_height_m"] < 0
    assert res["coupled"]["pm25"] > res["uncoupled"]["pm25"]
    assert res["coupled"]["pm10"] >= res["coupled"]["pm25"]


def test_rain_scavenging_reduces_pm25():
    coupler = WeatherChemistryCoupler()
    res = coupler.couple_hour(
        met_state={
            "temperature_c": 22.0,
            "relative_humidity_pct": 90.0,
            "wind_speed_ms": 4.5,
            "wind_direction_deg": 220.0,
            "solar_radiation_wm2": 120.0,
            "precipitation_mm": 5.0,
            "cloud_cover_pct": 95.0,
            "pbl_height_m": 800.0,
            "inversion_strength_c_per_100m": -0.3,
        },
        chem_state={"pm25": 160.0, "pm10": 240.0, "nox": 50.0, "o3": 30.0},
    )
    assert res["coupled"]["pm25"] < res["uncoupled"]["pm25"]
    assert res["coupled"]["pm25"] >= 1.0


def test_nighttime_longwave_sign_differs_from_daytime():
    coupler = WeatherChemistryCoupler()
    night = coupler.couple_hour(
        met_state={
            "temperature_c": 10.0,
            "relative_humidity_pct": 85.0,
            "wind_speed_ms": 1.0,
            "wind_direction_deg": 300.0,
            "solar_radiation_wm2": 0.0,
            "pbl_height_m": 180.0,
            "inversion_strength_c_per_100m": 0.8,
        },
        chem_state={"pm25": 250.0, "pm10": 380.0, "nox": 95.0, "o3": 18.0},
        hour_ist=2,
    )
    assert night["deltas"]["delta_surface_temp_c"] >= 0
