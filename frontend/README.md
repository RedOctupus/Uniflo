# Frontend Compatibility Shell

根目录 `frontend/` 仅保留 Node 依赖和兼容脚本。

真实前端源码已经迁到：

- `../modules/frontend_client/web`

推荐继续使用这里的 `npm run dev` / `npm run build`，脚本会自动转发到新模块目录。

约束：

- 不在根 `frontend/` 目录新增真实页面源码
- 页面、组件、样式和状态逻辑统一放在 `modules/frontend_client/web`
