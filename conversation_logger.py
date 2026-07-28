"""
对话日志保存模块

功能：
1. 自动记录所有收发消息（文本、图片、语音、文件等）
2. 按日期分文件存储（logs/YYYY-MM-DD.json）
3. 记录消息方向（incoming/outgoing）、消息类型、内容、用户、时间等
4. 支持按会话 ID 检索日志
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger("WeChatBot")


class ConversationLogger:
    """对话日志记录器"""

    def __init__(self, log_dir: str = "logs"):
        """
        :param log_dir: 日志存储目录（相对或绝对路径）
        """
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"📁 对话日志目录: {self.log_dir.resolve()}")

    def _get_today_file(self) -> Path:
        """获取当天的日志文件路径"""
        date_str = datetime.now().strftime("%Y-%m-%d")
        return self.log_dir / f"{date_str}.json"

    def _load_today_logs(self) -> list:
        """加载当天已有的日志"""
        file_path = self._get_today_file()
        if file_path.exists():
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, Exception):
                return []
        return []

    def _save_logs(self, logs: list):
        """保存日志到当天文件"""
        file_path = self._get_today_file()
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(logs, f, ensure_ascii=False, indent=2)

    def log(
        self,
        direction: str,
        msg_type: str,
        content: str,
        from_user: str = "",
        to_user: str = "",
        chattype: str = "",
        msgid: str = "",
        extra: Optional[dict] = None,
    ):
        """
        记录一条对话日志

        :param direction: 消息方向 - "incoming"（接收）或 "outgoing"（发送）
        :param msg_type: 消息类型 - "text", "image", "voice", "file", "markdown", "template_card" 等
        :param content: 消息内容
        :param from_user: 发送方 userid
        :param to_user: 接收方 userid/chatid
        :param chattype: 会话类型
        :param msgid: 消息 ID
        :param extra: 附加信息（可选）
        """
        record = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "direction": direction,
            "msg_type": msg_type,
            "content": content,
            "from_user": from_user,
            "to_user": to_user,
            "chattype": chattype,
            "msgid": msgid,
        }
        if extra:
            record["extra"] = extra

        # 加载现有日志并追加
        logs = self._load_today_logs()
        logs.append(record)
        self._save_logs(logs)

        # 同时输出到控制台
        direction_icon = "📤" if direction == "outgoing" else "📥"
        logger.info(
            f"{direction_icon} [日志] {msg_type} | "
            f"{'from=' + from_user if from_user else ''}"
            f"{' to=' + to_user if to_user else ''}"
            f" content='{content[:80]}{'...' if len(content) > 80 else ''}'"
        )

    def search(self, keyword: str = "", date: str = "", user: str = "") -> list:
        """
        搜索对话日志

        :param keyword: 按内容关键词搜索
        :param date: 按日期搜索（格式：YYYY-MM-DD），为空则搜索所有
        :param user: 按用户搜索
        :return: 匹配的日志列表
        """
        results = []

        if date:
            # 搜索指定日期
            file_path = self.log_dir / f"{date}.json"
            if file_path.exists():
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        logs = json.load(f)
                        results.extend(logs)
                except (json.JSONDecodeError, Exception):
                    pass
        else:
            # 搜索所有日志文件
            for file_path in sorted(self.log_dir.glob("*.json")):
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        logs = json.load(f)
                        results.extend(logs)
                except (json.JSONDecodeError, Exception):
                    continue

        # 过滤
        filtered = []
        for record in results:
            if keyword and keyword.lower() not in record.get("content", "").lower():
                continue
            if user and user not in record.get("from_user", "") and user not in record.get("to_user", ""):
                continue
            filtered.append(record)

        return filtered

    def get_stats(self) -> dict:
        """获取日志统计信息"""
        total = 0
        incoming = 0
        outgoing = 0
        by_type = {}

        for file_path in self.log_dir.glob("*.json"):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    logs = json.load(f)
                    total += len(logs)
                    for record in logs:
                        if record.get("direction") == "incoming":
                            incoming += 1
                        else:
                            outgoing += 1
                        mt = record.get("msg_type", "unknown")
                        by_type[mt] = by_type.get(mt, 0) + 1
            except (json.JSONDecodeError, Exception):
                continue

        return {
            "total": total,
            "incoming": incoming,
            "outgoing": outgoing,
            "by_type": by_type,
            "log_dir": str(self.log_dir.resolve()),
        }
