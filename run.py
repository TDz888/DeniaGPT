import asyncio
import json
import os
import random
import time
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

import aiohttp
import discord
import psutil
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://100milionseek.top/v1")
AI_MODEL = os.getenv("AI_MODEL", "deepseek-v4.1-flash-free")
ADMIN_ID = os.getenv("ADMIN_ID")
PORT = int(os.getenv("PORT", "8080"))

if not DISCORD_TOKEN:
    raise SystemExit("DISCORD_TOKEN is required")

CONFIG_PATH = Path(__file__).parent / "config.json"
PROMPT_PATH = Path(__file__).parent / "AGENTS.md"


def load_config():
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_config(cfg):
    CONFIG_PATH.write_text(
        json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8"
    )


CONFIG = load_config()


def get_api_key():
    return CONFIG.get("api_key") or AI_API_KEY


def get_base_url():
    return CONFIG.get("base_url") or AI_BASE_URL


def get_model():
    return CONFIG.get("model") or AI_MODEL


if not get_api_key():
    raise SystemExit("AI_API_KEY is required")

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

TRIGGER_WORDS = [
    "denia",
    "bot",
    "ai",
    "bé denia",
    "denia ơi",
    "cưng",
    "bé yêu",
    "em yêu",
    "nàng",
    "cô bé",
]

REACTION_EMOJIS = ["🌸", "💕", "🎀", "✨", "🌷", "💖", "🩷", "🌺"]


def load_system_prompt():
    raw = PROMPT_PATH.read_text(encoding="utf-8")
    marker = "# 🎀 System Prompt — Denia"
    if marker in raw:
        raw = raw.split(marker, 1)[1]
    return raw.strip()


SYSTEM_PROMPT_TEMPLATE = load_system_prompt()


def build_system_prompt(current_time, memory_count):
    prompt = SYSTEM_PROMPT_TEMPLATE
    prompt = prompt.replace("{current_time}", current_time)
    prompt = prompt.replace("{memory_count}", str(memory_count))
    return prompt


memory = defaultdict(lambda: deque(maxlen=20))


class RateLimiter:
    def __init__(self, rate=2.0):
        self.rate = rate
        self.tokens = rate
        self.last = time.monotonic()
        self.lock = asyncio.Lock()

    async def acquire(self):
        async with self.lock:
            now = time.monotonic()
            elapsed = now - self.last
            self.tokens = min(self.rate, self.tokens + elapsed * self.rate)
            self.last = now
            if self.tokens < 1:
                wait = (1 - self.tokens) / self.rate
                await asyncio.sleep(wait)
                self.tokens = 0
            else:
                self.tokens -= 1


rate_limiter = RateLimiter(2.0)


async def call_ai(messages, max_retries=3):
    url = f"{get_base_url().rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {get_api_key()}",
        "Content-Type": "application/json",
    }
    payload = {"model": get_model(), "messages": messages}
    last_error = None
    for attempt in range(max_retries):
        try:
            await rate_limiter.acquire()
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=60),
                ) as resp:
                    if resp.status != 200:
                        text = await resp.text()
                        raise RuntimeError(
                            f"API error {resp.status}: {text[:200]}"
                        )
                    data = await resp.json()
                    return data["choices"][0]["message"]["content"]
        except Exception as e:
            last_error = e
            if attempt < max_retries - 1:
                await asyncio.sleep(2 ** attempt)
    raise last_error


def smart_split(text, limit=1900):
    if not text:
        return []
    chunks = []
    while len(text) > limit:
        split_at = text.rfind("\n", 0, limit)
        if split_at == -1:
            split_at = text.rfind(" ", 0, limit)
        if split_at == -1:
            split_at = limit
        chunks.append(text[:split_at].strip())
        text = text[split_at:].strip()
    if text:
        chunks.append(text)
    return chunks


intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!!", intents=intents)


def is_admin(user):
    return bool(ADMIN_ID) and str(user.id) == str(ADMIN_ID)


def should_respond(message):
    if message.author.bot:
        return False
    if isinstance(message.channel, discord.DMChannel):
        return True
    if bot.user in message.mentions:
        return True
    if message.reference and isinstance(
        message.reference.resolved, discord.Message
    ):
        if message.reference.resolved.author == bot.user:
            return True
    content_lower = message.content.lower()
    for word in TRIGGER_WORDS:
        if word in content_lower:
            return True
    return False


scheduler_state = {"morning": None, "night": None}


async def send_scheduled_dm(kind):
    if not ADMIN_ID:
        return
    try:
        admin = await bot.fetch_user(int(ADMIN_ID))
    except Exception:
        return
    if kind == "morning":
        user_prompt = (
            "Viết một tin nhắn chào buổi sáng thật dễ thương, ấm áp, "
            "tối đa 2 câu, gửi cho Anh yêu của em."
        )
    else:
        user_prompt = (
            "Viết một tin nhắn chúc ngủ ngon thật dễ thương, ấm áp, "
            "tối đa 2 câu, gửi cho Anh yêu của em."
        )
    now = datetime.now(VN_TZ).strftime("%H:%M, %d/%m/%Y")
    system_prompt = build_system_prompt(now, 0)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    try:
        reply = await call_ai(messages)
        for chunk in smart_split(reply):
            await admin.send(chunk)
    except Exception as e:
        print(f"DM failed: {e}")


@tasks.loop(seconds=30)
async def scheduler():
    now = datetime.now(VN_TZ)
    hhmm = now.strftime("%H:%M")
    today = now.strftime("%Y-%m-%d")
    if hhmm == "06:15" and scheduler_state["morning"] != today:
        scheduler_state["morning"] = today
        await send_scheduled_dm("morning")
    if hhmm == "22:00" and scheduler_state["night"] != today:
        scheduler_state["night"] = today
        await send_scheduled_dm("night")


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} commands")
    except Exception as e:
        print(f"Sync failed: {e}")
    if not scheduler.is_running():
        scheduler.start()


@bot.event
async def on_message(message):
    if message.author.bot:
        return
    if not should_respond(message):
        await bot.process_commands(message)
        return
    try:
        await message.add_reaction(random.choice(REACTION_EMOJIS))
    except Exception:
        pass
    channel_id = message.channel.id
    history = memory[channel_id]
    user_content = message.content
    if bot.user in message.mentions:
        user_content = user_content.replace(f"<@{bot.user.id}>", "").strip()
    if not user_content:
        return
    history.append({"role": "user", "content": user_content})
    now = datetime.now(VN_TZ).strftime("%H:%M, %d/%m/%Y")
    system_prompt = build_system_prompt(now, len(history))
    messages = [{"role": "system", "content": system_prompt}, *list(history)]
    try:
        async with message.channel.typing():
            reply = await call_ai(messages)
    except Exception as e:
        await message.reply(f"Em gặp lỗi rồi: {e}", mention_author=False)
        return
    history.append({"role": "assistant", "content": reply})
    for chunk in smart_split(reply):
        await message.reply(chunk, mention_author=False)
    await bot.process_commands(message)


@bot.tree.command(name="status", description="Xem trạng thái bot")
async def status_cmd(interaction):
    ping = round(bot.latency * 1000)
    cpu = psutil.cpu_percent()
    ram = psutil.virtual_memory().percent
    key_status = "OK" if get_api_key() else "Missing"
    text = (
        f"Ping: {ping}ms\n"
        f"CPU: {cpu}%\n"
        f"RAM: {ram}%\n"
        f"API Key: {key_status}"
    )
    await interaction.response.send_message(text, ephemeral=True)


@bot.tree.command(name="changeapikey", description="Đổi API key (Admin only)")
@app_commands.describe(
    api_key="API key mới",
    base_url="Base URL mới",
    model="Model mới",
)
async def changeapikey_cmd(
    interaction,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
):
    if not is_admin(interaction.user):
        await interaction.response.send_message(
            "Chỉ Admin mới dùng được lệnh này.", ephemeral=True
        )
        return
    updated = False
    if api_key:
        CONFIG["api_key"] = api_key
        updated = True
    if base_url:
        CONFIG["base_url"] = base_url
        updated = True
    if model:
        CONFIG["model"] = model
        updated = True
    if updated:
        save_config(CONFIG)
        await interaction.response.send_message(
            "Đã cập nhật cấu hình.", ephemeral=True
        )
    else:
        await interaction.response.send_message(
            "Không có gì để cập nhật.", ephemeral=True
        )


async def run_health_server():
    from aiohttp import web

    async def health(request):
        return web.json_response({"status": "ok", "service": "DeniaGPT"})

    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()


async def main():
    asyncio.create_task(run_health_server())
    await bot.start(DISCORD_TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
