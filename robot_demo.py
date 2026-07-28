"""
企业微信智能机器人 - Python SDK 完整示例

功能演示：
1. 建立 WebSocket 长连接（自动心跳保活、断线重连）
2. 接收用户消息（文本/图片/语音/文件等）
3. 接收事件回调（进入会话/模板卡片点击等）
4. 回复消息（支持流式回复、模板卡片）
5. 发送欢迎语
6. 主动推送消息
7. 文件下载与解密

运行方式：
    python robot_demo.py

首次使用请先配置 config.py 中的 BotID 和 Secret
"""

import asyncio
import json
import logging
import re
import sys
import time
import requests

from aiohttp import web

def post_agent(text):
    agentid = "tk8aLY4gekDS4E9K"
    url = f"https://deop.ai-indeed.com/frameWorkPortal/agent/openAPI/v1/{agentid}/chat-messages"

    headers = {
        "appKey": "6b881563ad6e4461a26a48e924b55769",
        "appSecret":"bpfb8ofw35ufom0l3aogywth1sty5y" ,

    }
    data = {
        # "conversationId":"7a99d430-9cc5-4d25-b4a9-d0971bf88e0d",
    "inputs": {
    },
    "query": text,
    "autoGenerateName": True,
    "files": [],
    "responseMode": "blocking",#streaming流式模式
    "meta": {
        "jobAdd": {
        },
        "timeout": 1745145477613,
        "silentOperationFlag": False
        }
    }

    response = requests.post(url,headers=headers,json=data)
    # print(response.text)
    data = response.json()
    print(data)
    return data["answer"]


from aibot import (
    WSClient,
    WSClientOptions,
    DefaultLogger,
    EventType,
)

# 对话日志
from conversation_logger import ConversationLogger

# 导入配置
from config import (
    BOT_ID,
    SECRET,
    HEARTBEAT_INTERVAL,
    RECONNECT_INTERVAL,
    MAX_RECONNECT_ATTEMPTS,
    REQUEST_TIMEOUT,
    momo_id,
    liuhua_id,
)

# ============================================================
# 留言模式：人员名称 → 企业微信 userid 映射表
# ============================================================

# 最大引用链路深度（超过此值拒绝继续回复）
MAX_CHAIN_DEPTH = 30

PERSON_MAP = {
    'momo': momo_id,
    '六花': liuhua_id,
    'liuhua': liuhua_id,
    '安涛':liuhua_id,
}

map2={
    "woOnh5DQAAivQ2jS9cTwPtSChXhgS5zg":"苏优优",
    "woOnh5DQAAtjxdEYoyvivCl9ejx0ARjg":"六花"
}


def comment_model(text: str, person_name: str) -> str:
    """
    解析留言目标人员 ID

    :param text: 留言内容
    :param person_name: 人员名称（支持 momo/六花 等，也支持直接填 userid）
    :return: 目标人员的 userid
    """
    person_name = person_name.strip()
    target_id = PERSON_MAP.get(person_name)
    if not target_id:
        # 未匹配到映射表，直接使用用户输入作为 userid
        target_id = person_name
    return target_id


def parse_comment(content: str):
    """
    从用户消息中解析留言信息

    支持的格式举例：
      留言：请查收报告 人员：六花
      留言：今天记得开会
      人员：momo

    :param content: 用户消息原文
    :return: (comment_text, person_name) 或 (None, None)
    """
    # 使用贪婪匹配 .+ 确保匹配到最后一个「人员：」
    match = re.search(r'留言[：:]\s*(.+)人员[：:]\s*(\S+)', content, re.DOTALL)

    if not match:
        return None, None

    comment_text = match.group(1).strip()
    person_name = match.group(2).strip()
    return comment_text, person_name


# ============================================================
# 第一部分：日志配置
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("WeChatBot")


# ============================================================
# 第二部分：自定义日志适配器（将 logging 适配到 SDK 的 Logger 协议）
# ============================================================

class PythonLogger:
    """将 Python logging 适配为 SDK 的 Logger 接口"""

    def debug(self, message: str, *args):
        logger.debug(message)

    def info(self, message: str, *args):
        logger.info(message)

    def warn(self, message: str, *args):
        logger.warning(message)

    def error(self, message: str, *args):
        logger.error(message)


# ============================================================
# 第三部分：机器人主类
# ============================================================

class WeWorkBot:
    """企业微信智能机器人"""

    def __init__(self, log_dir: str = "logs"):
        # 对话日志记录器
        self.conv_logger = ConversationLogger(log_dir)

        # 构造 SDK 配置
        options = WSClientOptions(
            bot_id=BOT_ID,
            secret=SECRET,
            heartbeat_interval=HEARTBEAT_INTERVAL,
            reconnect_interval=RECONNECT_INTERVAL,
            max_reconnect_attempts=MAX_RECONNECT_ATTEMPTS,
            request_timeout=REQUEST_TIMEOUT,
            logger=PythonLogger(),
        )

        # 创建 SDK 客户端
        self.client = WSClient(options)
        self._setup_handlers()

        # HTTP 推送服务器
        self._http_app = web.Application()
        self._http_app.router.add_post('/send', self._handle_http_send)
        self._http_runner = None

        # 留言回复映射: {original_msgid: {from_user, from_name, target_id, ...}}
        self._comment_map: dict = {}

    def _setup_handlers(self):
        """注册事件处理器"""

        # ---------- 连接生命周期事件 ----------
        @self.client.on("connected")
        def on_connected():
            logger.info("✅ 长连接已建立")

        @self.client.on("authenticated")
        def on_authenticated():
            logger.info("✅ 认证成功，已订阅消息")

        @self.client.on("disconnected")
        def on_disconnected(reason):
            logger.warning(f"⚠️ 连接断开，原因: {reason}")

        @self.client.on("reconnecting")
        def on_reconnecting(attempt):
            logger.info(f"🔄 正在重连... 第 {attempt} 次尝试")

        @self.client.on("error")
        def on_error(error):
            logger.error(f"❌ 连接错误: {error}")

        # ---------- 消息事件 ----------
        @self.client.on("message")
        def on_message(frame):
            """通用消息处理器"""
            body = frame.get("body", {})
            msgtype = body.get("msgtype", "")
            logger.info(f"📩 收到消息: type={msgtype}")

        @self.client.on("message.text")
        def on_text_message(frame):
            """收到文本消息"""
            body = frame.get("body", {})
            text = body.get("text", {})
            content = text.get("content", "")
            from_user = body.get("from", {}).get("userid", "")
            chattype = body.get("chattype", "")
            msgid = body.get("msgid", "")

            logger.info(
                f"💬 文本消息: from={from_user} chattype={chattype} "
                f"content='{content}' msgid={msgid}"
            )

            # 记录收到的消息
            self.conv_logger.log(
                direction="incoming",
                msg_type="text",
                content=content,
                from_user=from_user,
                chattype=chattype,
                msgid=msgid,
            )

            # ⭐ 示例：回复流式消息
            asyncio.ensure_future(self._handle_text_message(frame, content))

        @self.client.on("message.image")
        def on_image_message(frame):
            """收到图片消息（仅单聊）"""
            body = frame.get("body", {})
            image = body.get("image", {})
            url = image.get("url", "")
            aeskey = image.get("aeskey", "")
            from_user = body.get("from", {}).get("userid", "")
            msgid = body.get("msgid", "")
            logger.info(f"🖼️ 图片消息: url={url}")

            # 记录收到的图片消息
            self.conv_logger.log(
                direction="incoming",
                msg_type="image",
                content=f"[图片] url={url}",
                from_user=from_user,
                msgid=msgid,
                extra={"aeskey": aeskey},
            )
            # 可调用 self.client.download_file(url, aeskey) 下载解密

        @self.client.on("message.file")
        def on_file_message(frame):
            """收到文件消息（仅单聊）"""
            body = frame.get("body", {})
            file_info = body.get("file", {})
            url = file_info.get("url", "")
            aeskey = file_info.get("aeskey", "")
            from_user = body.get("from", {}).get("userid", "")
            msgid = body.get("msgid", "")
            logger.info(f"📎 文件消息: url={url}")

            # 记录收到的文件消息
            self.conv_logger.log(
                direction="incoming",
                msg_type="file",
                content=f"[文件] url={url}",
                from_user=from_user,
                msgid=msgid,
                extra={"aeskey": aeskey, "filename": file_info.get("filename", "")},
            )

        @self.client.on("message.voice")
        def on_voice_message(frame):
            """收到语音消息（仅单聊，自动转为文本）"""
            body = frame.get("body", {})
            voice = body.get("voice", {})
            from_user = body.get("from", {}).get("userid", "")
            msgid = body.get("msgid", "")
            logger.info(f"🎤 语音消息: {voice}")

            # 记录收到的语音消息
            self.conv_logger.log(
                direction="incoming",
                msg_type="voice",
                content=f"[语音] {voice}",
                from_user=from_user,
                msgid=msgid,
            )

        @self.client.on("message.mixed")
        def on_mixed_message(frame):
            """收到图文混排消息"""
            body = frame.get("body", {})
            from_user = body.get("from", {}).get("userid", "")
            msgid = body.get("msgid", "")
            logger.info("📰 图文混排消息")

            # 记录收到的图文混排消息
            self.conv_logger.log(
                direction="incoming",
                msg_type="mixed",
                content="[图文混排消息]",
                from_user=from_user,
                msgid=msgid,
            )
            #content = text.get("content", "")
            asyncio.ensure_future(self._handle_text_message(frame, "我不想看图片谢谢！"))

        # ---------- 事件回调 ----------
        @self.client.on("event")
        def on_event(frame):
            """通用事件处理器"""
            body = frame.get("body", {})
            event = body.get("event", {})
            eventtype = event.get("eventtype", "") if isinstance(event, dict) else ""
            logger.info(f"📢 收到事件: {eventtype}")

        @self.client.on(f"event.{EventType.EnterChat}")
        def on_enter_chat(frame):
            """用户进入会话事件 - 回复欢迎语"""
            logger.info("👋 用户进入会话")

            welcome_body = {
                "msgtype": "text",
                "text": {
                    "content": "您好！我是智能助手，有什么可以帮您的吗？"
                },
            }
            asyncio.ensure_future(self._reply_welcome(frame, welcome_body))

        @self.client.on(f"event.{EventType.TemplateCardEvent}")
        def on_template_card_event(frame):
            """模板卡片点击事件"""
            logger.info("🃏 模板卡片被点击")
            body = frame.get("body", {})
            event = body.get("event", {})
            task_id = event.get("task_id", "") if isinstance(event, dict) else ""
            key = event.get("key", "") if isinstance(event, dict) else ""
            logger.info(f"   task_id={task_id}, key={key}")

        @self.client.on(f"event.{EventType.FeedbackEvent}")
        def on_feedback_event(frame):
            """用户反馈事件"""
            logger.info("👍 用户反馈事件")

    # ============================================================
    # 消息处理逻辑
    # ============================================================

    async def _handle_text_message(self, frame, content: str):
        """处理文本消息 - 引用回复 / 留言模式 / 演示流式回复"""

        # 调试：打印 frame 关键字段（排查引用结构）
        body = frame.get("body", {})
        logger.info(f"🔍 frame.body keys: {list(body.keys())}, quote={body.get('quote', 'N/A')}")

        # ================================================================
        # 优先检测：是否引用了某条留言进行回复
        # ================================================================
        reply_comment_info = self._check_comment_reply(frame, content)
        if reply_comment_info:
            old_comment_id, comment_info = reply_comment_info
            await self._handle_comment_reply(frame, old_comment_id, comment_info, content)
            return

        # ================================================================
        # 检测留言模式：同时包含「留言：」和「人员：」
        # ================================================================
        if '留言' in content and '人员' in content:
            comment_text, person_name = parse_comment(content)
            if comment_text and person_name:
                await self._handle_comment(frame, comment_text, person_name)
                return

        try:
            # 生成唯一的流式 ID
            stream_id = f"stream_{int(time.time() * 1000)}"

            # 获取会话信息
            body = frame.get("body", {})
            from_user = body.get("from", {}).get("userid", "")
            chattype = body.get("chattype", "")
            msgid = body.get("msgid", "")

            # 第一步：发送流式消息（finish=False 表示未结束）
            await self.client.reply_stream(
                frame=frame,
                stream_id=stream_id,
                content="正在思考中...",
                finish=False,
            )
            logger.info("📤 流式消息[第1次]: 正在思考中...")
            self.conv_logger.log(
                direction="outgoing",
                msg_type="text",
                content="正在思考中...",
                to_user=from_user,
                chattype=chattype,
                extra={"stream_id": stream_id, "finish": False, "reply_to_msgid": msgid},
            )

            # 模拟处理延迟
            await asyncio.sleep(1)

            # 第二步：更新流式内容
            reply = post_agent(content.replace("@六花测试新",""))
            part2 = f"你好！你发送的消息是：\n\n> {reply}\n\n我正在思考中哦..."
            await self.client.reply_stream(
                frame=frame,
                stream_id=stream_id,
                content=part2,
                finish=False,
            )
            logger.info("📤 流式消息[第2次]: 已更新内容")
            self.conv_logger.log(
                direction="outgoing",
                msg_type="text",
                content=part2,
                to_user=from_user,
                chattype=chattype,
                extra={"stream_id": stream_id, "finish": False, "reply_to_msgid": msgid},
            )

            await asyncio.sleep(1)

            # 第三步：结束流式消息（finish=True）
            final_reply = f"> {reply}\n\n---\n*我是一个智能机器人*"
            await self.client.reply_stream(
                frame=frame,
                stream_id=stream_id,
                content=final_reply,
                finish=True,
            )
            logger.info("📤 流式消息[完成]")
            self.conv_logger.log(
                direction="outgoing",
                msg_type="text",
                content=final_reply,
                to_user=from_user,
                chattype=chattype,
                extra={"stream_id": stream_id, "finish": True, "reply_to_msgid": msgid},
            )

        except Exception as e:
            logger.error(f"回复消息失败: {e}")

    async def _handle_comment(self, frame, comment_text: str, person_name: str):
        """
        留言模式：将留言内容推送给指定人员

        :param frame: 原始 WebSocket 帧（用于回复确认）
        :param comment_text: 留言内容
        :param person_name: 目标人员名称或 userid
        """
        try:
            body = frame.get("body", {})
            from_info = body.get("from", {})
            from_user = from_info.get("userid", "")
            #print("#######",from_info,body,frame)
            map2={
                    "woOnh5DQAAivQ2jS9cTwPtSChXhgS5zg":"苏优优",
                    "woOnh5DQAAtjxdEYoyvivCl9ejx0ARjg":"六花"
            }
            from_name = from_info.get("name", map2.get(from_user, from_user))  # 用户名，fallback 到 userid
            chattype = body.get("chattype", "")
            msgid = body.get("msgid", "")

            # 解析目标人员 ID
            target_id = comment_model(comment_text, person_name)
            person_display = person_name
            if person_name in PERSON_MAP:
                person_display = f"{person_name}"

            logger.info(
                f"📝 留言模式: from={from_name}({from_user}) → to={target_id}({person_display}) "
                f"msgid={msgid} content='{comment_text}'"
            )

            # 生成唯一留言 ID（去掉下划线，Markdown 会吞下划线）
            comment_id = f"cmt{int(time.time() * 1000)}{from_user[:8]}"

            # 主动推送留言给目标人员（附带发送者信息和引用标记）
            markdown_body = {
                "msgtype": "markdown",
                "markdown": {
                    "content": (
                        f"📨 **你有一条新留言**\n\n"
                        f"> {comment_text}\n\n"
                        f"---\n"
                        f"发送者: **{from_name}**\n\n"
                        f"> 💡 **如何回复？**\n"
                        f"> 长按本条消息 → 点击「引用」→ 输入回复内容发送\n\n"
                        f"*来自企业微信机器人的留言转发*\n"
                        f"[comment:{comment_id}]"
                    ),
                },
            }

            send_result = await self.client.send_message(target_id, markdown_body)
            logger.info(f"📤 留言推送结果: errcode={send_result.get('errcode')}, full={send_result}")

            # ================================================================
            # 保存留言映射（链式结构），支持接收方引用回复
            # ================================================================
            if send_result.get('errcode') == 0:
                self._comment_map[comment_id] = {
                    'chain': [
                        {'name': from_name, 'user': from_user,
                         'content': comment_text, 'ts': int(time.time())},
                    ],
                    'depth': 1,
                }
                logger.info(f"📌 已记录留言链: comment_id={comment_id} depth=1")

            # 回复发送者确认
            if send_result.get('errcode') == 0:
                reply_content = f"✅ 留言已发送给 **{person_display}**！\n\n> {comment_text}"
            else:
                reply_content = f"❌ 留言发送失败: {send_result.get('errmsg', '未知错误')}"

            stream_id = f"stream_{int(time.time() * 1000)}"
            await self.client.reply_stream(
                frame=frame,
                stream_id=stream_id,
                content=reply_content,
                finish=True,
            )

            # 记录日志
            self.conv_logger.log(
                direction="outgoing",
                msg_type="comment",
                content=comment_text,
                to_user=from_user,
                chattype=chattype,
                extra={
                    "target_person": person_name,
                    "target_id": target_id,
                    "send_result": send_result.get('errcode'),
                    "reply_to_msgid": msgid,
                },
            )

        except Exception as e:
            logger.error(f"留言处理失败: {e}")

    # ============================================================
    # 引用回复留言
    # ============================================================

    def _check_comment_reply(self, frame, content: str):
        """
        检测当前消息是否是对某条留言的引用回复

        检测方式：
        1. 企微「引用」: frame.body.quote 中包含的文本里搜 comment_id
        2. 文本格式: 回复cmt_xxx 或包含 [comment:xxx] 标记

        :return: dict 或 None
        """
        body = frame.get("body", {})

        # 构造搜索文本：正文 + 引用的内容
        search_text = content
        quote = body.get("quote", {})
        if quote:
            quote_text = ""
            if isinstance(quote, dict):
                # quote 内容在 quote.text.content 或 quote.markdown.content
                for key in ("text", "markdown"):
                    inner = quote.get(key, {})
                    if isinstance(inner, dict):
                        qc = inner.get("content", "")
                        if qc:
                            quote_text = qc
                            break
                if not quote_text:
                    quote_text = quote.get("content", "")
            elif isinstance(quote, str):
                quote_text = quote
            search_text = content + " " + quote_text
            logger.info(f"🔍 引用检测: quote_text_len={len(quote_text)}")

        # 在搜索文本中查找 comment_id（格式: [comment:cmt1732xxxxwoOnh5DQ]）
        match = re.search(r'\[comment:(cmt\d+[a-zA-Z0-9]+)\]', search_text)
        if match:
            comment_id = match.group(1)
            if comment_id in self._comment_map:
                logger.info(f"🔗 引用回复匹配: comment_id={comment_id}")
                return (comment_id, self._comment_map[comment_id])

        # 也尝试 msgid 匹配（兼容旧数据）
        if isinstance(quote, dict):
            quoted_msgid = quote.get("msgid", "")
            if quoted_msgid and quoted_msgid in self._comment_map:
                logger.info(f"🔗 msgid匹配: {quoted_msgid}")
                return self._comment_map[quoted_msgid]

        return None

    async def _handle_comment_reply(self, frame, old_comment_id: str, comment_info: dict, content: str):
        """
        处理链式引用回复：沿对话链路转发，最多 30 层

        :param frame: 当前消息帧
        :param old_comment_id: 被引用的旧 comment_id
        :param comment_info: 留言链信息 {'chain': [...], 'depth': N}
        :param content: 回复内容
        """
        try:
            body = frame.get("body", {})
            reply_from_info = body.get("from", {})
            reply_from_user = reply_from_info.get("userid", "")

            map2 = {
                "woOnh5DQAAivQ2jS9cTwPtSChXhgS5zg": "苏优优",
                "woOnh5DQAAtjxdEYoyvivCl9ejx0ARjg": "六花",
            }
            reply_from_name = reply_from_info.get("name", map2.get(reply_from_user, reply_from_user))

            chain = comment_info['chain']
            depth = comment_info['depth']
            last_entry = chain[-1]
            target_user = last_entry['user']
            target_name = last_entry['name']

            # 自己回自己？跳过
            if reply_from_user == target_user:
                logger.info(f"⏭️ 跳过自回复: {reply_from_name} 回复自己的消息")
                return

            # 提取纯回复文本
            reply_text = re.sub(r'\[comment:cmt\d+[a-zA-Z0-9]+\]', '', content).strip()
            reply_text = re.sub(r'^回复[：:]*\s*\S{10,}\s*', '', reply_text).strip()
            if not reply_text:
                reply_text = content.strip()

            # ================================================================
            # 检查链路深度限制
            # ================================================================
            if depth >= MAX_CHAIN_DEPTH:
                logger.warning(f"⚠️ 留言链路已达上限 depth={depth}，拒绝继续回复")
                stream_id = f"stream_{int(time.time() * 1000)}"
                await self.client.reply_stream(
                    frame=frame,
                    stream_id=stream_id,
                    content=f"⚠️ 该留言对话已达 {MAX_CHAIN_DEPTH} 条上限，无法继续回复。",
                    finish=True,
                )
                return

            # ================================================================
            # 追加到链路，生成新 comment_id
            # ================================================================
            new_chain = chain + [
                {'name': reply_from_name, 'user': reply_from_user,
                 'content': reply_text, 'ts': int(time.time())},
            ]
            new_depth = depth + 1
            new_comment_id = f"cmt{int(time.time() * 1000)}{reply_from_user[:8]}"

            self._comment_map[new_comment_id] = {
                'chain': new_chain,
                'depth': new_depth,
            }
            # 移除旧 comment_id，防止引用旧消息走回旧链路
            self._comment_map.pop(old_comment_id, None)
            logger.info(
                f"📌 留言链扩展: old={old_comment_id} → new={new_comment_id} depth={new_depth} "
                f"reply={reply_from_name} → target={target_name}"
            )

            # ================================================================
            # 构建时间线展示并转发
            # ================================================================
            timeline = self._build_chain_timeline(new_chain, new_depth)

            markdown_body = {
                "msgtype": "markdown",
                "markdown": {
                    "content": (
                        f"💬 **留言对话** ({new_depth}/{MAX_CHAIN_DEPTH})\n\n"
                        f"{timeline}\n"
                        f"---\n"
                        f"> 💡 **如何回复？**\n"
                        f"> 长按本条消息 → 点击「引用」→ 输入回复内容发送\n"
                        f"[comment:{new_comment_id}]"
                    ),
                },
            }

            send_result = await self.client.send_message(target_user, markdown_body)
            logger.info(f"↩️ 回复转发结果: errcode={send_result.get('errcode')}")

            # 确认回复给当前用户
            stream_id = f"stream_{int(time.time() * 1000)}"
            if send_result.get('errcode') == 0:
                confirm = f"✅ 回复已发送给 **{target_name}**！\n\n> {reply_text}"
            else:
                confirm = f"❌ 回复发送失败: {send_result.get('errmsg', '未知错误')}"

            await self.client.reply_stream(
                frame=frame,
                stream_id=stream_id,
                content=confirm,
                finish=True,
            )

        except Exception as e:
            logger.error(f"引用回复处理失败: {e}")

    def _build_chain_timeline(self, chain: list, depth: int) -> str:
        """
        构建留言时间线文本

        :param chain: 对话链路列表
        :param depth: 当前深度
        :return: 格式化的时间线 Markdown
        """
        lines = []
        for i, entry in enumerate(chain):
            name = entry['name']
            content = entry['content']
            # 截断过长内容
            display = content[:100] + "..." if len(content) > 100 else content
            lines.append(f"> **{name}:** {display}")
        return "\n".join(lines)

    async def _reply_welcome(self, frame, body):
        """回复欢迎语（5秒内有效）"""
        try:
            await self.client.reply_welcome(frame, body)
            logger.info("📤 欢迎语已发送")
        except Exception as e:
            logger.error(f"发送欢迎语失败: {e}")

    # ============================================================
    # HTTP 推送接口
    # ============================================================

    async def _handle_http_send(self, request: web.Request) -> web.Response:
        """接收外部 HTTP 请求，转发为企微主动推送"""
        try:
            data = await request.json()
            chatid = data.get('chatid', '')
            content = data.get('content', '')
            msgtype = data.get('msgtype', 'markdown')

            if not chatid or not content:
                return web.json_response(
                    {'errcode': -1, 'errmsg': 'chatid 和 content 不能为空'},
                    status=400,
                )

            body = {
                "chatid": chatid,
                "msgtype": msgtype,
            }

            if msgtype == 'markdown':
                body['markdown'] = {
                    'content': content,
                    'feedback': {'id': f"feedback_{int(time.time())}"},
                }
            elif msgtype == 'text':
                body['text'] = {'content': content}
            else:
                return web.json_response(
                    {'errcode': -1, 'errmsg': f'不支持的 msgtype: {msgtype}'},
                    status=400,
                )

            result = await self.client.send_message(chatid, body)
            logger.info(f"📤 HTTP推送结果: chatid={chatid} errcode={result.get('errcode')}")
            return web.json_response(result)

        except Exception as e:
            logger.error(f"HTTP推送异常: {e}")
            return web.json_response(
                {'errcode': -1, 'errmsg': str(e)},
                status=500,
            )

    # ============================================================
    # 主动推送消息
    # ============================================================

    async def send_active_message(self, chatid: str, content: str):
        """
        主动推送消息到指定会话

        ⚠️ 前提：用户必须先给机器人发过消息，之后机器人才能主动推送给该会话

        :param chatid: 会话ID（单聊填 userid，群聊填 chatid）
        :param content: Markdown 格式消息内容
        """
        body = {
            "chatid": chatid,
            "msgtype": "markdown",
            "markdown": {
                "content": content,
                "feedback": {"id": f"feedback_{int(time.time())}"},
            },
        }
        result = await self.client.send_message(chatid, body)
        logger.info(f"📤 主动推送结果: {result}")

    # ============================================================
    # 启动与停止
    # ============================================================

    async def start(self):
        """启动机器人"""
        logger.info("🚀 正在启动企业微信智能机器人...")
        await self.client.connect()
        logger.info("✅ 机器人已启动，等待消息...")

        # 启动 HTTP 推送接口
        self._http_runner = web.AppRunner(self._http_app)
        await self._http_runner.setup()
        site = web.TCPSite(self._http_runner, '127.0.0.1', 9999)
        await site.start()
        logger.info("✅ HTTP 推送接口已启动: http://127.0.0.1:9999/send")

    async def stop(self):
        """停止机器人"""
        logger.info("🛑 正在停止机器人...")
        if self._http_runner:
            await self._http_runner.cleanup()
            logger.info("✅ HTTP 服务已停止")
        self.client.disconnect()
        logger.info("✅ 机器人已停止")


# ============================================================
# 第四部分：主函数
# ============================================================

async def main():
    """主函数"""
    bot = WeWorkBot()

    try:
        await bot.start()

        # 保持主线程运行
        while True:
            await asyncio.sleep(1)

    except KeyboardInterrupt:
        logger.info("接收到停止信号")
    except Exception as e:
        logger.error(f"运行异常: {e}")
    finally:
        await bot.stop()


if __name__ == "__main__":
    print("=" * 60)
    print("  企业微信智能机器人 - Python SDK 示例")
    print("=" * 60)
    print()
    print("请先确保已在 config.py 中配置 BotID 和 Secret")
    print()
    print("支持的 SDK 事件:")
    print("  📩 message          - 所有消息")
    print("  💬 message.text     - 文本消息")
    print("  🖼️ message.image    - 图片消息")
    print("  📎 message.file     - 文件消息")
    print("  🎤 message.voice    - 语音消息")
    print("  📰 message.mixed    - 图文混排")
    print("  📢 event            - 所有事件")
    print("  👋 event.enter_chat - 进入会话")
    print("  🃏 event.template_card_event - 模板卡片点击")
    print("  👍 event.feedback_event      - 用户反馈")
    print()
    print("按 Ctrl+C 停止机器人")
    print("=" * 60)
    print()

    asyncio.run(main())
