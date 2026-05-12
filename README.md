# Uniflo

Uniflo 是一个轻量级 Agent Runtime 与技能平台，用于在本地运行 AI 助手、工具调用、工作区文件访问、Web UI 和 OpenAI 兼容 API。项目当前围绕 `uniflo/` Python 包重构，目标是把 CLI、API、Web UI、技能系统和多渠道接入沉淀成可组合的本地运行时。

## 项目包含什么

- `uniflo/`：核心 Python 包，包含 Agent 循环、工具、配置、CLI、API 服务、渠道接入与工作区能力。
- `web/`：React + Vite Web UI，用于本地聊天、存储浏览、运行状态查看等前端体验。
- `skills/`：内置、默认、用户级与二级技能目录。
- `config/`：配置示例与配置说明。
- `docs/`：设计文档、运行说明和专项改进记录。
- `tests/`：Python 测试。
- `scripts/`：项目维护脚本。
- `deploy/`、`accel-proxy/`：部署与加速代理相关内容。

默认本地运行数据位于 `~/.uniflo/`。仓库里的 `.archive_dev0_0_3/` 是重构阶段的历史参考目录，不作为当前主线开发入口。

## 环境要求

- Python 3.11 或 3.12
- Node.js 22 左右版本，用于开发或构建 `web/`
- 推荐使用 `uv` 管理 Python 依赖和运行命令

## 安装

在仓库根目录执行：

```bash
uv sync --extra dev
```

如果只需要最小可编辑安装，也可以使用：

```bash
python -m pip install -e .
```

初始化本地配置和工作区：

```bash
uv run uniflo onboard
```

如需交互式配置向导：

```bash
uv run uniflo onboard --wizard
```

## 启动方式

### CLI 聊天

```bash
uv run uniflo agent -m "Hello"
```

初始化后需要在配置文件中填入可用模型供应商的 API Key。`onboard` 命令会在输出中提示配置文件路径。

### 一体化启动 API 与 Web UI

这是本地端到端验证的推荐方式。它会先构建 `web/dist`，再由同一个 `127.0.0.1:8900` 服务同时提供 Web UI 和 API。

```bash
uv run python -m uniflo serve --host 127.0.0.1 --port 8900 --build-web
```

打开：

```text
http://127.0.0.1:8900/
```

常用健康检查：

```bash
curl -s http://127.0.0.1:8900/health
curl -s http://127.0.0.1:8900/api/runtime/status
curl -s http://127.0.0.1:8900/api/workspace/roots
```

### 前后端分离开发

启动 API：

```bash
uv run python -m uniflo serve --host 127.0.0.1 --port 8900
```

启动 Web 开发服务：

```bash
cd web
npm install
npm run dev
```

`web/package.json` 也提供了组合命令：

```bash
cd web
npm run dev:all
```

如需同时启动加速代理：

```bash
cd web
npm run dev:with-accel
```

## 常用开发命令

Python 测试：

```bash
uv run pytest
```

Python lint：

```bash
uv run ruff check .
```

Web 构建：

```bash
cd web
npm run build
```

Web 测试：

```bash
cd web
npm run test
```

## 配置与工作区

- 默认配置由 `uniflo onboard` 创建。
- 默认本地运行数据存放在 `~/.uniflo/`。
- 可以通过 `--config` 指定配置文件，通过 `--workspace` 指定工作区。
- Web 的 Storage 页面所选“浏览位置”会同步影响 AI 聊天中的文件访问范围。例如在 `/storage` 选择“我的用户文件夹”后，再询问 AI 关于 `~/Documents` 的内容，文件读写工具会使用该选择作为访问上下文。

## 贡献

团队协作约定见 [CONTRIBUTING.md](./CONTRIBUTING.md)。架构目录见 [ARCHITECTURE.md](./ARCHITECTURE.md)。版本变化记录见 [CHANGELOG.md](./CHANGELOG.md)。
