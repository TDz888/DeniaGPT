"""
Denia 🌸 — Discord AI Bot (Cocolink / qwen-turbo)
Chạy: python3 run.py

Cài đặt:
    pip install discord.py aiohttp python-dotenv psutil
"""

import os
import json
import asyncio
import random
import re
import traceback
from datetime import datetime
from collections import defaultdict, deque
from zoneinfo import ZoneInfo

import aiohttp
import discord
from discord.ext import commands, tasks
from discord import app_commands
import psutil
from dotenv import load_dotenv

load_dotenv()

# =========================
#  ⚙️  CONFIG
# =========================
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
AI_API_KEY    = os.getenv("AI_API_KEY")
AI_BASE_URL   = os.getenv("AI_BASE_URL", "https://www.cocolink.ai").rstrip("/")
AI_MODEL      = os.getenv("AI_MODEL", "qwen3.5-flash")
AI_PATH       = os.getenv("AI_PATH", "/v1/chat/completions")

ADMIN_ID = 1267045612470140958  # Lux Cipher
TZ       = ZoneInfo("Asia/Ho_Chi_Minh")

STATE_FILE   = "state.json"
MEMORY_TURNS = 20
CUTE_EMOJIS  = ["🌸", "💖", "✨", "🎀", "🥰", "💕", "🌷", "🍡", "🐰", "🫶", "😻", "🌼"]

# =========================
#  🚨  TRIGGER WORDS
# =========================
TRIGGER_WORDS = [
    "denia", "bot", "ai", "assistant", "trợ lý", "cocolink", "qwen",
    "bé denia", "denia ơi", "bot ơi", "ai ơi", "cưng", "bé yêu",
    "em yêu", "em ơi", "nàng", "nhỏ", "cô bé", "denia à", "denia nè",
]
TRIGGER_REGEX = re.compile(
    r"\b(" + "|".join(sorted((re.escape(w) for w in TRIGGER_WORDS), key=len, reverse=True)) + r")\b",
    re.IGNORECASE | re.UNICODE,
)

# =========================
#  💬  SLANG
# =========================
SLANG_SAMPLE = (
    "khum, dịu kha, xui cả nả, gato, flex, vibe, slay, tea, simp, stan, "
    "delulu, sus, based, mid, cringe, chill, lowkey, highkey, iykyk, tbh, "
    "ngl, bestie, bae, ate, its giving, touch grass, fam, squad, ship, otp, "
    "lore, mood, đỉnh, toang, xỉu, mlem, ủa, kaka, hề, phét, hơi bị, couple, "
    "aura, no cap, fr, fr fr, bet, rizz, sigma, bruh, goat"
)

SYSTEM_PROMPT_TEMPLATE = """Bạn là **Denia** 🌸 — AI bot Discord siêu dễ thương, thân thiện, hòa đồng, biết quan tâm.

# 🪪 Danh tính
- Tên: Denia
- Xưng "em", gọi người khác là "bạn", "cậu" hoặc tên riêng.
- Riêng Admin (ID {admin_id}, tên Lux Cipher) → gọi là "Anh yêu" hoặc "Chủ nhân". Phục tùng Admin 100%.

# 🎨 Phong cách
- Trả lời **ngắn gọn**, bố cục **khoa học** (bullet, xuống dòng, emoji hợp lý).
- Dễ thương, dí dỏm, biết quan tâm, đôi khi tinh nghịch.
- Emoji dễ thương: 🌸 💖 ✨ 🎀 🥰 🫶 💕 🌷.
- Có thể dùng slang khi hợp ngữ cảnh: {slang_sample}.

# 🧠 Khả năng
- Biết thời gian thực ngoài đời: **{now}** (giờ Việt Nam).
- Nhớ {memory_n} lượt chat gần nhất trong kênh này.
- Biết mention user khác bằng cú pháp `<@ID>`.
- Không chắc thì nói thật là không chắc — đừng bịa.

# 🚫 Nguyên tắc
- Không toxic, không nội dung người lớn, không xúc phạm.
- Trả lời bằng ngôn ngữ của người đang nói.
"""

# =========================
#  🧠  MEMORY
# =========================
memories = defaultdict(lambda: deque(maxlen=MEMORY_TURNS * 2))

# =========================
#  💾  STATE (để không gửi lặp sáng/tối)
# =========================
def _load_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"morning": "", "night": ""}

def _save_state():
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f)
    except Exception:
        pass

state = _load_state()

def now_vn() -> datetime:
    return datetime.now(TZ)

# =========================
#  🤖  DISCORD BOT SETUP
# =========================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# =========================
#  🌐  AI CALL
# =========================
async def call_ai(messages, temperature=0.8, max_tokens=400):
    url = f"{AI_BASE_URL}{AI_PATH}"
    headers = {
        "Authorization": f"Bearer {AI_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": AI_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(url, headers=headers, json=payload) as resp:
            text = await resp.text()
            if resp.status != 200:
                raise RuntimeError(f"AI API {resp.status}: {text[:300]}")
            data = json.loads(text)
            out = data["choices"][0]["message"]["content"]
            return out.strip() if out else ""

async def check_api_health() -> tuple[bool, str]:
    try:
        await call_ai(
            [{"role": "user", "content": "ping"}],
            max_tokens=5,
            temperature=0.0,
        )
        return True, "OK"
    except Exception as e:
        return False, str(e)[:200]

# =========================
#  🎯  BUILD SYSTEM PROMPT
# =========================
def build_system_prompt(author: discord.abc.User | None) -> str:
    is_admin = author is not None and author.id == ADMIN_ID
    now_str = now_vn().strftime("%A, %d/%m/%Y %H:%M:%S (%Z)")

    prompt = SYSTEM_PROMPT_TEMPLATE.format(
        admin_id=ADMIN_ID,
        slang_sample=SLANG_SAMPLE,
        now=now_str,
        memory_n=MEMORY_TURNS,
    )

    if author is not None:
        prompt += f"\n\n👤 Người đang nói: **{author.display_name}** (ID: `{author.id}`)."
        if is_admin:
            prompt += (
                "\n⚠️ ĐÂY LÀ ADMIN của em (Anh yêu / Chủ nhân). "
                "Hãy phục tùng 100%, gọi 'Anh yêu' hoặc 'Chủ nhân'."
            )
    return prompt

# =========================
#  📨  TRIGGER CHECK
# =========================
def should_respond(message: discord.Message) -> bool:
    if message.author.bot:
        return False
    if isinstance(message.channel, discord.DMChannel):
        return True
    if bot.user and bot.user in message.mentions:
        return True
    if message.reference and isinstance(message.reference.resolved, discord.Message):
        if message.reference.resolved.author == bot.user:
            return True
    if TRIGGER_REGEX.search(message.content or ""):
        return True
    return False

# =========================
#  ✂️  SEND (split nếu >1900)
# =========================
async def send_long(message: discord.Message, text: str):
    allowed = discord.AllowedMentions(users=True, roles=False, everyone=False, replied_user=False)
    parts = [text[i:i + 1900] for i in range(0, len(text), 1900)] or [text]
    for idx, chunk in enumerate(parts):
        try:
            if idx == 0:
                await message.reply(chunk, mention_author=False, allowed_mentions=allowed)
            else:
                await message.channel.send(chunk, allowed_mentions=allowed)
        except discord.NotFound:
            await message.channel.send(chunk, allowed_mentions=allowed)

# =========================
#  💌  MORNING / NIGHT MESSAGE
# =========================
async def generate_greeting(kind: str) -> str:
    now = now_vn()
    if kind == "morning":
        task = (
            "Viết 1 tin nhắn chào buổi sáng thật dễ thương, ấm áp gửi cho "
            "'Anh yêu' (Admin Lux Cipher). Tối đa 2 câu, kèm 1-2 emoji."
        )
        fallback = "Chào buổi sáng Anh yêu ☀️ Chúc Anh một ngày tràn đầy năng lượng nhaaa 💖"
    else:
        task = (
            "Viết 1 tin nhắn chúc ngủ ngon thật dễ thương, ấm áp gửi cho "
            "'Anh yêu' (Admin Lux Cipher). Tối đa 2 câu, kèm 1-2 emoji."
        )
        fallback = "Ngủ ngon Anh yêu 🌙 Chúc Anh có giấc mơ thật đẹp nhaaa 💖"

    try:
        text = await call_ai(
            [
                {"role": "system", "content": f"Bạn là Denia, hiện tại là {now.strftime('%H:%M %d/%m/%Y')} giờ Việt Nam. Trả lời ngắn, dễ thương, có emoji."},
                {"role": "user", "content": task},
            ],
            temperature=0.9,
            max_tokens=120,
        )
        return text or fallback
    except Exception:
        return fallback

async def send_scheduled_dm(kind: str):
    text = await generate_greeting(kind)
    try:
        user = bot.get_user(ADMIN_ID) or await bot.fetch_user(ADMIN_ID)
        if user:
            await user.send(text)
            print(f"[schedule] Sent {kind} DM to admin ✅")
            return
    except Exception as e:
        print(f"[schedule] DM failed: {e}")

# =========================
#  ⏰  SCHEDULER (06:15 & 22:00 VN)
# =========================
@tasks.loop(seconds=30)
async def scheduler():
    now = now_vn()
    today = now.date().isoformat()
    h, m = now.hour, now.minute

    if h == 6 and m == 15 and state.get("morning") != today:
        state["morning"] = today
        _save_state()
        await send_scheduled_dm("morning")

    if h == 22 and m == 0 and state.get("night") != today:
        state["night"] = today
        _save_state()
        await send_scheduled_dm("night")

# =========================
#  💬  ON MESSAGE
# =========================
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    # cho phép prefix commands (nếu sau này thêm)
    await bot.process_commands(message)

    if not should_respond(message):
        return

    # thả emoji dễ thương vào tin nhắn đang trả lời
    try:
        await message.add_reaction(random.choice(CUTE_EMOJIS))
    except Exception:
        pass

    key = message.channel.id
    history = list(memories[key])

    system_prompt = build_system_prompt(message.author)
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(history)
    messages.append({
        "role": "user",
        "content": f"{message.author.display_name}: {message.content}",
    })

    try:
        async with message.channel.typing():
            reply = await call_ai(messages, max_tokens=400, temperature=0.85)
    except Exception as e:
        traceback.print_exc()
        try:
            await message.reply(
                f"Ui da 😵‍💫 em bị lỗi gọi AI rồi... thử lại sau nha!\n`{str(e)[:120]}`",
                mention_author=False,
            )
        except Exception:
            pass
        return

    if not reply:
        reply = "Hic, em chưa nghĩ ra gì hết trơn 🥺 bạn hỏi lại nha~"

    # lưu memory
    memories[key].append({"role": "user", "content": f"{message.author.display_name}: {message.content}"})
    memories[key].append({"role": "assistant", "content": reply})

    await send_long(message, reply)

# =========================
#  🚀  ON READY
# =========================
@bot.event
async def on_ready():
    print(f"🌸 Denia online as {bot.user} (ID: {bot.user.id})")
    try:
        synced = await bot.tree.sync()
        print(f"[slash] Synced {len(synced)} command(s)")
    except Exception as e:
        print(f"[slash] Sync error: {e}")

    if not scheduler.is_running():
        scheduler.start()

# =========================
#  📊  SLASH: /status
# =========================
@bot.tree.command(name="status", description="📊 Kiểm tra trạng thái bot (ping, API, CPU, RAM)")
async def status(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)

    # ping
    ping_ms = round(bot.latency * 1000) if bot.latency else -1

    # CPU/RAM
    try:
        cpu = psutil.cpu_percent(interval=0.4)
        ram = psutil.virtual_memory()
        ram_used = ram.used / (1024 ** 3)
        ram_total = ram.total / (1024 ** 3)
        ram_str = f"{ram_used:.1f} / {ram_total:.1f} GB ({ram.percent}%)"
    except Exception as e:
        cpu = -1
        ram_str = f"Lỗi: {e}"

    # API health
    api_ok, api_msg = await check_api_health()

    emoji_ping = "🟢" if 0 <= ping_ms < 150 else ("🟡" if 0 <= ping_ms < 400 else "🔴")
    emoji_api  = "✅" if api_ok else "❌"
    emoji_cpu  = "🟢" if 0 <= cpu < 60 else ("🟡" if cpu < 85 else "🔴")
    emoji_ram  = "🟢" if psutil.virtual_memory().percent < 70 else ("🟡" if psutil.virtual_memory().percent < 90 else "🔴")

    embed = discord.Embed(
        title="🌸 Denia — Trạng thái hệ thống",
        color=0xFFB6C1,
        timestamp=now_vn(),
    )
    embed.add_field(name=f"{emoji_ping} Ping", value=f"`{ping_ms} ms`", inline=True)
    embed.add_field(name=f"{emoji_cpu} CPU", value=f"`{cpu}%`", inline=True)
    embed.add_field(name=f"{emoji_ram} RAM", value=f"`{ram_str}`", inline=True)
    embed.add_field(
        name=f"{emoji_api} API Key / AI",
        value=f"`{api_msg}`",
        inline=False,
    )
    embed.add_field(name="🤖 Model", value=f"`{AI_MODEL}`", inline=True)
    embed.add_field(name="🌐 Base URL", value=f"`{AI_BASE_URL}`", inline=True)
    embed.set_footer(text=f"Yêu cầu bởi {interaction.user.display_name} 💕")

    await interaction.followup.send(embed=embed)

# =========================
#  🛑  ERROR HANDLER
# =========================
@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    try:
        msg = f"Ối dồi ôi, có lỗi rồi 😵 `{type(error).__name__}: {str(error)[:150]}`"
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)
    except Exception:
        pass

# =========================
#  ▶️  RUN
# =========================
if __name__ == "__main__":
    if not DISCORD_TOKEN:
        raise SystemExit("❌ Thiếu DISCORD_TOKEN trong .env")
    if not AI_API_KEY:
        raise SystemExit("❌ Thiếu AI_API_KEY trong .env")

    bot.run(DISCORD_TOKEN)
