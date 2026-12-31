# 🎀 DeniaGPT — Kiến trúc & Luồng hoạt động

> Tài liệu này mô tả cách bot hoạt động từ lúc khởi động đến lúc tắt: vòng đời, luồng xử lý tin nhắn, agent loop, hai tool `search` và `execute_shell`, slash commands, scheduler.

---

## 1. Tổng quan kiến trúc

```
┌─────────────────────────────────────────────────────────────────┐
│                       DeniaGPT (Rust)                            │
│                                                                  │
│  ┌───────────────┐   ┌───────────────┐   ┌──────────────────┐  │
│  │   Discord     │◀──│  poise 0.7.x  │──▶│  AI Client       │  │
│  │   Gateway     │   │  (serenity)   │   │  (reqwest)       │  │
│  └───────────────┘   └───────┬───────┘   │  + Agent Loop    │  │
│                              │           └────────┬─────────┘  │
│                              ▼                    │             │
│                      ┌───────────────┐            ▼             │
│                      │  Trigger      │   ┌──────────────────┐  │
│                      │  (regex)      │   │  Tool Registry   │  │
│                      └───────────────┘   │  ┌────────────┐  │  │
│                                          │  │ search     │  │  │
│                      ┌───────────────┐   │  │ (Tavily)   │  │  │
│                      │  Memory       │   │  ├────────────┤  │  │
│                      │  (Mutex<Map>) │   │  │ shell      │  │  │
│                      └───────────────┘   │  │ (Admin)    │  │  │
│                                          │  └────────────┘  │  │
│  ┌───────────────┐   ┌───────────────┐   └──────────────────┘  │
│  │  Scheduler    │   │  Slash Cmd    │   ┌──────────────────┐  │
│  │  (cron VN)    │   │  /status etc  │   │  Config (RwLock) │  │
│  └───────────────┘   └───────────────┘   └──────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. Vòng đời bot

### 2.1 Khởi động

```
main()
  ├─▶ init tracing (RUST_LOG env)
  ├─▶ dotenvy::dotenv().ok()         # load .env nếu có
  ├─▶ Config::load()
  │     ├─ đọc env
  │     ├─ đọc config.json nếu tồn tại (overwrite env)
  │     └─ validate: DISCORD_TOKEN + AI_API_KEY bắt buộc → thiếu thì exit(1)
  ├─▶ State::load()  →  state.json nếu có
  ├─▶ build prompt template
  ├─▶ Tạo ToolRegistry
  │     ├─ search (nếu TAVILY_API_KEY có)
  │     └─ execute_shell (luôn đăng ký, Admin check runtime)
  ├─▶ Khởi động scheduler (tokio-cron-scheduler)
  │     ├─ 06:15 Asia/Ho_Chi_Minh → DM "morning"
  │     └─ 22:00 Asia/Ho_Chi_Minh → DM "night"
  └─▶ poise::Framework::start()
        ├─ on_ready → log + register slash commands
        └─ gateway event loop
```

### 2.2 Tắt

```
SIGTERM / SIGINT
  ├─▶ cancel scheduler tasks
  ├─▶ drop reqwest Client (connection pool tự dọn)
  └─▶ exit 0
```

> ⚠️ **Railway filesystem là ephemeral**. `config.json` mất sau redeploy → `/changeapikey` phải chạy lại. **Restart = reset** (đã chốt).

---

## 3. Luồng xử lý tin nhắn

### 3.1 Quyết định có trả lời không

```
MESSAGE_CREATE (Discord Gateway)
  │
  ▼
poise event_handler
  │
  ├─ author.bot?              ──yes──▶ bỏ qua
  ├─ DM channel?              ──yes──▶ PROCESS
  ├─ bot bị mention?          ──yes──▶ PROCESS
  ├─ reply vào tin của bot?   ──yes──▶ PROCESS
  ├─ trigger regex khớp?      ──yes──▶ PROCESS
  └─ không khớp ────────────▶ bỏ qua (trừ slash command)
```

**Trigger regex** (compile 1 lần bằng `LazyLock<Regex>`):

```
\b(denia|bot|ai|assistant|trợ\ lý|cocolink|qwen|bé\ denia|
denia\ ơi|bot\ ơi|ai\ ơi|cưng|bé\ yêu|em\ yêu|em\ ơi|nàng|
nhỏ|cô\ bé|denia\ à|denia\ nè)\b
```

- Case-insensitive, Unicode
- Word boundary `\b` để không match nhầm

### 3.2 Xử lý

```
PROCESS(message)
  ├─▶ add_reaction(random emoji)  [fire-and-forget]
  ├─▶ strip <@bot_id> khỏi content
  ├─▶ content rỗng → return
  ├─▶ memory.append(channel, "user", content)
  ├─▶ messages = [system_prompt, ...memory_snapshot]
  └─▶ entering agent_loop()
```

### 3.3 Reply behavior — QUAN TRỌNG

**Mọi reply phải dùng Discord reply reference** — tức là reply vào đúng tin nhắn đã trigger bot, không phải gửi tin mới vào channel.

- **Single chunk**: `message.reply(chunk)` — tương đương `CreateMessage::new().reference_message(&trigger_msg)`
- **Multi chunk** (khi `smart_split` tách thành nhiều đoạn): **mỗi chunk vẫn reply vào cùng trigger message**, không phải reply vào chunk trước
- Slash command (`/status`, `/changeapikey`, `/clearmemory`): reply bình thường (ephemeral), không áp dụng rule này
- Scheduled DM (chào/ngủ ngon): gửi DM trực tiếp, không có trigger message

**Serenity API**:
```rust
// Đúng — reply vào trigger message
ctx.say(chunk)  // poise::Context::say dùng reference nếu có
// hoặc
trigger_msg.reply(&ctx.http, CreateMessage::new().content(chunk)).await

// Sai — gửi tin mới không reference
channel_id.say(&ctx.http, chunk).await
```

---

## 4. Agent Loop

```
agent_loop(messages):
  turn = 0
  while turn < MAX_TURNS (10):
    ├─▶ POST /chat/completions
    │     payload = { model, messages, tools: [search, shell] }
    ├─▶ if finish_reason == "stop" → RETURN content
    ├─▶ else (tool_calls present):
    │     ├─▶ append assistant message (có tool_calls) vào messages  ← BẮT BUỘC
    │     ├─▶ for each tool_call:
    │     │     ├─▶ parse arguments JSON
    │     │     ├─▶ dispatch: search::execute | shell::execute
    │     │     ├─▶ get ToolResult { ok, output }
    │     │     └─▶ append message { role: "tool", tool_call_id, content: output }
    │     └─▶ turn += 1
  └─▶ vượt MAX_TURNS → trả "em chưa kịp hoàn thành, bạn thử lại nha"
```

**Thứ tự message bắt buộc**:
1. `assistant` message có `tool_calls` **trước**
2. Các `tool` message **sau**, mỗi cái có `tool_call_id` khớp
3. Sai thứ tự → API 400

---

## 5. Tool `search` (Tavily)

### Schema

```json
{
  "name": "search",
  "description": "Search the web using Tavily. Use when you need current information.",
  "parameters": {
    "type": "object",
    "properties": {
      "query": { "type": "string" }
    },
    "required": ["query"]
  }
}
```

Chỉ 1 tham số `query` — các tham số khác cố định trong code.

### Thực thi

```
search::execute(query):
  ├─▶ validate: rỗng? → Err; >400 chars? → truncate
  ├─▶ POST https://api.tavily.com/search
  │     Authorization: Bearer {TAVILY_API_KEY}
  │     body: {
  │       "query": query,
  │       "search_depth": "basic",
  │       "topic": "general",
  │       "max_results": 5,
  │       "include_answer": true,
  │       "include_raw_content": false
  │     }
  │     timeout: 20s
  ├─▶ 200 → parse TavilyResponse
  ├─▶ 429 → Err "đang bị giới hạn, thử lại sau"
  ├─▶ 5xx → retry 1 lần sau 2s
  ├─▶ format:
  │     Answer: {answer or "(không có)"}
  │     Sources:
  │     [1] {title} — {url}
  │         {content[..600]}...
  └─▶ Ok(formatted)
```

### Config

| Env | Bắt buộc | Default |
|---|---|---|
| `TAVILY_API_KEY` | ✅ | — |
| `max_results` | cố định | `5` |

---

## 6. Tool `execute_shell`

### Chính sách (đã chốt)

- **Quyền cao nhất container** — không sandbox, không whitelist
- **Chỉ Admin** (`author.id == ADMIN_ID`)
- **Timeout 30 giây**
- **Output tối đa 16KB** (cắt phần dư + `... (truncated)`)
- **Log đầy đủ**: user ID, command, exit code, thời gian

### Schema

```json
{
  "name": "execute_shell",
  "description": "Execute a shell command on the bot's host. Only the Admin can use this.",
  "parameters": {
    "type": "object",
    "properties": {
      "command": { "type": "string" }
    },
    "required": ["command"]
  }
}
```

### Thực thi

```
shell::execute(command, author_id):
  ├─▶ author_id == ADMIN_ID? → no → Err "chỉ Admin mới dùng được"
  ├─▶ command rỗng? → Err
  ├─▶ tracing::info!(user, command, "shell exec")
  ├─▶ Command::new("sh").arg("-c").arg(&command)
  │     .stdout(piped).stderr(piped).kill_on_drop(true)
  ├─▶ await với timeout 30s:
  │     timeout → kill child, Err "lệnh quá 30 giây"
  │     xong → exit_code, stdout, stderr
  ├─▶ format:
  │     Exit: {code}
  │     ── stdout ──
  │     {stdout[..16000]}
  │     ── stderr ──
  │     {stderr[..4000]}
  └─▶ Ok(formatted)
```

### Rủi ro chấp nhận

- Bot compromise = container compromise
- Không giới hạn filesystem
- Không chống command injection (bản chất là shell thật)
- Giảm thiểu: chỉ Admin + timeout 30s + output cap 16KB + log

---

## 7. Slash commands

### `/status`
```
ping = bot.latency
cpu  = sysinfo::System::global_cpu_info()
ram  = sysinfo::System::used_memory() / total_memory
key_ok = Config.ai_api_key không rỗng
reply ephemeral embed:
  Denia Status (color #7375EE)
  ├─ Ping:    {ping}ms
  ├─ CPU:     {cpu}%
  ├─ RAM:     {ram}%
  └─ API Key: ✅ / ❌
```

### `/changeapikey`
```
author == ADMIN_ID? → no → "chỉ Admin"
với mỗi tham số (api_key, base_url, model) được cung cấp:
  Config.write().field = value
save state.json
reply ephemeral "đã cập nhật: ..."
```

### `/clearmemory`
```
author == ADMIN_ID? → no → "chỉ Admin"
MemoryStore.remove(channel_id)
reply ephemeral "đã xoá bộ nhớ kênh này"
```

---

## 8. Scheduler (DM hàng ngày)

```
tokio-cron-scheduler
  ├─ "15 6 * * *" Asia/Ho_Chi_Minh  → send_dm("morning")
  └─ "0 22 * * *" Asia/Ho_Chi_Minh  → send_dm("night")

send_dm(kind):
  ├─ fetch_user(ADMIN_ID)
  ├─ prompt = "Viết tin chào buổi sáng/ngủ ngon, tối đa 2 câu"
  ├─ gọi AI 1 lần (không tool, không agent loop)
  ├─ smart_split → gửi từng chunk cho Admin
  └─ log
```

**Không dùng agent loop** cho DM — chỉ 1 request AI đơn giản.

---

## 9. Memory

```
MemoryStore:
  - Map<ChannelId, VecDeque<Message>>
  - VecDeque maxlen = 20
  - Bảo vệ: tokio::sync::Mutex

Ops:
  append(channel, role, content)
  snapshot(channel) → Vec<Message>
  clear(channel)
  count(channel)
  channel_count()

Cleanup:
  on_guild_channel_delete → clear(channel)
  Không TTL tự động
  Không persist (restart = rỗng)
```

---

## 10. Config & State

### Nguồn (ưu tiên giảm dần)

1. `config.json` (ghi bởi `/changeapikey`)
2. Biến môi trường
3. Default cứng trong code

### Struct

```rust
Config {
    discord_token: String,      // bắt buộc
    ai_api_key:   String,       // bắt buộc
    ai_base_url:  String,       // default "https://100milionseek.top/v1"
    ai_model:     String,       // default "deepseek-v4.1-flash-free"
    ai_path:      String,       // default "/chat/completions"
    admin_id:     u64,          // bắt buộc
    tavily_key:   Option<String>,
}
```

Lưu trong `Arc<RwLock<Config>>` để `/changeapikey` update runtime.

### File persistence

| File | Ghi bởi | Persist qua redeploy? |
|---|---|---|
| `config.json` | `/changeapikey` | ❌ ephemeral |
| `state.json` | không dùng (reserved) | — |

---

## 11. So sánh Python → Rust

| Tính năng | Python | Rust |
|---|---|---|
| Trigger regex | `re.compile` | `LazyLock<Regex>` |
| Memory | `defaultdict(deque)` | `Mutex<HashMap<ChannelId, VecDeque>>` |
| AI client | `aiohttp` | `reqwest` |
| Retry | manual | manual (cùng logic) |
| Smart split | string slicing | string slicing (UTF-8 safe) |
| Slash cmd | `@bot.tree.command` | `poise::command` |
| Scheduler | `@tasks.loop(seconds=30)` | `tokio-cron-scheduler` |
| Status | `psutil` | `sysinfo` |
| Reply reference | `message.reply()` | `CreateMessage::new().reference_message()` |
| **Tool call** | ❌ | ✅ `search` + `execute_shell` |
| **Agent loop** | ❌ | ✅ max 10 turns |

---

## 12. Điểm cần lưu ý khi vận hành

1. **Redeploy = reset**: `config.json` mất, `/changeapikey` phải chạy lại
2. **Memory không persist**: restart = mọi kênh mất lịch sử
3. **`/execute_shell` rủi ro cao**: chỉ Admin, log đầy đủ, timeout 30s, output 16KB
4. **Tavily quota**: free tier 1000 req/tháng
5. **Agent loop max 10 turns**: model lặp tool vô hạn → dừng sau 10 vòng
6. **Reply reference**: mọi reply đều phải reference trigger message, không phải gửi tin mới
