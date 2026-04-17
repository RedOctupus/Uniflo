from __future__ import annotations

from typing import Dict, Tuple

from shared.utils.exceptions import ToolError

from modules.data_ingest.core.connectors import (
    BaseConnector,
    CtripConnector,
    MeituanConnector,
    TaobaoConnector,
    WeatherConnector,
    XiaohongshuConnector,
)
from modules.data_ingest.core.models import Category, DataResult, FetchContext, Platform


class DataIngestService:
    def __init__(self) -> None:
        self._connectors: Dict[Tuple[Platform, Category], BaseConnector] = {}
        self.register(TaobaoConnector())
        self.register(CtripConnector())
        self.register(MeituanConnector(Category.SHOP))
        self.register(MeituanConnector(Category.PRODUCT))
        self.register(MeituanConnector(Category.FOOD))
        self.register(MeituanConnector(Category.LEISURE))
        self.register(MeituanConnector(Category.HOTEL))
        self.register(MeituanConnector(Category.ATTRACTION))
        self.register(MeituanConnector(Category.CONTENT))
        self.register(XiaohongshuConnector())
        self.register(WeatherConnector())

    def register(self, connector: BaseConnector) -> None:
        self._connectors[(connector.platform, connector.category)] = connector

    def list_supported(self) -> list[dict]:
        return [
            {"platform": platform.value, "category": category.value}
            for platform, category in sorted(
                self._connectors.keys(), key=lambda item: (item[0].value, item[1].value)
            )
        ]

    async def fetch(
        self,
        platform: Platform | str,
        category: Category | str,
        query: str,
        context: FetchContext | None = None,
    ) -> DataResult:
        platform_enum = Platform(platform)
        category_enum = Category(category)
        connector = self._connectors.get((platform_enum, category_enum))
        if connector is None:
            raise ToolError(
                f"Unsupported data source: platform={platform_enum.value}, category={category_enum.value}"
            )
        return await connector.fetch(query=query, context=context or FetchContext())


data_ingest_service = DataIngestService()
