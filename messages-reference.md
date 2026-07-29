# 企业微信机器人 - 消息结构参考手册

> 基于 `wecom-aibot-python-sdk` 的实际抓包数据整理

---

## 目录

1. [收到的消息结构（Incoming）](#1-收到的消息结构incoming)
   - [1.1 通用消息框架](#11-通用消息框架)
   - [1.2 文本消息（单聊）](#12-文本消息单聊)
   - [1.3 文本消息（群聊）](#13-文本消息群聊)
   - [1.4 引用消息](#14-引用消息)
   - [1.5 图片消息](#15-图片消息)
   - [1.6 事件回调：用户进入会话](#16-事件回调用户进入会话)
2. [发送消息结构（Outgoing）](#2-发送消息结构outgoing)
   - [2.1 发送文本消息](#21-发送文本消息)
   - [2.2 发送 Markdown 消息](#22-发送-markdown-消息)
   - [2.3 发送模板卡片消息](#23-发送模板卡片消息)
   - [2.4 流式回复](#24-流式回复)
   - [2.5 回复欢迎语](#25-回复欢迎语)
3. [关键字段速查表](#3-关键字段速查表)
4. [常见问题](#4-常见问题)

---

## 1. 收到的消息结构（Incoming）

### 1.1 通用消息框架

所有收到的消息都遵循这个外层结构：

```json
{
  "cmd": "aibot_msg_callback",              // 固定命令字
  "headers": {
    "req_id": "M943F2osSjSjV6df1irMlwAA"   // 请求ID，SDK自动处理
  },
  "body": {
    "msgid": "xxx",                          // 消息唯一ID
    "aibotid": "aibU9v47j1_xxx",            // 机器人ID
    "chattype": "single",                    // 会话类型
    "from": {
      "userid": "woOnh5DQAAxxx"             // 发送者userid
    },
    "msgtype": "text",                       // 消息类型
    "response_url": "https://...",           // 回复地址（SDK内部处理）
    // ... 不同类型的具体内容 ...
  }
}
```

#### 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `cmd` | string | 固定为 `"aibot_msg_callback"`（消息）或 `"aibot_event_callback"`（事件） |
| `headers.req_id` | string | 请求唯一标识，**回复时必须透传此 ID**，SDK 自动处理 |
| `body.msgid` | string | 消息 ID，每条消息唯一 |
| `body.aibotid` | string | 你的机器人 BotID |
| `body.chattype` | string | `"single"` = 单聊，`"group"` = 群聊 |
| `body.from.userid` | string | 发送者的企业微信 userid |
| `body.msgtype` | string | 消息类型：`text` / `image` / `file` / `voice` / `mixed` / `event` |
| `body.response_url` | string | 回复消息的 URL（**SDK 内部使用，你不需要操作它**） |

> `body.chatid` — **只有群聊才有**，单聊没有此字段。

---

### 1.2 文本消息（单聊）

```json
{
  "body": {
    "msgid": "09e8480f6cd492a791ee70f47489c6d9",
    "aibotid": "aibU9v47j1_xxx",
    "chattype": "single",
    "from": { "userid": "woOnh5DQAAtjxdEYoyvivCl9ejx0ARjg" },
    "msgtype": "text",
    "response_url": "https://qyapi.weixin.qq.com/cgi-bin/aibot/response?...",
    "text": {
      "content": "私聊信息测试"
    }
  }
}
```

**代码中读取：**
```python
content = body.get("text", {}).get("content", "")
from_user = body.get("from", {}).get("userid", "")
```

---

### 1.3 文本消息（群聊）

```json
{
  "body": {
    "msgid": "9e2b6e64ed53f2dc71f35933ad028e7b",
    "aibotid": "aibU9v47j1_xxx",
    "chatid": "wrOnh5DQAAmrOHarnjrgu-oOsqmqDa8A",     // ← 群聊特有的会话ID
    "chattype": "group",
    "from": { "userid": "woOnh5DQAAtjxdEYoyvivCl9ejx0ARjg" },
    "msgtype": "text",
    "response_url": "https://qyapi.weixin.qq.com/cgi-bin/aibot/response?...",
    "text": {
      "content": "@企微机器人测试demo 引用消息测试"
    }
  }
}
```

**群聊 vs 单聊区别：**

| 字段 | 单聊 | 群聊 |
|------|------|------|
| `chattype` | `"single"` | `"group"` |
| `chatid` | ❌ 没有 | ✅ 有，群聊会话ID |
| `text.content` | 纯消息内容 | 通常含 `@机器人名` |

---

### 1.4 引用消息

当用户在企微中**长按消息 → 引用**后回复时，消息会多一个 `quote` 字段：

```json
{
  "body": {
    "msgid": "9e2b6e64ed53f2dc71f35933ad028e7b",
    "chattype": "group",
    "from": { "userid": "woOnh5DQAAtjxdEYoyvivCl9ejx0ARjg" },
    "msgtype": "text",
    "text": {
      "content": "@企微机器人测试demo 引用消息测试"
    },
    "quote": {                                          // ← 引用信息
      "msgtype": "text",
      "text": {
        "content": "引用消息测试"                        // ← 被引用的原文
      }
    }
  }
}
```

**代码中检测引用：**
```python
quote = body.get("quote", {})
if quote:
    quoted_text = quote.get("text", {}).get("content", "")
    # 用户引用了某条消息进行回复
```

---

### 1.5 图片消息

```json
{
  "body": {
    "msgid": "2b951f70c9ee7eb5ba0d3813995efc49",
    "chattype": "single",
    "from": { "userid": "woOnh5DQAAtjxdEYoyvivCl9ejx0ARjg" },
    "msgtype": "image",
    "response_url": "https://qyapi.weixin.qq.com/cgi-bin/aibot/response?...",
    "image": {
      "url": "https://ww-aibot-img-xxx.cos.ap-guangzhou.myqcloud.com/...",
      "aeskey": "9fy58czjSbq8kNvF1aRO/Ui/Zge1LUZ1ieE2XDfApnQ"
    }
  }
}
```

**代码中下载图片：**
```python
url = body.get("image", {}).get("url", "")
aeskey = body.get("image", {}).get("aeskey", "")
# 下载并解密：
# await self.client.download_file(url, aeskey)
```

---

### 1.6 事件回调：用户进入会话

```json
{
  "cmd": "aibot_event_callback",
  "headers": { "req_id": "event_xxx" },
  "body": {
    "msgid": "MSGID",
    "create_time": 1700000000,
    "aibotid": "BOTID",
    "from": { "userid": "USERID" },
    "msgtype": "event",
    "event": {
      "eventtype": "enter_chat"
    }
  }
}
```

**其他事件类型：**
| eventtype | 说明 |
|-----------|------|
| `enter_chat` | 用户进入单聊会话 |
| `template_card_event` | 点击模板卡片按钮 |
| `feedback_event` | 用户反馈 |
| `disconnected_event` | 被新连接踢下线 |

---

## 2. 发送消息结构（Outgoing）

### 2.1 发送文本消息

```python
body = {
    "msgtype": "text",
    "text": {
        "content": "你好，这是一条文本消息"
    }
}

# 回复消息
await self.client.reply(frame, body)

# 主动推送
await self.client.send_message(chatid, body)
```

**参数说明：**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `msgtype` | string | ✅ | 固定为 `"text"` |
| `text.content` | string | ✅ | 文本内容，最长 2048 字节 |

---

### 2.2 发送 Markdown 消息

```python
body = {
    "msgtype": "markdown",
    "markdown": {
        "content": (
            "# 标题\n\n"
            "**加粗文字**\n"
            "- 列表项1\n"
            "- 列表项2\n\n"
            "[链接文字](https://example.com)\n"
            "> 引用文字"
        )
    }
}

await self.client.reply(frame, body)
```

**Markdown 支持语法：**

| 语法 | 示例 |
|------|------|
| 标题 | `# 一级` / `## 二级` |
| 加粗 | `**文字**` |
| 斜体 | `*文字*` |
| 链接 | `[显示文字](url)` |
| 列表 | `- 项目` / `1. 项目` |
| 引用 | `> 引用内容` |
| 分割线 | `---` |

---

### 2.3 发送模板卡片消息

```python
body = {
    "msgtype": "template_card",
    "template_card": {
        "card_type": "text_notice",                  # 卡片类型
        "source": {
            "desc": "系统通知",                       # 来源标签
        },
        "main_title": {
            "title": "告警标题",                       # 主标题
            "desc": "这是一条告警描述",                 # 副标题
        },
        "card_action": {
            "type": 1,                                # 1=跳转URL, 2=跳转小程序
            "url": "https://work.weixin.qq.com",
        },
        "vertical_content_list": [                    # 垂直列表
            {"title": "服务器", "desc": "WebServer-01"},
            {"title": "CPU", "desc": "92.5%"},
            {"title": "内存", "desc": "16.2GB/32GB"},
        ],
    }
}

await self.client.reply_template_card(frame, body)
# 或
await self.client.send_message(chatid, body)
```

**模板卡片类型 `card_type`：**
| 类型 | 说明 |
|------|------|
| `text_notice` | 文本通知型 |
| `news_notice` | 图文新闻型 |
| `button_interaction` | 按钮交互型 |
| `vote_interaction` | 投票交互型 |
| `multiple_interaction` | 多项选择题型 |

---

### 2.4 流式回复

流式回复用于"打字中"效果 — 先发送"正在思考"，再逐步更新内容：

```python
# 第1步：首次发送（finish=False，内容可逐步更新）
stream_id = f"stream_{int(time.time() * 1000)}"
await self.client.reply_stream(
    frame=frame,
    stream_id=stream_id,
    content="正在思考中...",
    finish=False,
)

# 第2步：更新内容（使用相同的 stream_id）
await asyncio.sleep(1)
await self.client.reply_stream(
    frame=frame,
    stream_id=stream_id,
    content="思考完毕，这是答案...",
    finish=False,
)

# 第3步：结束（finish=True，消息最终定型）
await self.client.reply_stream(
    frame=frame,
    stream_id=stream_id,
    content="这是最终回复内容",
    finish=True,
)
```

**流式回复规则：**
- 首次用新 `stream_id` 创建，后续用相同 id 更新
- **10 分钟内**必须完成并设置 `finish=True`
- 使用回调中相同的 `req_id`（SDK 自动处理）

---

### 2.5 回复欢迎语

用户进入单聊会话时，**5 秒内**回复欢迎语：

```python
welcome_body = {
    "msgtype": "text",
    "text": {
        "content": "您好！我是智能助手，有什么可以帮您的吗？"
    },
}

# 注意：使用 reply_welcome，不是 reply
await self.client.reply_welcome(frame, welcome_body)
```

---

## 3. 关键字段速查表

### 收到的消息字段

| 字段路径 | 类型 | 出现场景 | 说明 |
|----------|------|----------|------|
| `body.msgid` | string | 所有消息 | 消息唯一 ID |
| `body.chattype` | string | 所有消息 | `"single"` 或 `"group"` |
| `body.chatid` | string | **仅群聊** | 群聊会话 ID |
| `body.from.userid` | string | 所有消息 | 发送者 userid |
| `body.msgtype` | string | 所有消息 | `text`/`image`/`file`/`voice`/`mixed`/`event` |
| `body.text.content` | string | 文本消息 | 消息文本内容 |
| `body.image.url` | string | 图片消息 | 图片下载地址 |
| `body.image.aeskey` | string | 图片消息 | 图片解密密钥 |
| `body.quote` | object | **引用消息** | 被引用的消息内容 |
| `body.quote.text.content` | string | 引用消息 | 被引用的原文 |
| `body.event.eventtype` | string | 事件回调 | 事件类型 |

### 发送消息参数

| API 方法 | 使用场景 | 消息类型 |
|----------|----------|----------|
| `client.reply(frame, body)` | 回复当前消息 | text / markdown / template_card |
| `client.reply_stream(...)` | 流式回复（打字中效果） | text（流式） |
| `client.reply_welcome(frame, body)` | 用户进入会话时（5秒内） | text / markdown |
| `client.reply_template_card(frame, card)` | 回复模板卡片 | template_card |
| `client.send_message(chatid, body)` | 主动推送消息 | text / markdown / template_card |
| `client.update_template_card(frame, card)` | 更新已发送的模板卡片（5秒内） | template_card |

---

## 4. 常见问题

### Q: 单聊和群聊怎么区分？
看 `body.chattype`：
- `"single"` → 单聊，**没有** `chatid`
- `"group"` → 群聊，**有** `chatid`

### Q: 主动推送时 chatid 填什么？
- **单聊**：填对方的 **userid**
- **群聊**：填群聊的 **chatid**

### Q: 怎么判断用户引用了消息？
检测 `body.quote` 字段是否存在：
```python
if body.get("quote"):
    quoted = body["quote"]["text"]["content"]
```

### Q: 怎么下载用户发的图片？
```python
url = body["image"]["url"]
aeskey = body["image"]["aeskey"]
file_data = await client.download_file(url, aeskey)
```
