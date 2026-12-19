from app.utils.aqi import aqi_category, compute_cpcb_aqi, compute_sub_index


def test_sub_index_breakpoints():
    assert compute_sub_index("pm25", 0) == 0.0
    assert compute_sub_index("pm25", 30) == 50.0
    assert compute_sub_index("pm25", 60) == 100.0
    assert compute_sub_index("pm25", 500) == 500.0
    assert compute_sub_index("pm25", None) is None
    assert compute_sub_index("pm25", -5) is None


def test_cpcb_aqi_dominant():
    aqi, cat, dom = compute_cpcb_aqi(pm25=185.0, pm10=210.0, no2=45.0, o3=30.0)
    assert aqi is not None and 300 < aqi <= 400
    assert cat == "Very Poor"
    assert dom == "PM25"


def test_aqi_category_labels():
    assert aqi_category(40) == "Good"
    assert aqi_category(90) == "Satisfactory"
    assert aqi_category(150) == "Moderate"
    assert aqi_category(250) == "Poor"
    assert aqi_category(350) == "Very Poor"
    assert aqi_category(450) == "Severe"
    assert aqi_category(None) == "Unavailable"
