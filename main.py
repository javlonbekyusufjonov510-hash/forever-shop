
import os
import asyncio
import logging
import httpx

from fastapi import FastAPI

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = (
    os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    or os.getenv("SUPABASE_SECRET_KEY")
)

CHANNEL_USERNAME = "FORAVER_STORE1"

app = FastAPI()


async def save_post(client, post):
    chat = post.get("chat", {})
    username = chat.get("username", "")

    if username.lower() != CHANNEL_USERNAME.lower():
        return

    message_id = post.get("message_id")
    text = post.get("text") or post.get("caption") or ""

    photos = post.get("photo", [])
    photo_file_id = photos[-1]["file_id"] if photos else None

    post_url = f"https://t.me/{CHANNEL_USERNAME}/{message_id}"

    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates"
    }

    data = {
        "channel_id": str(chat.get("id")),
        "message_id": message_id,
        "post_text": text,
        "photo_file_id": photo_file_id,
        "post_url": post_url
    }

    response = await client.post(
        f"{SUPABASE_URL}/rest/v1/shop_accounts"
        "?on_conflict=channel_id,message_id",
        headers=headers,
        json=data
    )

    response.raise_for_status()
    logger.info("Yangi kanal posti saqlandi: %s", message_id)


async def telegram_worker():
    if not all([BOT_TOKEN, SUPABASE_URL, SUPABASE_KEY]):
        logger.error("Render Environment sozlamalari to'liq emas.")
        return

    telegram_url = (
        f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
    )

    offset = None

    async with httpx.AsyncClient(timeout=40) as client:
        while True:
            try:
                params = {
                    "timeout": 30,
                    "allowed_updates": ["channel_post"]
                }

                if offset is not None:
                    params["offset"] = offset

                response = await client.get(
                    telegram_url,
                    params=params
                )
                response.raise_for_status()

                result = response.json()

                if not result.get("ok"):
                    logger.error("Telegram javobi: %s", result)
                    await asyncio.sleep(5)
                    continue

                for update in result.get("result", []):
                    offset = update["update_id"] + 1

                    post = update.get("channel_post")
                    if post:
                        try:
                            await save_post(client, post)
                        except Exception:
                            logger.exception("Postni saqlashda xato")

            except Exception:
                logger.exception("Telegram bilan aloqa xatosi")
                await asyncio.sleep(5)


@app.on_event("startup")
async def startup():
    asyncio.create_task(telegram_worker())


@app.get("/")
async def home():
    return {"status": "FOREVER SHOP bot ishlayapti"}
