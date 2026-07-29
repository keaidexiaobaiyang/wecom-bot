import asyncio
import json

from aibot import (
    WSClient,
    WSClientOptions,
    EventType,
)

# from config import (
#     BOT_ID,
#     SECRET,
#     HEARTBEAT_INTERVAL,
#     RECONNECT_INTERVAL,
#     MAX_RECONNECT_ATTEMPTS,
#     REQUEST_TIMEOUT,
# )
BOT_ID = "aibU9v47j1_VSoFUAwJQbOAAypSfz3jgaNp"
SECRET = "IbIIx3P7DL1U9fW5s2qrUwugpoaWSthH3Eb5g6BE2RO"

# ========== 可选配置 ==========
HEARTBEAT_INTERVAL = 30000       # 心跳间隔（毫秒），默认30秒
RECONNECT_INTERVAL = 1000        # 重连基础延迟（毫秒）
MAX_RECONNECT_ATTEMPTS = -1      # 最大重连次数，-1 表示无限重连
REQUEST_TIMEOUT = 10000          # 请求超时时间（毫秒）


class WeWorkBot:
    def __init__(self):

        # 构造 SDK 配置
        options = WSClientOptions(
            bot_id=BOT_ID,
            secret=SECRET,
            heartbeat_interval=HEARTBEAT_INTERVAL,
            reconnect_interval=RECONNECT_INTERVAL,
            max_reconnect_attempts=MAX_RECONNECT_ATTEMPTS,
            request_timeout=REQUEST_TIMEOUT,
        )

        # 创建 SDK 客户端
        self.client = WSClient(options)
        self._setup_handlers()

    def _setup_handlers(self):
        """注册事件处理器"""

        # ---连接生命周期事件---
        # 连接成功事件
        @self.client.on("connected")
        def on_connected():
            print("连接成功")

        # 认证成功事件
        @self.client.on("authenticated")
        def on_authenticated():
            print("认证成功")

        # 断开连接事件
        @self.client.on("disconnected")
        def on_disconnected(reason):
            print(f"连接断开，原因: {reason}")

        
        # ---消息事件---
        # 收到消息事件
        @self.client.on("message")
        def on_message(frame):
            print(f"\n{'='*60}")
            print(f"📩 收到消息 (通用):")
            print(f"{'='*60}")
            print(json.dumps(frame, indent=2, ensure_ascii=False))

        # 收到文本消息事件
        @self.client.on("message.text")
        def on_text_message(frame):
            print(f"\n{'='*60}")
            print(f"💬 收到文本消息:")
            print(f"{'='*60}")
            print(json.dumps(frame, indent=2, ensure_ascii=False))

        # 收到图片消息事件
        @self.client.on("message.image")
        def on_image_message(frame):
            print(f"\n{'='*60}")
            print(f"🖼️ 收到图片消息:")
            print(f"{'='*60}")
            print(json.dumps(frame, indent=2, ensure_ascii=False))

        # 收到文件消息事件
        @self.client.on("message.file")
        def on_file_message(frame):
            print(f"\n{'='*60}")
            print(f"📎 收到文件消息:")
            print(f"{'='*60}")
            print(json.dumps(frame, indent=2, ensure_ascii=False))

        # 收到语音消息事件
        @self.client.on("message.voice")
        def on_voice_message(frame):
            print(f"\n{'='*60}")
            print(f"🎤 收到语音消息:")
            print(f"{'='*60}")
            print(json.dumps(frame, indent=2, ensure_ascii=False))

        # 收到图文混排消息事件
        @self.client.on("message.mixed")
        def on_mixed_message(frame):
            print(f"\n{'='*60}")
            print(f"📰 收到图文混排消息:")
            print(f"{'='*60}")
            print(json.dumps(frame, indent=2, ensure_ascii=False))


        #---事件回调---
        # 通用事件处理
        @self.client.on("event")
        def on_event(frame):
            print(f"\n{'='*60}")
            print(f"📢 收到事件:")
            print(f"{'='*60}")
            print(json.dumps(frame, indent=2, ensure_ascii=False))

        # 用户进入会话事件
        @self.client.on(f"event.{EventType.EnterChat}")
        def on_user_join(frame):
            print(f"\n{'='*60}")
            print(f"👋 用户进入会话:")
            print(f"{'='*60}")
            print(json.dumps(frame, indent=2, ensure_ascii=False))

    async def start(self):
        """启动机器人客户端"""
        await self.client.connect()

async def main():
    """主程序入口"""
    bot = WeWorkBot()
    print("启动机器人客户端...")
    await bot.start()
        # 在这里可以添加其他逻辑，例如发送消息、处理事件等
    while True:
        await asyncio.sleep(1)  # 保持运行

if __name__ == "__main__":
    asyncio.run(main())


