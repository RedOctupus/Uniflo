from modules.business_logic.public_api import normalize_task_semantics


def test_normalize_trip_semantics():
    plan = normalize_task_semantics("广州出发天津三日游")

    assert plan["goal"] == "广州出发天津三日游"
    assert plan["domain"] == "travel"
    assert "content" in plan["resource_needs"]
    assert plan["constraints"]["from_city"] == "广州"
    assert plan["constraints"]["to_city"] == "天津"
    assert plan["constraints"]["days"] == 3


def test_normalize_weather_semantics():
    plan = normalize_task_semantics("查上海未来三天天气")

    assert plan["domain"] == "weather"
    assert plan["resource_needs"] == ["forecast"]
    assert plan["constraints"]["city"] == "上海"
    assert plan["constraints"]["days"] == 3
    assert plan["missing_info"] == []


def test_normalize_weather_missing_city():
    plan = normalize_task_semantics("帮我查天气")

    assert plan["domain"] == "weather"
    assert plan["resource_needs"] == ["forecast"]
    assert "city" not in plan["constraints"]
    assert "city" in plan["missing_info"]


def test_normalize_local_life_food_semantics():
    plan = normalize_task_semantics("帮我查上海适合约会的餐厅团购")

    assert plan["domain"] == "local_life"
    assert "food" in plan["resource_needs"]
    assert "product" in plan["resource_needs"]
