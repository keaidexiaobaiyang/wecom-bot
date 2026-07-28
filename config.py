"""
企业微信智能机器人 - 配置文件
请将下方配置替换为你在企业微信管理后台获取的 BotID 和 Secret
"""
import os

# ========== 必须配置 ==========
BOT_ID = "aibesrbhGwRFSXeWHGWuuMRFiUSEWyJorJA"
SECRET = "WQkppEXuMiwWdQwPzp22EYqiYN2JRWYOVBZocIe6xIL"

# ========== 可选配置 ==========
HEARTBEAT_INTERVAL = 30000       # 心跳间隔（毫秒），默认30秒
RECONNECT_INTERVAL = 1000        # 重连基础延迟（毫秒）
MAX_RECONNECT_ATTEMPTS = -1      # 最大重连次数，-1 表示无限重连
REQUEST_TIMEOUT = 10000          # 请求超时时间（毫秒）

momo_id = 'woOnh5DQAAivQ2jS9cTwPtSChXhgS5zg'
liuhua_id = 'woOnh5DQAAtjxdEYoyvivCl9ejx0ARjg'