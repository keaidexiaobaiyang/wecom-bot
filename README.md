# 企业微信智能机器人 Python SDK 使用文档

> 基于 `wecom-aibot-python-sdk`（v1.0.2），通过 WebSocket 长连接实现消息收发。

---

## 目录

- [1. 快速开始](#1-快速开始)
- [2. 项目结构](#2-项目结构)
- [3. 长连接原理](#3-长连接原理)
- [4. SDK 核心 API](#4-sdk-核心-api)
- [5. robot_demo.py 详解 —— 消息接收与回复](#5-robot_demopy-详解--消息接收与回复)
- [6. send_active.py 详解 —— 主动消息推送](#6-send_activepy-详解--主动消息推送)
- [7. 完整事件与消息类型对照](#7-完整事件与消息类型对照)
- [8. 常见问题](#8-常见问题)

---

## 1. 快速开始

### 1.1 环境要求

- Python >= 3.10
- 依赖：`aiohttp`, `certifi`, `cryptography`, `pyee`, `websockets`

### 1.2 安装 SDK

```bash
pip install wecom-aibot-python-sdk
```

### 1.3 前置配置

1. 登录 [企业微信管理后台](https://work.weixin.qq.com/wework_admin/frame)
2. 进入 **应用管理 → 智能机器人**
3. 开启 **API 模式**，选择 **长连接**
4. 获取 **BotID** 和 **Secret**

### 1.4 配置参数

编辑 `config.py`：

```python
BOT_ID  = "your_bot_id_here"   # 从后台获取
SECRET  = "your_secret_here"    # 从后台获取
```

### 1.5 运行

```bash
# 启动机器人（接收并回复消息）
python robot_demo.py

# 主动推送消息
python send_active.py
```

---

## 2. 项目结构

```
企微机器人/
├── config.py         # 配置文件（BotID / Secret）
├── robot_demo.py     # 完整示例：长连接 + 消息接收 + 流式回复
├── send_active.py    # 主动推送示例：Markdown / 模板卡片
└── README.md         # 本文档
```

---

## 3. 长连接原理

### 3.1 架构图

```
┌──────────────────┐        WebSocket         ┌──────────────┐
│   你的服务         │ ◄══════════════════════► │  企业微信服务器 │
│  (WSClient)       │    wss://openws.work.    │              │
└──────────────────┘    weixin.qq.com          └──────────────┘
                              │
     ┌────────────────────────┼────────────────────────┐
     │  SDK 自动处理          │                         │
     ▼                       ▼                         ▼
  ┌──────────┐   ┌──────────────────┐   ┌──────────────────────┐
  │ 连接管理  │   │ 心跳保活(30s)    │   │ 断线重连(指数退避)    │
  │ connect()│   │ ping/pong        │   │ max 10次 / 无限      │
  └──────────┘   └──────────────────┘   └──────────────────────┘
```

### 3.2 长连接 vs 短连接(Webhook)

| 对比项 | 长连接 (WebSocket) | 短连接 (Webhook) |
|-------|------------------|-----------------|
| 公网 IP | ❌ 不需要 | ✅ 需要 |
| 延迟 | ✅ 低 | ❌ 较高 |
| 加解密 | ✅ 无需处理 | ❌ 需加解密 |
| 心跳/重连 | 需自行维护 | 无需 |
| 适用场景 | 内网部署、高实时性 | 有公网服务器 |

### 3.3 交互流程

```
开发者服务                    企业微信                    用户
    │                          │                        │
    │── 建立 WebSocket 连接 ──►│                        │
    │◄── 握手成功 ────────────│                        │
    │── aibot_subscribe ──────►│                        │
    │  (BotID + Secret)       │                        │
    │◄── errcode:0 ───────────│                        │
    │                          │                        │
    │                          │◄── 用户进入会话 ──────│
    │◄── aibot_event_callback │                        │
    │── aibot_respond_welcome─►│                        │
    │                          │── 展示欢迎语 ────────►│
    │                          │                        │
    │                          │◄── 用户@机器人发消息 ──│
    │◄── aibot_msg_callback   │                        │
    │── aibot_respond_msg ────►│                        │
    │  (stream, finish=false)  │── 展示流式消息 ──────►│
    │── aibot_respond_msg ────►│                        │
    │  (stream, finish=true)   │── 更新为最终结果 ────►│
    │                          │                        │
    │── ping ─────────────────►│  (每30秒心跳)          │
    │◄── pong ────────────────│                        │
```

---

## 4. SDK 核心 API

### 4.1 `WSClient` 配置选项

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `bot_id` | `str` | 必填 | 机器人 ID |
| `secret` | `str` | 必填 | 机器人 Secret |
| `heartbeat_interval` | `int` | `30000` | 心跳间隔（毫秒） |
| `reconnect_interval` | `int` | `1000` | 重连基础延迟（毫秒） |
| `max_reconnect_attempts` | `int` | `10` | 最大重连次数（-1 无限） |
| `request_timeout` | `int` | `10000` | 请求超时（毫秒） |
| `ws_url` | `str` | `""` | 自定义连接地址 |
| `logger` | `Logger` | `None` | 自定义日志器 |

### 4.2 `WSClient` 核心方法

| 方法 | 说明 |
|------|------|
| `connect()` | 建立长连接（自动认证 + 心跳） |
| `disconnect()` | 断开连接 |
| `reply(frame, body)` | 通用回复（透传 req_id） |
| `reply_stream(frame, stream_id, content, finish)` | 流式回复 |
| `reply_welcome(frame, body)` | 回复欢迎语（5s 内有效） |
| `reply_template_card(frame, template_card)` | 回复模板卡片 |
| `update_template_card(frame, template_card)` | 更新模板卡片（5s 内有效） |
| `send_message(chatid, body)` | 主动推送消息 |
| `download_file(url, aes_key)` | 下载并解密文件 |
| `is_connected` | 连接状态（属性） |

### 4.3 `WSClient` 事件

| 事件 | 触发时机 | 回调参数 |
|------|---------|---------|
| `connected` | WebSocket 连接成功 | 无 |
| `authenticated` | 认证通过 | 无 |
| `disconnected` | 连接断开 | `reason: str` |
| `reconnecting` | 正在重连 | `attempt: int` |
| `error` | 发生错误 | `error: Exception` |
| `message` | 收到任意消息 | `frame: dict` |
| `message.text` | 文本消息 | `frame: dict` |
| `message.image` | 图片消息 | `frame: dict` |
| `message.file` | 文件消息 | `frame: dict` |
| `message.voice` | 语音消息 | `frame: dict` |
| `message.mixed` | 图文混排 | `frame: dict` |
| `event` | 收到任意事件 | `frame: dict` |
| `event.enter_chat` | 用户进入会话 | `frame: dict` |
| `event.template_card_event` | 点击模板卡片 | `frame: dict` |
| `event.feedback_event` | 用户反馈 | `frame: dict` |

---

## 5. robot_demo.py 详解 —— 消息接收与回复

### 5.1 工作流程

```
启动机器人
    │
    ├── 建立 WebSocket 长连接
    ├── 自动认证（BotID + Secret）
    ├── 启动心跳（每30秒 ping）
    │
    └── 等待消息/事件循环
         │
         ├── 收到消息 ──→ message.text / .image / .file 等
         │                    └── reply_stream() 流式回复
         │
         └── 收到事件 ──→ event.enter_chat
                              └── reply_welcome() 回复欢迎语
```

### 5.2 核心代码片段

#### 初始化客户端

```python
options = WSClientOptions(
    bot_id=BOT_ID,
    secret=SECRET,
    heartbeat_interval=30000,    # 30秒心跳
    reconnect_interval=1000,     # 1秒重连基础延迟
    max_reconnect_attempts=-1,   # 无限重连
)
client = WSClient(options)
```

#### 注册事件处理器

SDK 使用 `pyee` 事件驱动库，通过 `@client.on("事件名")` 装饰器注册：

```python
# 连接事件
@client.on("connected")
def on_connected():
    logger.info("✅ 长连接已建立")

@client.on("authenticated")
def on_authenticated():
    logger.info("✅ 认证成功")

# 消息事件
@client.on("message.text")
def on_text_message(frame):
    # frame 结构:
    # {
    #   "cmd": "aibot_msg_callback",
    #   "headers": {"req_id": "..."},
    #   "body": {
    #     "msgid": "...",
    #     "aibotid": "...",
    #     "chatid": "...",
    #     "chattype": "group" | "single",
    #     "from": {"userid": "WangXiaoMing"},
    #     "msgtype": "text",
    #     "text": {"content": "@RobotA hello"}
    #   }
    # }
    body = frame.get("body", {})
    content = body.get("text", {}).get("content", "")
    from_user = body.get("from", {}).get("userid", "")
```

#### 流式回复消息

```python
async def _handle_text_message(self, frame, content):
    stream_id = f"stream_{int(time.time() * 1000)}"

    # 第1步：首次发送（finish=False）
    await client.reply_stream(
        frame=frame,
        stream_id=stream_id,
        content="正在思考中...",
        finish=False,
    )

    # 第2步：更新内容（相同 stream_id）
    await asyncio.sleep(1)
    await client.reply_stream(
        frame=frame,
        stream_id=stream_id,
        content="这是更新后的内容",
        finish=False,
    )

    # 第3步：结束流式消息（finish=True）
    await asyncio.sleep(1)
    await client.reply_stream(
        frame=frame,
        stream_id=stream_id,
        content="这是最终内容",
        finish=True,           # ← 标记完成
    )
```

> **注意**：
> - 首次回复用新 `stream_id` 创建消息，后续用相同 id 更新
> - **10 分钟内**必须完成所有刷新并设置 `finish=True`
> - 同一次回调的所有流式回复需使用回调中相同的 `req_id`（SDK 自动处理）

#### 回复欢迎语

```python
# 用户进入会话时触发（enter_chat）
@client.on("event.enter_chat")
def on_enter_chat(frame):
    welcome_body = {
        "msgtype": "text",
        "text": {"content": "您好！我是智能助手，有什么可以帮您的吗？"},
    }
    await client.reply_welcome(frame, welcome_body)
```

> ⚠️ 收到事件后 **5 秒内** 必须回复，超时无效。

#### 完整消息帧结构

**文本消息回调：**
```json
{
    "cmd": "aibot_msg_callback",
    "headers": {"req_id": "msg_xxx"},
    "body": {
        "msgid": "MSGID",
        "aibotid": "BOTID",
        "chatid": "CHATID",
        "chattype": "group",
        "from": {"userid": "USERID"},
        "msgtype": "text",
        "text": {"content": "@机器人 你好"}
    }
}
```

**进入会话事件回调：**
```json
{
    "cmd": "aibot_event_callback",
    "headers": {"req_id": "event_xxx"},
    "body": {
        "msgid": "MSGID",
        "create_time": 1700000000,
        "aibotid": "BOTID",
        "from": {"userid": "USERID"},
        "msgtype": "event",
        "event": {"eventtype": "enter_chat"}
    }
}
```

---

## 6. send_active.py 详解 —— 主动消息推送

### 6.1 工作流程

```
用户必须先给机器人发过至少一条消息
         │
         ▼
运行 send_active.py
    │
    ├── 输入目标 userid/chatid（调用前输入）
    ├── 建立 WebSocket 连接
    ├── 自动认证
    ├── 发送 Markdown 消息
    ├── 发送模板卡片消息
    └── 断开连接
```

### 6.2 ⚠️ 重要前提

> **用户必须先给机器人发过消息**，之后机器人才能主动推送给该会话。
> 
> 速率限制：同一会话 **30 条/分钟**、**1000 条/小时**。

### 6.3 核心代码

```python
# 主动推送 Markdown 消息
markdown_body = {
    "msgtype": "markdown",
    "markdown": {
        "content": "# 标题\n\n**加粗**\n- 列表项\n[链接](https://...)"
    },
}
result = await client.send_message(chatid, markdown_body)
# result = {"errcode": 0, "errmsg": "ok"}  ← 成功


# 主动推送模板卡片消息
card_body = {
    "msgtype": "template_card",
    "template_card": {
        "card_type": "text_notice",
        "source": {"desc": "系统通知"},
        "main_title": {
            "title": "告警标题",
            "desc": "告警描述",
        },
        "card_action": {
            "type": 1,
            "url": "https://work.weixin.qq.com",
        },
        "vertical_content_list": [
            {"title": "服务器", "desc": "WebServer-01"},
            {"title": "CPU", "desc": "92.5%"},
        ],
    },
}
result = await client.send_message(chatid, card_body)
```

### 6.4 支持的消息类型（主动推送）

| 类型 | msgtype | 说明 |
|------|---------|------|
| Markdown | `markdown` | 支持标准 Markdown 语法 |
| 模板卡片 | `template_card` | 支持多种卡片类型 |
| 文件 | `file` | 需先上传临时素材获取 `media_id` |
| 图片 | `image` | 需先上传临时素材获取 `media_id` |
| 语音 | `voice` | 需先上传临时素材获取 `media_id` |
| 视频 | `video` | 需先上传临时素材获取 `media_id` |

### 6.5 获取 userid 和 chatid 的方法

| 方式 | 说明 |
|------|------|
| 运行 `robot_demo.py` | 同事@机器人发消息，控制台会打印 `from=USERID` 和 `chatid` |
| 企业管理后台 | 通讯录 → 点击成员 → 查看账号（userid） |
| 通讯录 API | `GET /cgi-bin/user/list?access_token=TOKEN` |

> 单聊主动推送时，`chatid` 直接填对方的 **userid** 即可，无需额外的 chatid。

---

## 7. 完整事件与消息类型对照

### 7.1 消息类型

| SDK 事件 | 回调 cmd | msgtype | 说明 |
|---------|----------|---------|------|
| `message` | `aibot_msg_callback` | 任意 | 所有消息 |
| `message.text` | `aibot_msg_callback` | `text` | 文本消息 |
| `message.image` | `aibot_msg_callback` | `image` | 图片消息（仅单聊） |
| `message.mixed` | `aibot_msg_callback` | `mixed` | 图文混排 |
| `message.voice` | `aibot_msg_callback` | `voice` | 语音消息（仅单聊） |
| `message.file` | `aibot_msg_callback` | `file` | 文件消息（仅单聊） |

### 7.2 事件类型

| SDK 事件 | eventtype | 说明 |
|---------|-----------|------|
| `event` | 任意 | 所有事件 |
| `event.enter_chat` | `enter_chat` | 用户进入单聊会话 |
| `event.template_card_event` | `template_card_event` | 点击模板卡片按钮 |
| `event.feedback_event` | `feedback_event` | 用户反馈 |
| `event.disconnected_event` | `disconnected_event` | 被新连接踢下线 |

### 7.3 回复/推送命令

| SDK 方法 | cmd | 使用场景 |
|---------|-----|---------|
| `reply()` | `aibot_respond_msg` | 通用消息回复 |
| `reply_stream()` | `aibot_respond_msg` | 流式消息回复 |
| `reply_welcome()` | `aibot_respond_welcome_msg` | 回复欢迎语 |
| `reply_template_card()` | `aibot_respond_msg` | 回复模板卡片 |
| `update_template_card()` | `aibot_respond_update_msg` | 更新模板卡片 |
| `send_message()` | `aibot_send_msg` | 主动推送消息 |

---

## 8. 常见问题

### 8.1 连接失败或认证失败

```
❌ 连接错误: Authentication failed: invalid credential (code: 40001)
```

**检查项：**
1. `config.py` 中的 BotID 和 Secret 是否正确
2. 企业微信后台是否已开启 **API 模式 → 长连接**
3. Secret 是长连接专用密钥，与 Webhook 模式的 Token/EncodingAESKey 不同

### 8.2 脚本卡住无响应

```
原因：input() 阻塞了 asyncio 事件循环
解决：将 input() 移到 asyncio.run() 之前调用
```

### 8.3 收不到消息

1. 确认机器人已在目标群聊中
2. 确认已开启 API 模式并选择了长连接
3. 检查是否有其他连接占用（**每个机器人只能有一个长连接**）

### 8.4 主动推送失败

```
errcode=42045 - 模板卡片格式错误
解决：检查 card_type 对应的必填字段是否齐全
```

### 8.5 断线重连

SDK 已内置指数退避重连机制：

```python
# 配置示例
WSClientOptions(
    reconnect_interval=1000,     # 基础延迟 1 秒
    max_reconnect_attempts=-1,   # 无限重连（推荐）
)
```

可以通过事件监听重连状态：

```python
@client.on("disconnected")
def on_disconnected(reason):
    logger.warning(f"连接断开: {reason}")  # SDK 会自动重连

@client.on("reconnecting")
def on_reconnecting(attempt):
    logger.info(f"第 {attempt} 次重连...")
```

---

## 附录：参考链接

- [企业微信智能机器人长连接官方文档](https://developer.work.weixin.qq.com/document/path/101463)
- [企业微信 SDK GitHub](https://github.com/WecomTeam/wecom-aibot-python-sdk)
- [企业微信全局错误码](https://developer.work.weixin.qq.com/document/path/90313)
