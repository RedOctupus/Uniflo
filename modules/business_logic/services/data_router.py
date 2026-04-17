from __future__ import annotations

from modules.business_logic.models import DataRequest, DataRoute


class DataRouterService:
    """Rule-based minimal data router for mapping business semantics to providers."""

    @staticmethod
    def route_data_request(req: DataRequest) -> list[DataRoute]:
        domain = req.domain.strip().lower()
        resource = req.resource.strip().lower()
        travel_domains = {"travel", "tourism", "trip", "china", "domestic_travel"}
        attraction_resources = {
            "attraction",
            "attractions",
            "ticket",
            "tickets",
            "attraction_ticket",
            "poi",
            "sight",
            "scenic",
        }

        if domain in travel_domains and resource == "hotel":
            return [
                DataRoute(
                    platform="meituan",
                    category="hotel",
                    adapter_name="skill",
                    priority=10,
                    reason="旅行酒店需求优先走美团数据源，通过预设Meituan skill查询具体酒店/套餐信息。",
                    fallbacks=[
                        DataRoute(
                            platform="ctrip",
                            category="hotel",
                            adapter_name="mock",
                            priority=20,
                            reason="美团不可用时降级到携程酒店源。",
                        ),
                        DataRoute(
                            platform="xiaohongshu",
                            category="content",
                            adapter_name="mock",
                            priority=30,
                            reason="结构化酒店源不可用时降级到内容源获取酒店攻略信息。",
                        ),
                    ],
                )
            ]

        if domain in travel_domains and resource in attraction_resources:
            return [
                DataRoute(
                    platform="meituan",
                    category="attraction",
                    adapter_name="skill",
                    priority=10,
                    reason="景点/门票等具体商品信息优先走美团数据源，通过预设Meituan skill调用。",
                    fallbacks=[
                        DataRoute(
                            platform="xiaohongshu",
                            category="content",
                            adapter_name="mock",
                            priority=20,
                            reason="美团不可用时降级到小红书内容源。",
                        ),
                    ],
                )
            ]

        if domain == "travel" and resource == "content":
            return [
                DataRoute(
                    platform="xiaohongshu",
                    category="content",
                    adapter_name="mock",
                    priority=10,
                    reason="种草/攻略内容优先走小红书内容源。",
                    fallbacks=[
                        DataRoute(
                            platform="meituan",
                            category="content",
                            adapter_name="skill",
                            priority=20,
                            reason="需要具体商铺商品信息时可补充查询美团数据源。",
                        )
                    ],
                )
            ]

        if domain == "local_life" and resource in {"shop", "product", "food", "leisure", "content"}:
            return [
                DataRoute(
                    platform="meituan",
                    category=resource,
                    adapter_name="skill",
                    priority=10,
                    reason="本地生活商铺/商品需求优先走美团数据源，通过预设Meituan skill调用。",
                    fallbacks=[
                        DataRoute(
                            platform="xiaohongshu",
                            category="content",
                            adapter_name="mock",
                            priority=20,
                            reason="美团不可用时降级到小红书种草内容源。",
                        )
                    ],
                )
            ]

        if domain == "weather" and resource == "forecast":
            return [
                DataRoute(
                    platform="weather",
                    category="forecast",
                    adapter_name="open_meteo",
                    priority=10,
                    reason="天气预报需求映射到weather/forecast provider。",
                )
            ]

        if domain == "shopping" and resource == "product":
            return [
                DataRoute(
                    platform="taobao",
                    category="product",
                    adapter_name="mock",
                    priority=10,
                    reason="普通电商商品检索需求默认首选淘宝商品源。",
                )
            ]

        return [
            DataRoute(
                platform="xiaohongshu",
                category="content",
                adapter_name="mock",
                priority=100,
                reason="未命中专用规则，使用通用内容源兜底。",
            )
        ]
