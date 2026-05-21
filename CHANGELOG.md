# 变更日志

本文档记录 Uniflo 的重要版本变化。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循项目当前发布节奏。

## [Unreleased]

### Added

- 新增本地文件权限设置页与会话级一键授权，支持受控文件工具和本地命令权限分开管理。
- 对话页新增当前本地授权状态条，展示本会话已开放的受控文件工具/本地命令权限、目录范围、操作类型，并支持直接撤销。
- 新增工具访问模拟报告 `docs/enhancements/tool-access-simulation-report.md`，记录本地写回、文件整理和 `exec` runtime guard 的验证基线。
- 模拟结果已记录：`local_document_apply` 与 `file_manage` 在修改 workspace 外路径前会请求授权，静态外部路径与 Python 动态外部路径写入会触发高危命令授权，workspace 内写入不会弹高危授权。
- 新增 GitHub Issue 模板和 PR 模板。
- 新增团队协作文档 `CONTRIBUTING.md`。
- 新增架构目录文档 `ARCHITECTURE.md`。
- 新增版本变化记录文档 `CHANGELOG.md`。
- 新增统一工具访问策略与授权链路，覆盖 workspace 外本地文件读取、整理、写回和命令执行场景。
- 新增本地命令高危授权弹窗、文件占用提示弹窗，以及 `uniflo_access_request` / `uniflo_file_blocked` 流式事件。
- 新增本地文件整理快照 API 与前端展示，支持文件夹整理快照详情、恢复和删除。
- 新增 `local_document_apply` 工具，用于将 workspace 中转处理后的文档结果授权写回本地。
- 新增工具访问策略、授权、文件占用和前端 API 相关测试。

### Changed

- 更新 `README.md`，说明项目定位、目录结构、安装方式、启动方式和常用开发命令。
- 对话页接入本地文件授权与文件占用处理；workspace 外操作默认需要显式授权。
- `/settings/organize` 的“快照与撤回”区域改为桌面整理快照与文件夹整理快照双列布局。
- `file_manage` 在授权执行本地整理类操作前创建可恢复快照。
- `exec` 对 workspace 外工作目录、命令文本和脚本中显式外部路径触发高危授权提示。
- `config` 加载支持 TOML 与 `env:VAR` 引用，避免提交明文 API key。

### Fixed

- 修复授权后文件被 Word/WPS/预览器等占用时反复请求授权的问题，改为返回明确占用提示与重试/取消交互。
- 修复直接运行 `apps/api/main.py` 时可能导入本机旧版 `uniflo` 包、导致 provider 识别为 `None` 的问题；入口现在优先加载当前仓库源码。

### Security

- `config/tool_access/` 和 `output/` 已加入忽略列表，避免本地快照、文档输出或运行数据误提交。
- 后续运行期隔离能力已记录为 GitHub Issue #33，明确当前外部路径过滤仍属于静态启发式检测，不视为完整沙箱。
- 当前实现已补充 Python runtime guard，可覆盖 `Path.home()`、`expanduser("~")` 等 Python 动态外部路径写入；非 Python/native 子进程的完整运行期隔离仍建议后续通过 OS-level broker 方案推进。

## [0.1.5.post2]

### Notes

- 当前包版本来自 `pyproject.toml`。
- 历史版本变化待从发布记录或提交历史补充。
