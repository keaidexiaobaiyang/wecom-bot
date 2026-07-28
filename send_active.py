"""
企业微信智能机器人 - 主动推送消息示例

用于定时提醒、告警推送、异步通知等场景。

⚠️ 前提条件：
1. robot_demo.py 必须正在运行（它同时提供 HTTP 推送接口）
2. 用户必须先给机器人发过消息，之后机器人才能主动推送给该会话

运行方式：
    python send_active.py
"""

import requests

# HTTP 推送接口地址（与 robot_demo.py 中一致）
PUSH_API_URL = "http://127.0.0.1:9999/send"


def send_message(chatid: str, content: str, msgtype: str = "markdown"):
    """
    通过 HTTP 接口向指定会话推送消息

    :param chatid: 会话ID（单聊填 userid，群聊填 chatid）
    :param content: 消息内容（支持 Markdown 格式）
    :param msgtype: 消息类型，默认 markdown
    :return: 推送结果
    """
    data = {
        "chatid": chatid,
        "content": content,
        "msgtype": msgtype,
    }

    try:
        resp = requests.post(PUSH_API_URL, json=data, timeout=10)
        result = resp.json()
        print(f"📤 推送结果: errcode={result.get('errcode')}, errmsg={result.get('errmsg')}")
        return result
    except requests.exceptions.ConnectionError:
        print("❌ 无法连接到 robot_demo.py，请确保机器人正在运行！")
        return {"errcode": -1, "errmsg": "连接失败，robot_demo.py 未运行"}
    except Exception as e:
        print(f"❌ 推送失败: {e}")
        return {"errcode": -1, "errmsg": str(e)}


if __name__ == "__main__":
    chatid = input("请输入目标 userid (单聊) 或 chatid (群聊): ").strip()
    if not chatid:
        chatid = 'woOnh5DQAAivQ2jS9cTwPtSChXhgS5zg'
        print(f"使用默认 chatid: {chatid}")

    root_user_content = input("请输入要发送的消息内容: ").strip()
    if not root_user_content:
        print("❌ 消息内容不能为空")
        exit(1)

    content = (
        f"已切换为留言模式，这是一条留言哦～。\n\n"
        f"六花向你留言：\n\n{root_user_content}"
    )

    send_message(chatid, content)

