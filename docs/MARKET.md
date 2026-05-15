# 应用市场 API 与数据源边界

## HTTP 路由

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/market/meta` | 返回各 `source` 的 `data_mode`（`live` / `mock`）与说明字段 |
| GET | `/api/market/items` | 聚合列表；`q`、`source`（`uniflo` / `clawhub` / `skillmp`）；可选 `skillmp_search=keyword` 或 `ai`（需配置 API 密钥且请求含 SkillMp 列表时） |
| POST | `/api/market/install` | JSON：`{ "source", "item_id" }`；`clawhub` 仅允许 mock 表内 id；`skillmp` 在配置了 API 密钥时允许 API 返回的 `id` |
| POST | `/api/market/uninstall` | 同上；移除 `market/installed.json` 中的记录 |

## 数据源边界

- **Uniflo（`data_mode: live`）**  
  列表行由 `uniflo.catalog.builder.build_catalog` 生成，与 `GET /api/catalog/items` 同源。  
  行在 UI 中视为「已在本工作区」，**不**通过 `/api/market/install` 写入；无远程市场拉取。

- **ClawHub（`data_mode: mock`）**  
  条目来自仓库内静态表 `uniflo/market/mock_items.py`，**不**访问外部 HTTP。  
  「安装 / 卸载」仅读写工作区内 **`market/installed.json`**。

- **SkillMp / SkillsMP（`data_mode: live` 或 `mock`）**  
  - 若进程环境变量配置了 **`UNIFLO_SKILLMP_API_KEY`**（或兼容别名 **`SKILLMP_API_KEY`**），列表走官方 REST：**`GET https://skillsmp.com/api/v1/skills/search`**（`skillmp_search=keyword`，默认）或 **`/api/v1/skills/ai-search`**（`skillmp_search=ai`）。认证：`Authorization: Bearer <key>`。  
  - 未配置密钥时回退为 **`uniflo/market/mock_items.py`** 静态表（`data_mode: mock`）。  
  - 可选 **`UNIFLO_SKILLMP_BASE_URL`** 覆盖默认 `https://skillsmp.com`（自托管/代理场景）。  
  - HTTPS 出站使用 **`certifi`** 提供的 CA 包（与 httpx 同源），避免 macOS 自带 Python 未配置证书时出现 `SSLCertVerificationError`。请安装 `uniflo[api]` 或确保环境中已安装 `certifi`。  
  - 无检索词时服务端使用默认浏览词 **`skills`** 调用搜索接口（SkillsMP 要求 `q` 必填）。  
  - 「安装 / 卸载」仍只写 **`market/installed.json`**（书签式记录）；**不**自动下载仓库到磁盘。配置了 live API 时，**SkillMp** 的 `item_id` 可为 API 返回的 `id` 字符串（服务端做字符白名单校验）。

响应中可能包含 **`warnings`** 字符串数组（例如 SkillsMP 临时失败时回退 mock 的说明）。

## 配置 SkillsMP 密钥

将 **`UNIFLO_SKILLMP_API_KEY`**（或 **`SKILLMP_API_KEY`**）写入**仓库根目录**的 **`.env`**。启动时 `uniflo serve` / `create_app` 会调用 `uniflo.config.env_bootstrap.load_uniflo_dotenv()`：除读取 **`Path.cwd()/.env`** 外，还会从 **当前工作目录向上**查找含 **`web/package.json`** 的目录并加载该目录下的 **`.env`**（因此从 `web/` 里跑 `npm run dev` 时也能找到仓库根 `.env`）。**不会**覆盖已在环境中设置的同名变量。

**不要**把密钥提交到 git。若在对话中泄露过密钥，请在 SkillsMP 控制台轮换密钥。

前端使用的 `.env.development` **不会**注入 Python 进程；仅 Vite 读取。

## 替换真实外部市场时

1. SkillMp 已支持通过环境变量对接 SkillsMP；若需换供应商，可改 `uniflo/market/skillmp_client.py` 或 `UNIFLO_SKILLMP_BASE_URL`。  
2. ClawHub 仍可在 `uniflo/market/service.py` 中把 `clawhub` 分支从 `mock_rows_for_source` 换为 HTTP 客户端（并更新 `get_market_meta()`）。  
3. 若真实安装需落盘或调用 CLI，在 `market_install` / `market_uninstall` 中扩展逻辑，并避免与 Uniflo 目录行混淆。
