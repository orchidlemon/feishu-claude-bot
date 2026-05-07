"""Claude CLI wrapper with per-chat conversation history.

Uses `claude --print` (Claude Code CLI) via shell subprocess.
shell=True is required on Windows so cmd.exe can locate claude.cmd from npm PATH.
Prompt is passed via stdin to avoid Windows shell quoting issues with shlex.quote().
"""
import logging
import os
import subprocess
import tempfile
from collections import defaultdict

import config

# Strip ANTHROPIC_API_KEY so claude uses OAuth (Pro subscription) instead of
# falling back to an invalid/missing API key.
_CLAUDE_ENV = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}

log = logging.getLogger(__name__)

_history: dict[str, list] = defaultdict(list)


def _build_prompt(history: list) -> str:
    lines = []
    if config.SYSTEM_PROMPT:
        lines.append(f"[System]: {config.SYSTEM_PROMPT}\n")
    for msg in history:
        tag = "Human" if msg["role"] == "user" else "Assistant"
        lines.append(f"{tag}: {msg['content']}")
    lines.append("Assistant:")
    return "\n".join(lines)


def _run_claude(prompt: str) -> str:
    """Run `claude --print` with prompt via stdin. Returns stripped stdout."""
    result = subprocess.run(
        "claude --print",
        input=prompt,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
        shell=True,
        env=_CLAUDE_ENV,
    )
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        log.error("claude stderr: %s", err)
        raise RuntimeError(err or f"claude exited with code {result.returncode}")
    reply = result.stdout.strip()
    if not reply:
        raise RuntimeError("claude returned empty response")
    return reply


def chat(chat_id: str, user_text: str) -> str:
    history = _history[chat_id]
    history.append({"role": "user", "content": user_text})

    max_messages = config.MAX_HISTORY_TURNS * 2
    if len(history) > max_messages:
        history[:] = history[-max_messages:]

    prompt = _build_prompt(history)
    reply = _run_claude(prompt)

    history.append({"role": "assistant", "content": reply})
    return reply


def chat_with_image(chat_id: str, image_data: bytes, caption: str = "") -> str:
    history = _history[chat_id]
    user_content = caption or "请描述这张图片"
    history.append({"role": "user", "content": f"[用户发送了一张图片] {user_content}"})

    max_messages = config.MAX_HISTORY_TURNS * 2
    if len(history) > max_messages:
        history[:] = history[-max_messages:]

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
        f.write(image_data)
        tmp_path = f.name

    try:
        lines = []
        if config.SYSTEM_PROMPT:
            lines.append(f"[System]: {config.SYSTEM_PROMPT}\n")
        for msg in history[:-1]:
            tag = "Human" if msg["role"] == "user" else "Assistant"
            lines.append(f"{tag}: {msg['content']}")
        lines.append(f"Human: @{tmp_path}\n{user_content}")
        lines.append("Assistant:")
        prompt = "\n".join(lines)

        reply = _run_claude(prompt)
    finally:
        os.unlink(tmp_path)

    history.append({"role": "assistant", "content": reply})
    return reply


def clear_history(chat_id: str) -> None:
    _history.pop(chat_id, None)
