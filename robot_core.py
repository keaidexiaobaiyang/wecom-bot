from aibot import (
    WSClient,
    WSClientOptions,
    DefaultLogger,
    EventType,
)

BOT_ID = "your_bot_id"
SECRET = "your_secret"
HEARTBEAT_INTERVAL = 30000 
RECONNECT_INTERVAL = 1000
MAX_RECONNECT_ATTEMPTS = 5
REQUEST_TIMEOUT = 5000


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
            print(f"收到消息: {frame}")

        # 收到文本消息事件
        @self.client.on("text_message")
        def on_text_message(frame):
            print(f"收到文本消息: {frame}")

        
