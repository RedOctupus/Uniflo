# Frontend Web App

当前正式前端源码目录。

当前默认前端已经切换为迁入 `feature/FBR-v1` 后的整套页面，而不是旧的最小联调页。

包含：

- `ChatPage`
- `DialogPage`
- `WorkflowSkillsPage`
- `TrackingAuditPage`
- `BackendRunPage`
- `MarketPage`
- `SettingsPage`
- `services/api.ts`
- `types/chat.ts`

运行方式：

```bash
cd modules/frontend_client/web
npm install
npm run dev
```

约定：

- 这里是唯一正式前端落点
- 根目录 `frontend/` 仅保留兼容入口和脚本壳
- 页面已按当前后端接口对齐：
  - `/api/chat`
  - `/api/health`
  - `/api/status`
  - `/skills`
  - `/workflow/*`
