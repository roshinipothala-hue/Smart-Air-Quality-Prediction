from app.services.dispersion_service import compute_plume_dispersion


def test_empty_fires_returns_honest_zero_exposure():
    res = compute_plume_dispersion(
        fires=[],
        wind_speed_ms=2.5,
        wind_direction_from_deg=315.0,
        pbl_height_m=420.0,
    )
    assert res["fire_count_total"] == 0
    assert res["exposure_score"] == 0.0
    assert res["plumes"] == []
    assert "do NOT" in res["disclaimer"]


def test_upwind_punjab_fire_aligns_with_nw_wind():
    res = compute_plume_dispersion(
        fires=[
            {
                "latitude": 30.2,
                "longitude": 75.5,
                "frp_mw": 65.0,
                "acq_datetime": "2026-11-05T08:00:00+00:00",
                "state_region": "Punjab",
            }
        ],
        wind_speed_ms=3.5,
        wind_direction_from_deg=315.0,  # NW wind blowing SE toward Delhi
        pbl_height_m=380.0,
    )
    assert res["fire_count_total"] == 1
    assert res["fire_count_aligned_delhi"] == 1
    assert res["exposure_score"] > 0
    assert len(res["plumes"][0]["polygon"]) >= 7
