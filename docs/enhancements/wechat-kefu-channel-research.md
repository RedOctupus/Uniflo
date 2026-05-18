# 微信客服号 Channel 接入方案研究

Issue: https://github.com/OpenUniflo/Uniflo/issues/22

## 结论

“微信客服号”应明确为企业微信的“微信客服”（Enterprise WeChat Customer
Service / WeCom Customer Service），不是个人微信，不是当前已有的企业微信
AI Bot，也不是微信公众号客服消息。

Uniflo 当前 channel 框架可以支撑该能力，但目前还没有企业微信微信客服的专用
协议实现。

## 当前代码评估

当前 Uniflo channel 架构适合承载该接入：

- `BaseChannel._handle_message()` 已经能把平台消息规范化为 `InboundMessage`
  并发布到 `MessageBus`。
- `ChannelManager` 已经能发现启用的 channel，并把 `OutboundMessage` 路由回
  目标 channel。
- `ChannelsConfig` 允许额外 channel 配置段，因此新增 channel 配置不需要改根
  schema。

现有微信相关 channel 不满足该需求：

- `uniflo/channels/weixin.py` 是个人微信接入，使用 HTTP 长轮询和二维码登录；
  它不是官方客服号集成。
- `uniflo/channels/wecom.py` 是企业微信 AI Bot，使用 `bot_id` 和 `secret` 建立
  WebSocket 长连接；它不是企业微信微信客服。
- Uniflo 当前没有实现客服号 callback 验证、加密 XML 解密、`kf/sync_msg`、
  `kf/send_msg`、`open_kfid` / `external_userid` 映射、cursor 存储或客服号
  relay。

## 推荐架构

Uniflo 应支持两种部署形态，并共用同一套 gateway 设计：

1. 云端 Uniflo
   - 企业微信调用公网 gateway endpoint。
   - gateway 将消息路由到同一云端部署里的 Uniflo。
   - gateway 通过 `kf/send_msg` 把最终回复发回企业微信。

2. 本地客户端 Uniflo
   - 企业微信调用独立部署的公网 gateway。
   - 本地 Uniflo 通过 WebSocket 连接 gateway。
   - gateway 把入站消息转发给本地 Uniflo，并把本地 Uniflo 返回的回复发送回
     企业微信。

为了同时支持两种形态，企业微信客服服务端应作为独立可分发模块保留：

```text
Uniflo/
  uniflo/
    channels/
      wechat_kefu_relay.py

  uniflo-wechat-kefu-gateway/
    pyproject.toml
    uniflo_wechat_kefu_gateway/
      client.py
      crypto.py
      models.py
      state.py
      app.py
      relay.py
      main.py
```

gateway 包负责公网 callback 和企业微信 API 协议。Uniflo channel 只负责稳定的
relay 协议：

```text
gateway -> Uniflo: inbound_message
Uniflo -> gateway: inbound_result
```

这样可以避免云端和本地客户端分别实现一套客服号协议。

## 参考实现

现有 lingshi 项目可作为实现参考：

- `lingshi_server/wehelper_gateway/main.py` 实现了公网服务：callback 验证、
  `kf/sync_msg`、`kf/send_msg`、媒体代理、设备绑定、WebSocket relay、cursor
  处理和重复消息处理。
- `lingshi_bot/extensions/wecom-kf` 实现了本地客户端侧：连接 gateway
  WebSocket，接收 `inbound_message`，调用本地 agent，并返回 `inbound_result`。

Uniflo 可以复用这套设计和行为，但不建议照搬单文件结构。gateway 应整理成干净
的 Python 包，以便独立安装，或与云端 Uniflo 一起部署。

## 后续 Feature 最小范围

后续 issue 标题建议：

```text
[Feature]: Add WeChat Kefu Gateway and Uniflo relay channel
```

范围：

- 新增顶层包 `uniflo-wechat-kefu-gateway`。
- 实现企业微信 callback 验证/解密、access token、`kf/sync_msg`、`kf/send_msg`、
  cursor 持久化和 msgid 去重。
- 实现设备/客户端绑定和本地 Uniflo WebSocket relay。
- 新增 `uniflo/channels/wechat_kefu_relay.py`，用于连接 Uniflo 和 gateway。
- 第一版先完成文本消息闭环。
- 增加 callback 处理、消息规范化、发送 payload、cursor/去重、设备绑定和
  relay 消息流测试。

第一版不做：

- 不改变现有 `weixin` 或 `wecom` channel 行为。
- 不实现微信公众号客服消息。
- 不实现完整人工客服分配/状态管理。
- 除非第一个产品里程碑必须要求，否则媒体支持作为后续扩展。

## Issue 22 验收项对应

- 平台定义：企业微信微信客服（`微信客服`）。
- 部署要求：需要公网 HTTPS callback；本地客户端需要公网 gateway 或 tunnel。
- 认证材料：企业 ID、客服 secret、callback token、EncodingAESKey，以及客服账号
  ID（`open_kfid`）。
- 消息身份：使用 `open_kfid` + `external_userid` 进行路由和 session 标识。
- channel 决策：不扩展现有 `weixin` 或 `wecom`；新增 gateway 包和 Uniflo
  relay channel。
- 最小实现：文本消息闭环、cursor、重复消息保护、access token 缓存和测试。
