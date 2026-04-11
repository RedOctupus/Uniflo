from modules.business_logic.models import DataRequest
from modules.business_logic.public_api import route_data_request


def test_route_travel_hotel_to_ctrip():
    routes = route_data_request(
        DataRequest(
            domain="travel",
            resource="hotel",
            query="广州出发天津三日游住哪里",
            constraints={"from_city": "广州", "to_city": "天津", "days": 3},
        )
    )

    assert routes
    primary = routes[0]
    assert primary.platform == "ctrip"
    assert primary.category == "hotel"
    assert primary.reason
    assert primary.priority == 10
    assert primary.fallbacks


def test_route_weather_forecast():
    routes = route_data_request(
        DataRequest(
            domain="weather",
            resource="forecast",
            query="查上海未来三天天气",
            constraints={"city": "上海", "days": 3},
        )
    )

    assert routes
    primary = routes[0]
    assert primary.platform == "weather"
    assert primary.category == "forecast"
    assert primary.reason


def test_route_shopping_product():
    routes = route_data_request(
        DataRequest(
            domain="shopping",
            resource="product",
            query="iPhone 16 比价",
        )
    )

    assert routes
    assert routes[0].platform == "taobao"
    assert routes[0].category == "product"
