from modules.business_logic.models import DataRequest
from modules.business_logic.public_api import route_data_request


def test_route_travel_hotel_to_meituan_skill():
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
    assert primary.platform == "meituan"
    assert primary.category == "hotel"
    assert primary.adapter_name == "skill"
    assert primary.reason
    assert primary.priority == 10
    assert primary.fallbacks
    assert primary.fallbacks[0].platform == "ctrip"


def test_route_travel_attraction_to_meituan_skill():
    routes = route_data_request(
        DataRequest(
            domain="travel",
            resource="attraction",
            query="北京故宫门票",
            constraints={"city": "北京"},
        )
    )

    assert routes
    primary = routes[0]
    assert primary.platform == "meituan"
    assert primary.category == "attraction"
    assert primary.adapter_name == "skill"
    assert primary.fallbacks[0].platform == "xiaohongshu"


def test_route_travel_ticket_alias_to_meituan_attraction_skill():
    routes = route_data_request(
        DataRequest(
            domain="china",
            resource="ticket",
            query="北京故宫门票套票",
            constraints={"city": "北京"},
        )
    )

    assert routes
    primary = routes[0]
    assert primary.platform == "meituan"
    assert primary.category == "attraction"
    assert primary.adapter_name == "skill"


def test_route_travel_content_to_xiaohongshu_seed_source():
    routes = route_data_request(
        DataRequest(
            domain="travel",
            resource="content",
            query="北京周末去哪玩种草笔记",
        )
    )

    assert routes
    primary = routes[0]
    assert primary.platform == "xiaohongshu"
    assert primary.category == "content"
    assert primary.fallbacks[0].platform == "meituan"


def test_route_local_life_food_to_meituan_skill():
    routes = route_data_request(
        DataRequest(
            domain="local_life",
            resource="food",
            query="上海适合约会的餐厅团购",
            constraints={"city": "上海"},
        )
    )

    assert routes
    primary = routes[0]
    assert primary.platform == "meituan"
    assert primary.category == "food"
    assert primary.adapter_name == "skill"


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
