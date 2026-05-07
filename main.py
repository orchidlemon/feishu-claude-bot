"""Feishu <-> Claude bot via WebSocket long connection.

No public URL or tunneling required. The process connects outbound to Feishu's
servers and receives events through that persistent connection.
"""
import json
import logging
import time

import lark_oapi as lark
from lark_oapi.api.im.v1 import (
    GetMessageResourceRequest,
    P2ImMessageReceiveV1,
    ReplyMessageRequest,
    ReplyMessageRequestBody,
)

import claude_api
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# Feishu API client (for sending messages)
_api_client = (
    lark.Client.builder()
    .app_id(config.FEISHU_APP_ID)
    .app_secret(config.FEISHU_APP_SECRET)
    .build()
)

# Deduplicate retried events
_processed: set[str] = set()


def _reply(message_id: str, text: str) -> None:
    req = (
        ReplyMessageRequest.builder()
        .message_id(message_id)
        .request_body(
            ReplyMessageRequestBody.builder()
            .content(json.dumps({"text": text}))
            .msg_type("text")
            .build()
        )
        .build()
    )
    resp = _api_client.im.v1.message.reply(req)
    if not resp.success():
        log.error("Reply failed: %s %s", resp.code, resp.msg)


def _download_image(message_id: str, image_key: str) -> bytes:
    req = (
        GetMessageResourceRequest.builder()
        .message_id(message_id)
        .file_key(image_key)
        .type("image")
        .build()
    )
    resp = _api_client.im.v1.message_resource.get(req)
    if not resp.success():
        raise RuntimeError(f"图片下载失败: {resp.code} {resp.msg}")
    return resp.raw.content


def _on_message(data: P2ImMessageReceiveV1) -> None:
    message = data.event.message
    message_id: str = message.message_id
    chat_id: str = message.chat_id

    if message_id in _processed:
        return
    _processed.add(message_id)
    if len(_processed) > 5000:
        _processed.clear()

    # 跳过 30 秒前的消息，防止重启后飞书重放历史消息
    try:
        age_s = (time.time() * 1000 - int(message.create_time)) / 1000
        if age_s > 30:
            log.info("跳过过期消息 %s（消息时间距今 %.1f 秒）", message_id, age_s)
            return
    except Exception:
        pass

    if message.message_type == "text":
        try:
            user_text: str = json.loads(message.content).get("text", "").strip()
        except Exception:
            return
        if not user_text:
            return
        if user_text.lower() in ("/clear", "/reset", "清空记忆"):
            claude_api.clear_history(chat_id)
            _reply(message_id, "✅ 对话记录已清空，开始新的对话。")
            return
        log.info("[%s] 用户: %s", chat_id, user_text[:80])
        try:
            reply = claude_api.chat(chat_id, user_text)
        except Exception as exc:
            log.exception("Claude 调用失败: %s", exc)
            _reply(message_id, f"⚠️ Claude 调用失败：{exc}")
            return
        log.info("[%s] Claude: %s", chat_id, reply[:80])
        _reply(message_id, reply)

    elif message.message_type == "image":
        try:
            image_key: str = json.loads(message.content).get("image_key", "")
        except Exception:
            return
        if not image_key:
            return
        log.info("[%s] 用户发送图片: %s", chat_id, image_key)
        try:
            image_data = _download_image(message_id, image_key)
            reply = claude_api.chat_with_image(chat_id, image_data)
        except Exception as exc:
            log.exception("图片处理失败: %s", exc)
            _reply(message_id, f"⚠️ 图片处理失败：{exc}")
            return
        log.info("[%s] Claude: %s", chat_id, reply[:80])
        _reply(message_id, reply)

    elif message.message_type == "post":
        # 富文本：图片+文字同时发送时飞书使用此类型
        try:
            post = json.loads(message.content)
            text_parts: list[str] = []
            image_keys: list[str] = []
            for paragraph in post.get("content", []):
                for block in paragraph:
                    tag = block.get("tag", "")
                    if tag == "text":
                        text_parts.append(block.get("text", ""))
                    elif tag == "img":
                        image_keys.append(block.get("image_key", ""))
        except Exception:
            return

        user_text = "".join(text_parts).strip()
        log.info("[%s] 用户 post: 文字=%r 图片数=%d", chat_id, user_text[:80], len(image_keys))

        try:
            if image_keys:
                image_data = _download_image(message_id, image_keys[0])
                reply = claude_api.chat_with_image(chat_id, image_data, user_text)
            elif user_text:
                reply = claude_api.chat(chat_id, user_text)
            else:
                return
        except Exception as exc:
            log.exception("post 消息处理失败: %s", exc)
            _reply(message_id, f"⚠️ 处理失败：{exc}")
            return
        log.info("[%s] Claude: %s", chat_id, reply[:80])
        _reply(message_id, reply)


def main():
    handler = (
        lark.EventDispatcherHandler.builder("", "")
        .register_p2_im_message_receive_v1(_on_message)
        .build()
    )

    ws_client = lark.ws.Client(
        config.FEISHU_APP_ID,
        config.FEISHU_APP_SECRET,
        event_handler=handler,
        log_level=lark.LogLevel.INFO,
    )

    log.info("飞书长连接启动中，按 Ctrl+C 退出...")
    ws_client.start()


if __name__ == "__main__":
    main()
