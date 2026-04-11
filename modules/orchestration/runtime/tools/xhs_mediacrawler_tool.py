"""
【兼容转发层 / Compatibility Shell】

注意：该文件仅为兼容旧的导入路径而保留，请勿在此处添加任何实际逻辑。

1. 实际实现已回归其所属边界，位于 `modules.data_ingest.tools.xhs_mediacrawler`。
2. 架构规范提醒：新代码不应再把平台接入实现（如各种 Crawler、API Client）放回 `orchestration` 模块。所有外部平台的数据接入与抓取能力，均应由 `data_ingest` 模块负责。
3. 以后新代码如果需要依赖此 Tool，请直接从 `modules.data_ingest.tools.xhs_mediacrawler` 引入。
"""
from __future__ import annotations

# 仅为了保持向后兼容性保留此文件导出
from modules.data_ingest.tools.xhs_mediacrawler import XhsMediaCrawlerTool

__all__ = ["XhsMediaCrawlerTool"]
