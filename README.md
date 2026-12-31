<div align="center">

# 🌸 DeniaGPT 🌸

### *Bé AI dễ thương của Discord — viết bằng Rust, nhẹ như mây, nhanh như gió* 💕

[![Rust](https://img.shields.io/badge/Rust-1.75%2B-000000?style=for-the-badge&logo=rust&logoColor=white)](https://www.rust-lang.org/)
[![serenity](https://img.shields.io/badge/serenity-0.12.5-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://github.com/serenity-rs/serenity)
[![poise](https://img.shields.io/badge/poise-0.7-7375EE?style=for-the-badge)](https://github.com/serenity-rs/poise)
[![Railway](https://img.shields.io/badge/Deploy-Railway-0B0D0E?style=for-the-badge&logo=railway&logoColor=white)](https://railway.app/)
[![License](https://img.shields.io/badge/License-MIT-pink?style=for-the-badge)](./LICENSE)

> *"Em là Denia, cô bé AI dễ thương nhất Discord nè~ Có gì cứ kể em nghe nha!"* 🎀

</div>

---

## 🌷 Về Denia

**DeniaGPT** là một bot Discord mang tính cách của **Denia** — cô bé AI dễ thương, thân thiện, đôi lúc hơi bướng bỉnh nhưng luôn muốn ở bên cạnh bạn. Bot được viết lại hoàn toàn bằng **Rust** để có hiệu năng tối ưu, khởi động nhanh, tốn ít RAM và chạy ổn định 24/7 trên Railway.

Điểm đặc biệt nằm ở **system prompt** được chăm chút kỹ lưỡng — Denia không trả lời như một cỗ máy, mà như một người bạn thật sự:

- 🌸 Xưng **"em"**, gọi bạn là **"bạn"**, **"cậu"** hoặc tên riêng
- 🌸 Dùng **1–2 emoji** mỗi tin nhắn — dễ thương nhưng không spam
- 🌸 Trả lời **ngắn gọn**, đi thẳng vào trọng tâm
- 🌸 **Không tự giới thiệu** bản thân mỗi lần mở lời
- 🌸 Trả lời **đúng ngôn ngữ** mà bạn đang dùng
- 🌸 Luôn biết **thời gian thực** (giờ Việt Nam)

---

## ✨ Tính năng

### 💬 Trò chuyện thông minh

- **Kích hoạt linh hoạt** — Denia trả lời khi bạn:
  - Nhắn tin riêng (**DM**)
  - **Mention** bot
  - **Reply** vào tin nhắn của bot
  - Dùng từ khoá như `denia`, `bot`, `ai`, `cưng`, `nàng`, `cô bé`…
- **Bộ nhớ hội thoại** — Nhớ tối đa **20 lượt** gần nhất mỗi kênh, đủ để theo mạch câu chuyện mà không tốn token
- **Reaction dễ thương** — Thả emoji ngẫu nhiên vào tin nhắn trước khi trả lời
- **Reply reference** — Mọi câu trả lời đều **reply vào đúng tin nhắn** đã kích hoạt bot, không gửi tin mới lạc lõng

### 🛠 Công cụ & Quản lý

- **`search`** — Tìm kiếm web qua **Tavily**, tổng hợp câu trả lời và nguồn
- **`execute_shell`** — Chạy lệnh shell trên host (chỉ **Admin**), timeout 30s, output cap 16KB
- **Agent loop** — Model có thể gọi tool liên tiếp, tối đa 10 vòng
- **Scheduler** — Tự động DM chào buổi sáng (06:15) và chúc ngủ ngon (22:00) giờ Việt Nam
- **Slash commands** — `/status`, `/changeapikey`, `/clearmemory`
- **Rate limit & retry** — Tự thử lại khi AI API lỗi mạng

---

## 🦀 Vì sao Rust?

| Tiêu chí | Python (bản cũ) | Rust (hiện tại) |
|---|---|---|
| 🚀 Khởi động | ~2–3 giây | **~100ms** |
| 💾 RAM | ~80–120 MB | **~15–25 MB** |
| ⚡ Đồng thời | GIL hạn chế | **Async thuần** |
| 📦 Image Docker | ~150 MB | **~30 MB** |
| 🛡 An toàn bộ nhớ | Runtime errors | **Compile-time** |
| 🔧 Tool call | ❌ | ✅ `search` + `shell` |

---

## 🚀 Cài đặt & chạy local

### Yêu cầu

- **Rust 1.75+** — cài qua [rustup.rs](https://rustup.rs/)
- **Bot Discord** — tạo tại [Discord Developer Portal](https://discord.com/developers/applications)
- ⚠️ Bật **Message Content Intent** và **Server Members Intent** trong tab *Bot*
- **API key AI** (OpenAI-compatible)
- **API key Tavily** — lấy miễn phí tại [tavily.com](https://tavily.com/)

### Các bước

```bash
git clone https://github.com/TDz888/DeniaGPT.git
cd DeniaGPT

cp .env.example .env
# Điền các biến cần thiết vào .env

cargo run --release
```
Lần build đầu tiên có thể mất vài phút do phải compile toàn bộ dependency. Các lần sau chỉ build phần `src/` nên rất nhanh.

---

## 🚂 Deploy lên Railway

Repo đã được cấu hình sẵn cho Railway bằng **Dockerfile multi-stage** với **cargo-chef** (cache layer cho dependencies).

### Các bước

1. Vào [railway.app](https://railway.app/) → **New Project** → **Deploy from GitHub repo**
2. Chọn repo `DeniaGPT`
3. Vào tab **Variables** → thêm các biến cần thiết cho bot
4. Railway sẽ tự build bằng `Dockerfile` và khởi động bot 🎉

> ⚠️ **Railway filesystem là ephemeral.** `config.json` và `state.json` sẽ mất sau mỗi lần redeploy. Mọi cấu hình qua `/changeapikey` sẽ reset về giá trị trong biến môi trường.

> 🔐 **Không được push token hoặc API key lên GitHub.** Nếu lỡ push, hãy **revoke** và tạo key mới ngay lập tức.

---

## 🎀 Slash Commands

| Lệnh | Quyền | Mô tả |
|---|---|---|
| `/status` | Mọi người | Xem ping, CPU, RAM và trạng thái API key |
| `/changeapikey` | Admin | Đổi API key, base URL hoặc model |
| `/clearmemory` | Admin | Xoá bộ nhớ hội thoại kênh hiện tại |

> `/changeapikey` chỉ có hiệu lực **trong phiên chạy hiện tại**. Redeploy = reset.

---

## 🧩 Tool Calling

Denia gọi tool thông qua chuẩn **OpenAI function calling**. Model tự quyết định khi nào cần dùng, kết quả được đưa ngược lại vào hội thoại để Denia diễn giải.

### 🔍 `search` — Tìm kiếm web

- **Provider**: Tavily
- **Tham số**: `query: string`
- **Trả về**: câu trả lời tổng hợp và tối đa 5 nguồn (title, URL, snippet ~600 ký tự)
- **Ai dùng được**: mọi người
- **Giới hạn**: timeout 20 giây, tự retry 1 lần nếu Tavily trả 5xx

### 🐚 `execute_shell` — Chạy lệnh shell

- **Quyền**: chỉ Admin
- **Tham số**: `command: string`
- **Thực thi**: `sh -c` với quyền của container
- **Giới hạn**:
  - Timeout **30 giây** — quá thời gian sẽ bị kill
  - Output cap **16KB** stdout và **4KB** stderr
  - Log đầy đủ qua `tracing` (user ID, command, exit code)

> ⚠️ **Cảnh báo bảo mật.** `execute_shell` chạy với quyền cao nhất mà container được cấp, không sandbox. Chỉ dùng khi bạn thật sự tin tưởng Admin. Mọi lệnh đều được log.

---
## 📁 Cấu trúc repo

```text
DeniaGPT/
├── 📄 Cargo.toml              Khai báo dependencies & release profile
├── 🔒 Cargo.lock              Lock file — build tất định
├── 🐳 Dockerfile              Multi-stage build với cargo-chef
├── 🚂 railway.toml            Cấu hình deploy Railway
├── 📋 .env.example            Mẫu biến môi trường
├── 🙈 .gitignore              Ignore target/, .env, state files
├── 🙈 .dockerignore           Ignore khỏi Docker context
├── 📚 ARCHITECTURE.md         Tài liệu kiến trúc chi tiết
├── 📖 README.md               Bạn đang đọc đây 🌸
│
└── src/
    ├── 🚀 main.rs             Entry point + agent loop
    ├── ⚙️  config.rs           Config manager (env + config.json)
    ├── 🧠 state.rs            MemoryStore — 20 lượt mỗi kênh
    ├── 🤖 ai.rs               AIClient — tool_calls + retry
    ├── 💬 prompt.rs           System prompt template
    ├── 🔍 trigger.rs          Regex kích hoạt bot
    ├── ⏰ scheduler.rs        DM sáng/tối theo cron VN
    │
    ├── tools/
    │   ├── 🧰 mod.rs          ToolRegistry — dispatch
    │   ├── 🔎 search.rs       Tavily search client
    │   └── 🐚 shell.rs        execute_shell (Admin only)
    │
    └── commands/
        ├── 🧰 mod.rs          Export slash commands
        ├── 📊 status.rs       /status
        ├── 🔑 changeapikey.rs /changeapikey
        └── 🧹 clearmemory.rs  /clearmemory
```

---

## 🏗 Kiến trúc

Xem tài liệu chi tiết tại **[`ARCHITECTURE.md`](./ARCHITECTURE.md)**:

- 🔄 Vòng đời bot (boot → run → shutdown)
- 💬 Luồng xử lý tin nhắn (trigger → memory → AI → reply)
- 🤖 Agent loop với tool calling
- 🛠 Chi tiết hai tool `search` và `execute_shell`
- ⏰ Scheduler và cron
- 📊 Sơ đồ kiến trúc tổng quan

---

## 🧸 Ghi chú

- **Denia chỉ là AI** — mọi câu trả lời do model sinh ra, có thể đôi lúc sai sót. Đừng tin tuyệt đối mọi thứ Denia nói nha~
- **Không có secret nào trong repo** — token và API key đều nạp qua biến môi trường
- **Nhân vật** — Denia lấy cảm hứng từ nhân vật cùng tên trong *Wuthering Waves*, nhưng được "nuôi dạy" lại bằng system prompt riêng của repo
- **Restart = reset** — Railway filesystem là ephemeral, mọi cấu hình runtime sẽ mất sau mỗi lần redeploy

---

## 🐛 Báo lỗi & Đóng góp

Gặp lỗi hay có ý tưởng mới? Mở issue tại [GitHub Issues](https://github.com/TDz888/DeniaGPT/issues) nhé~ 💕

---

<div align="center">

### 💖 Made with love in Rust by [TDz888](https://github.com/TDz888)

*"Denia luôn ở đây, chỉ cần bạn gọi tên em một tiếng thôi~"* 🌸

</div>
