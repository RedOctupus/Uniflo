import json
import re
from collections import defaultdict
from typing import Any, Dict, List, Union

from modules.data_ingest.core.models import DataResult
from shared.schemas.final_result import FinalResult
from shared.schemas.normalized_result import NormalizedResult


class NormalizeService:
    """
    Business service layer for data normalization and result aggregation.
    """

    @staticmethod
    def normalize_data(data_results: List[Union[DataResult, str, Dict[str, Any]]]) -> NormalizedResult:
        """
        Normalize and aggregate one or more DataResult objects into workflow-friendly grouped output.
        """
        parsed: List[DataResult] = []
        for item in data_results:
            if isinstance(item, DataResult):
                parsed.append(item)
            elif isinstance(item, str):
                parsed.append(DataResult(**json.loads(item)))
            else:
                parsed.append(DataResult(**item))

        grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for result in parsed:
            key = f"{result.platform.value}:{result.category.value}"
            grouped[key].extend([record.model_dump(mode="json") for record in result.records])

        sources = [
            {
                "platform": result.platform.value,
                "category": result.category.value,
                "batch_id": result.batch_id,
                "total": result.total,
            }
            for result in parsed
        ]

        return NormalizedResult(
            sources=sources,
            grouped_records=grouped,
            total_records=sum(result.total for result in parsed),
        )

    @staticmethod
    def build_final_result(
        request: str,
        collected: List[DataResult],
        normalized: NormalizedResult,
    ) -> FinalResult:
        """
        Build the FinalResult output by combining the original request, collected sources,
        and the normalized output.
        """
        sources = [
            {
                "platform": item.platform.value,
                "category": item.category.value,
                "records": item.total,
                "batch_id": item.batch_id,
            }
            for item in collected
        ]

        summary = f"Collected {len(collected)} batches and normalized {normalized.total_records} records."

        return FinalResult(
            request=request,
            sources=sources,
            total_records=normalized.total_records,
            grouped_records=normalized.grouped_records,
            summary=summary,
        )

    @staticmethod
    def normalize_task_semantics(user_request: str) -> Dict[str, Any]:
        """Normalize natural-language request into minimal planning semantics."""
        text = (user_request or "").strip()
        lowered = text.lower()

        plan: Dict[str, Any] = {
            "goal": text,
            "domain": "general",
            "resource_needs": [],
            "constraints": {},
            "missing_info": [],
        }

        if any(k in text for k in ["天气", "气温", "降雨"]) or "weather" in lowered:
            plan["domain"] = "weather"
            plan["resource_needs"] = ["forecast"]
            city = NormalizeService._extract_city(text)
            if city:
                plan["constraints"]["city"] = city
            else:
                plan["missing_info"].append("city")

            days = NormalizeService._extract_days(text)
            if days is not None:
                plan["constraints"]["days"] = days
            return plan

        if any(k in text for k in ["出发", "旅游", "旅行", "攻略", "景点", "酒店", "住宿", "门票", "路线", "行程", "住得方便"]) or "travel" in lowered:
            plan["domain"] = "travel"
            resource_needs: list[str] = []
            if any(k in text for k in ["酒店", "住宿", "住得方便"]):
                resource_needs.append("hotel")
            if any(k in text for k in ["景点", "玩", "打卡", "门票", "外滩", "南京路", "城隍庙", "东方明珠"]):
                resource_needs.append("attraction")
            if any(k in text for k in ["美食", "餐厅", "饭店", "吃", "吃饭", "餐饮"]):
                resource_needs.append("food")
            if any(k in text for k in ["攻略", "推荐", "路线", "内容", "行程", "安排", "规划"]):
                resource_needs.append("content")
            if any(k in text for k in ["路线", "行程", "安排", "规划", "每天"]):
                resource_needs.append("route")
            if not resource_needs:
                resource_needs = ["content"]
            plan["resource_needs"] = sorted(set(resource_needs))

            from_city, to_city = NormalizeService._extract_trip_cities(text)
            if from_city:
                plan["constraints"]["from_city"] = from_city
            else:
                plan["missing_info"].append("from_city")
            if to_city:
                plan["constraints"]["to_city"] = to_city
                plan["constraints"].setdefault("city", to_city)
            else:
                city = NormalizeService._extract_city(text)
                if city:
                    plan["constraints"]["to_city"] = city
                    plan["constraints"].setdefault("city", city)
                else:
                    plan["missing_info"].append("to_city")

            days = NormalizeService._extract_days(text)
            if days is not None:
                plan["constraints"]["days"] = days
            else:
                plan["missing_info"].append("days")
            return plan

        if any(k in text for k in ["美食", "餐厅", "饭店", "吃", "吃饭", "餐饮", "休闲", "按摩", "洗浴", "团购", "门店", "商铺", "本地生活"]):
            plan["domain"] = "local_life"
            resource_needs = []
            if any(k in text for k in ["美食", "餐厅", "饭店", "吃", "吃饭", "餐饮"]):
                resource_needs.append("food")
            if any(k in text for k in ["休闲", "按摩", "洗浴", "娱乐", "玩乐"]):
                resource_needs.append("leisure")
            if any(k in text for k in ["门店", "商铺", "店铺", "店"]):
                resource_needs.append("shop")
            if any(k in text for k in ["商品", "团购", "套餐", "价格", "买"]):
                resource_needs.append("product")
            plan["resource_needs"] = sorted(set(resource_needs or ["shop"]))
            city = NormalizeService._extract_city(text)
            if city:
                plan["constraints"]["city"] = city
            return plan

        if any(k in text for k in ["商品", "价格", "买", "购物", "比价"]) or "shopping" in lowered:
            plan["domain"] = "shopping"
            plan["resource_needs"] = ["product"]
            return plan

        return plan

    @staticmethod
    def _extract_days(text: str) -> int | None:
        match = re.search(r"([一二三四五六七八九十两\d]+)(?:天|日)", text)
        if not match:
            return None
        token = match.group(1)
        mapping = {
            "一": 1,
            "二": 2,
            "两": 2,
            "三": 3,
            "四": 4,
            "五": 5,
            "六": 6,
            "七": 7,
            "八": 8,
            "九": 9,
            "十": 10,
        }
        if token.isdigit():
            return int(token)
        return mapping.get(token)

    @staticmethod
    def _extract_trip_cities(text: str) -> tuple[str | None, str | None]:
        match = re.search(r"([\u4e00-\u9fa5]{2,8})出发([\u4e00-\u9fa5]{2,8})", text)
        if match:
            from_city = match.group(1)
            to_city = re.sub(r"(旅游|旅行|游)$", "", match.group(2))
            to_city = re.sub(r"(\d+天|[一二三四五六七八九十两]+天|[一二三四五六七八九十两]+日|\d+日)$", "", to_city)
            return from_city, to_city

        match = re.search(r"从([\u4e00-\u9fa5]{2,8})到([\u4e00-\u9fa5]{2,8})", text)
        if match:
            return match.group(1), match.group(2)

        return None, None

    @staticmethod
    def _extract_city(text: str) -> str | None:
        def _clean_city(raw: str) -> str | None:
            city = (raw or "").strip()
            city = re.sub(
                r"^(帮我|请|麻烦|能否|我想|我要|想|查一下|查询一下|查询|查下|查一查|查|看一下|看下|看)",
                "",
                city,
            )
            city = city.strip()
            if len(city) < 2:
                return None
            if city in {"今天", "明天", "后天", "未来", "最近", "这几天"}:
                return None
            return city

        match = re.search(r"查(?:一下)?([\u4e00-\u9fa5]{2,8})(?:未来|天气|的天气)", text)
        if match:
            city = re.sub(r"(未来\d+天|未来[一二三四五六七八九十两]+天)$", "", match.group(1))
            return _clean_city(city)

        match = re.search(r"([\u4e00-\u9fa5]{2,8})(?:天气|气温)", text)
        if match:
            return _clean_city(match.group(1))

        return None
