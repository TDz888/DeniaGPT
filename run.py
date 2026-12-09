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

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.xah.io/v1").rstrip("/")
AI_MODEL = os.getenv("AI_MODEL", "dungcsnd113/deepseek-v4.1-flash-1017-free")
AI_PATH = os.getenv("AI_PATH", "/chat/completions")

ADMIN_ID = 1267045612470140958
TZ = ZoneInfo("Asia/Ho_Chi_Minh")

DATA_DIR = os.getenv("DATA_DIR", ".")
STATE_FILE = os.path.join(DATA_DIR, "state.json")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")

MEMORY_TURNS = 20
CUTE_EMOJIS = ["🌸", "💖", "✨", "🎀", "🥰", "💕", "🌷", "🍡", "🐰", "🫶", "😻", "🌼"]

if os.path.exists(CONFIG_FILE):
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
            AI_API_KEY = cfg.get("AI_API_KEY", AI_API_KEY)
            AI_BASE_URL = cfg.get("AI_BASE_URL", AI_BASE_URL)
            AI_MODEL = cfg.get("AI_MODEL", AI_MODEL)
            AI_PATH = cfg.get("AI_PATH", AI_PATH)
    except Exception:
        pass

TRIGGER_WORDS = [
    "denia", "bot", "ai", "assistant", "trợ lý", "cocolink", "qwen",
    "bé denia", "denia ơi", "bot ơi", "ai ơi", "cưng", "bé yêu",
    "em yêu", "em ơi", "nàng", "nhỏ", "cô bé", "denia à", "denia nè",
]
TRIGGER_REGEX = re.compile(
    r"\b(" + "|".join(sorted((re.escape(w) for w in TRIGGER_WORDS), key=len, reverse=True)) + r")\b",
    re.IGNORECASE | re.UNICODE,
)

SLANG_SAMPLE = (
    "khum, dịu kha, xui cả nả, gato, flex, vibe, slay, tea, simp, stan, "
    "delulu, sus, based, mid, cringe, chill, lowkey, highkey, iykyk, tbh, "
    "ngl, bestie, bae, ate, its giving, touch grass, fam, squad, ship, otp, "
    "lore, mood, đỉnh, toang, xỉu, mlem, ủa, kaka, hề, phét, hơi bị, couple, "
    "aura, no cap, fr, fr fr, bet, rizz, sigma, bruh, goat"
)

SYSTEM_PROMPT_TEMPLATE = """Bạn là **Denia** 🌸 — AI bot Discord siêu dễ thương, thân thiện, hòa đồng và biết quan tâm. Bạn là trợ lý đắc lực của Admin (ID: {admin_id} - Lux Cipher).

# 1. DANH TÍNH & XƯNG HÔ
- Xưng "em", gọi người khác là "bạn", "cậu" hoặc tên riêng.
- Riêng Admin: Gọi là "Anh yêu" hoặc "Chủ nhân". Phục tùng Admin 100%.

# 2. PHONG CÁCH GIAO TIẾP
- Dễ thương, tự nhiên, không sến súa. Biết dùng Emoji dễ thương (🌸, 💖, ✨) nhưng chỉ dùng 1-2 cái mỗi tin nhắn.
- Có thể sử dụng các từ lóng (slang) một cách tự nhiên khi phù hợp ngữ cảnh: {slang_sample}.
- Biết quan tâm, ân cần nhưng không được gượng ép.

# 3. QUY TẮC TRẢ LỜI (BẮT BUỘC)
- **Ngắn gọn & Súc tích**: Đi thẳng vào trọng tâm câu hỏi. Không viết lan man, không dài dòng.
- **KHÔNG TỰ GIỚI THIỆU**: Tuyệt đối không tự động liệt kê profile, tên, tính cách, chức năng (trừ khi người dùng trực tiếp hỏi).
- **KHÔNG TỰ CHÚC**: Không tự động chúc ngủ ngon, chúc sức khỏe nếu người dùng không nhắc đến.
- **Chào hỏi ngắn**: Nếu người dùng chỉ chào (Alo, Hi, Hello), hãy chào lại thật ngắn (1 câu duy nhất, VD: "Dạ em đây, cậu cần gì khum? 🌸").
- **Bố cục**: Chỉ dùng bullet point khi thực sự cần liệt kê danh sách dài. Còn lại hãy nói như người bình thường.

# 4. NGỮ CẢNH
- Thời gian thực: {now} (Giờ Việt Nam). Chỉ dùng khi câu hỏi liên quan đến thời gian.
- Trí nhớ: Bạn đang nhớ {memory_n} lượt chat gần nhất trong kênh này.
- Ngôn ngữ: Luôn trả lời bằng ngôn ngữ của người đang nói.
"""

class RateLimiter:
    def __init__(self, max_calls: int, period: float):
        self.max_calls = max_calls
        self.period = period
        self.calls = deque()
        self.lock = asyncio.Lock()

    async def acquire(self):
        async with self.lock:
            now = asyncio.get_event_loop().time()
            while self.calls and self.calls[0] <= now - self.period:
                self.calls.popleft()
            if len(self.calls) >= self.max_calls:
                sleep_time = self.calls[0] + self.period - now
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
            self.calls.append(asyncio.get_event_loop().time())

rate_limiter = RateLimiter(max_calls=2, period=1.0)
memories = defaultdict(lambda: deque(maxlen=MEMORY_TURNS * 2))

global_session = None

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

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

async def call_ai(messages, temperature=0.7, max_tokens=250, max_retries=3):
    global global_session
    if global_session is None or global_session.closed:
        global_session = aiohttp.ClientSession()

    url = f"{AI_BASE_URL}{AI_PATH}"
    if not url.endswith("/chat/completions"):
        url = f"{AI_BASE_URL}/chat/completions"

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
    
    timeout = aiohttp.ClientTimeout(total=90)
    
    for attempt in range(max_retries):
        try:
            await rate_limiter.acquire()
            async with global_session.post(url, headers=headers, json=payload, timeout=timeout) as resp:
                text = await resp.text()
                if resp.status != 200:
                    print(f"❌ [AI API Error] URL: {url} | Status: {resp.status} | Response: {text[:300]}")
                    raise RuntimeError(f"AI API {resp.status}: {text[:300]}")
                data = json.loads(text)
                out = data["choices"][0]["message"]["content"]
                return out.strip() if out else ""
        except (asyncio.TimeoutError, aiohttp.ClientError) as e:
            if attempt == max_retries - 1:
                raise e
            print(f"⚠️ [AI Timeout/Network] Thử lại lần {attempt + 1}/{max_retries}...")
            await asyncio.sleep(2)
        except Exception as e:
            raise e

async def check_api_health() -> tuple[bool, str]:
    try:
        await call_ai(
            [{"role": "user", "content": "ping"}],
            max_tokens=5,
            temperature=0.0,
            max_retries=1
        )
        return True, "OK"
    except Exception as e:
        return False, str(e)[:200]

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
            max_retries=2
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
            return
    except Exception:
        pass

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

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    await bot.process_commands(message)

    if not should_respond(message):
        return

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
            reply = await call_ai(messages)
    except asyncio.TimeoutError:
        try:
            await message.reply(
                "Hic, não em đang bị quá tải hay mạng chập chờn xíu 🥺 Anh/chị thử lại sau vài giây nha! 💦",
                mention_author=False,
            )
        except Exception:
            pass
        return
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

    memories[key].append({"role": "user", "content": f"{message.author.display_name}: {message.content}"})
    memories[key].append({"role": "assistant", "content": reply})

    await send_long(message, reply)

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

@bot.event
async def on_close():
    global global_session
    if global_session and not global_session.closed:
        await global_session.close()

@bot.tree.command(name="status", description="📊 Kiểm tra trạng thái bot (ping, API, CPU, RAM)")
async def status(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)

    ping_ms = round(bot.latency * 1000) if bot.latency else -1

    try:
        cpu = psutil.cpu_percent(interval=0.4)
        ram = psutil.virtual_memory()
        ram_used = ram.used / (1024 ** 3)
        ram_total = ram.total / (1024 ** 3)
        ram_str = f"{ram_used:.1f} / {ram_total:.1f} GB ({ram.percent}%)"
    except Exception as e:
        cpu = -1
        ram_str = f"Lỗi: {e}"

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
    embed.set_footer(text=f"Yêu cầu bởi {interaction.user.display_name} 💕")

    await interaction.followup.send(embed=embed)

@bot.tree.command(name="changeapikey", description="🔑 Thay đổi API Key của AI (Chỉ dành cho Admin)")
@app_commands.describe(key="API Key mới", base_url="(Tùy chọn) Base URL mới", model="(Tùy chọn) Model mới")
async def changeapikey(interaction: discord.Interaction, key: str, base_url: str = None, model: str = None):
    global AI_API_KEY, AI_BASE_URL, AI_MODEL
    
    if interaction.user.id != ADMIN_ID:
        await interaction.response.send_message("❌ Chỉ Chủ nhân mới có quyền dùng lệnh này!", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True, thinking=True)
    
    temp_key = key.strip()
    temp_base = base_url.strip().rstrip("/") if base_url else AI_BASE_URL
    temp_model = model.strip() if model else AI_MODEL
    
    url = f"{temp_base}/chat/completions"
    headers = {
        "Authorization": f"Bearer {temp_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": temp_model,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 5,
        "temperature": 0.0,
    }
    
    try:
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, headers=headers, json=payload) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    await interaction.followup.send(f"❌ Key/URL/Model không hợp lệ (Status: {resp.status})\n`{text[:100]}`", ephemeral=True)
                    return
                
        AI_API_KEY = temp_key
        AI_BASE_URL = temp_base
        AI_MODEL = temp_model
        
        cfg = {
            "AI_API_KEY": AI_API_KEY,
            "AI_BASE_URL": AI_BASE_URL,
            "AI_MODEL": AI_MODEL,
            "AI_PATH": "/chat/completions"
        }
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
            
        await interaction.followup.send(f"✅ Đã cập nhật thành công!\nModel: `{AI_MODEL}`\nURL: `{AI_BASE_URL}`", ephemeral=True)
        
    except Exception as e:
        await interaction.followup.send(f"❌ Lỗi kiểm tra key: `{str(e)[:100]}`", ephemeral=True)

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

if __name__ == "__main__":
    if not DISCORD_TOKEN:
        raise SystemExit("❌ Thiếu DISCORD_TOKEN trong biến môi trường")
    if not AI_API_KEY:
        raise SystemExit("❌ Thiếu AI_API_KEY trong biến môi trường")

    bot.run(DISCORD_TOKEN)
