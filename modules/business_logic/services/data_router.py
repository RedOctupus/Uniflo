from __future__ import annotations

from modules.business_logic.models import DataRequest, DataRoute


class DataRouterService:
    """Rule-based minimal data router for mapping business semantics to providers."""

    @staticmethod
    def route_data_request(req: DataRequest) -> list[DataRoute]:
        domain = req.domain.strip().lower()
        resource = req.resource.strip().lower()

        if domain == "travel" and resource == "hotel":
            return [
                DataRoute(
                    platform="ctrip",
                    category="hotel",
                    adapter_name="mock",
                    priority=10,
                    reason="Travel hotel需求默认首选携程酒店源。",
                    fallbacks=[
                        DataRoute(
                            platform="xiaohongshu",
                            category="content",
                            adapter_name="mock",
                            priority=20,
                            reason="携程不可用时降级到内容源获取酒店攻略信息。",
                        )
                    ],
                )
            ]

        if domain == "travel" and resource in {"attraction", "content"}:
            return [
                DataRoute(
                    platform="xiaohongshu",
                    category="content",
                    adapter_name="mock",
                    priority=10,
                    reason="旅行内容/景点需求优先走小红书内容源。",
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
                    reason="商品检索需求默认首选淘宝商品源。",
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
