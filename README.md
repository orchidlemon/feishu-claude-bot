# 飞书 Claude 机器人

通过飞书 WebSocket 长连接与 Claude Code CLI 对接的聊天机器人。无需公网 IP 或内网穿透，进程主动向飞书服务器建立出站连接。

## 功能

- 文字对话，支持多轮上下文
- 发送图片，Claude 自动描述/分析
- 图片 + 文字同时发送（飞书富文本消息）
- 每个会话独立维护对话历史
- 发送 `/clear`、`/reset` 或 `清空记忆` 清除当前会话历史

## 依赖

- Python 3.10+
- [Claude Code CLI](https://claude.ai/code) 已安装并完成登录（`claude` 命令可用）
- 飞书自建应用，已开启**长连接**接收事件

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置飞书应用

在[飞书开发者后台](https://open.feishu.cn/)创建自建应用：

1. **权限管理** 中开启以下权限：

   | 权限 | 说明 | 是否必须 |
   |---|---|---|
   | `im:message` | 读取与发送单聊、群组消息（同时覆盖图片资源下载） | 必须 |
   | `im:message:send_as_bot` | 以应用身份回复消息 | 必须 |
   | `im:message.p2p_msg:readonly` | 接收用户发给机器人的私聊消息 | 必须 |
   | `im:message.group_at_msg:readonly` | 接收群内 @ 机器人的消息 | 群聊时必须 |
   | `im:message.group_msg:readonly` | 接收群内所有消息（不限于 @） | 可选，敏感权限 |

2. **事件订阅** → 选择「使用长连接接收事件」→ 添加事件 `接收消息 im.message.receive_v1`

3. 在**凭证与基础信息**中获取 `App ID` 和 `App Secret`

### 3. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`：

```env
FEISHU_APP_ID=cli_xxxxxxxxxxxxxxxx
FEISHU_APP_SECRET=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# 可选：自定义系统提示词
SYSTEM_PROMPT=You are a helpful assistant integrated into Feishu. Answer concisely and clearly. Respond in the same language the user uses.

# 可选：每个会话保留的最大对话轮数（默认 20）
MAX_HISTORY_TURNS=20
```

### 4. 启动

```bash
python main.py
```

控制台输出 `飞书长连接启动中` 即表示运行成功。

## 文件结构

```
├── main.py          # 飞书 WebSocket 事件接收与消息分发
├── claude_api.py    # Claude CLI 调用，维护对话历史
├── config.py        # 读取环境变量
├── requirements.txt
└── .env.example
```

## 注意事项

- 对话历史仅保存在内存中，重启后清空
- 多图消息只处理第一张图片
- Claude Code CLI 需保持 OAuth 登录有效，程序自动屏蔽 `ANTHROPIC_API_KEY` 环境变量以避免干扰
