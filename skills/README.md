# Skills Directory

仓库级 skill 资产目录。

当前策略：
- `skills/default/`：仓库默认提供的内置 skill。当前只有 `meituan-travel`。
- `skills/user/`：用户个人安装、导入或通过 Skill Factory 生成的 skill。
- `modules/data_ingest/skill_registry/registry.py` 默认把新建/导入的 skill 写入 `skills/user/`，并在查询时同时扫描 `skills/user/` 与 `skills/default/`。
