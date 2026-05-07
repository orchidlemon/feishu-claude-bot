import os
from dotenv import load_dotenv

load_dotenv()

FEISHU_APP_ID = os.environ["FEISHU_APP_ID"]
FEISHU_APP_SECRET = os.environ["FEISHU_APP_SECRET"]

SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "You are a helpful assistant integrated into Feishu. "
    "Answer concisely and clearly. Respond in the same language the user uses.",
)
MAX_HISTORY_TURNS = int(os.getenv("MAX_HISTORY_TURNS", "20"))
