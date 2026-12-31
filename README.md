<div align="center">

# 🌸 DeniaGPT 🌸

**Bé AI dễ thương của Discord — luôn ở đây để trò chuyện cùng bạn~** 💕

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![discord.py](https://img.shields.io/badge/discord.py-2.x-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://github.com/Rapptz/discord.py)
[![Railway](https://img.shields.io/badge/Deploy-Railway-0B0D0E?style=for-the-badge&logo=railway&logoColor=white)](https://railway.app/)
[![License](https://img.shields.io/badge/License-MIT-pink?style=for-the-badge)](./LICENSE)

> *"Em là Denia, cô bé AI dễ thương nhất Discord nè~ Có gì cứ kể em nghe nha!"* 🎀

</div>

---

## 🌷 Giới thiệu

**DeniaGPT** là một bot Discord mang tính cách của **Denia** — cô bé AI dễ thương, thân thiện, đôi lúc hơi bướng bỉnh nhưng luôn muốn ở bên cạnh bạn. Bot được thiết kế để trò chuyện tự nhiên như một người bạn thật sự, chứ không phải một cỗ máy trả lời máy móc.

Điểm đặc biệt của DeniaGPT nằm ở **system prompt** được chăm chút kỹ lưỡng — giúp bot:

- 🌸 Xưng "em", gọi bạn là "bạn", "cậu" hoặc tên riêng (thân mật, không sến)
- 🌸 Dùng 1–2 emoji mỗi tin nhắn để giữ chất dễ thương
- 🌸 Trả lời **ngắn gọn, đi thẳng vào trọng tâm** — không lải nhải
- 🌸 **Không tự giới thiệu** bản thân mỗi lần mở lời
- 🌸 Trả lời **đúng ngôn ngữ** mà bạn đang dùng
- 🌸 Luôn biết **thời gian thực** (giờ Việt Nam)

---

## ✨ Tính năng

### 💬 Trò chuyện thông minh

- **Kích hoạt linh hoạt** — Denia sẽ trả lời khi:
  - Bạn nhắn tin riêng (**DM**)
  - Bạn **mention** bot
  - Bạn **reply** vào tin nhắn của bot
  - Tin nhắn có chứa từ khoá như `denia`, `bot`, `ai`, `bé denia`, `denia ơi`, `cưng`, `nàng`, `cô bé`…

- **Bộ nhớ hội thoại** — Mỗi kênh được lưu tối đa **20 lượt hội thoại** gần nhất (user + assistant), giúp Denia nhớ được mạch câu chuyện mà không bị tốn quá nhiều token.

- **Reaction dễ thương** — Trước khi trả lời, Denia sẽ thả một emoji ngẫu nhiên vào tin nhắn của bạn để thể hiện cảm xúc~

### ⏰ Chăm sóc mỗi ngày

- **Chào buổi sáng** — Tự động gửi tin nhắn DM chào ngày mới lúc **06:15** (giờ Việt Nam)
- **Chúc ngủ ngon** — Tự động gửi DM chúc ngủ ngon ấm áp lúc **22:00** (giờ Việt Nam)

Nội dung tin nhắn được AI sinh ra theo phong cách riêng của Denia, ấm áp và dễ thương 🥰

### 🛠 Quản lý & theo dõi

- **Slash command `/status`** — Xem nhanh ping, CPU, RAM và trạng thái API key
- **Slash command `/changeapikey`** — Đổi API key / base URL / model ngay trong Discord (chỉ Admin dùng được)
- **Rate limiting** — Tự động giới hạn 2 request/giây để tránh bị chặn
- **Auto retry** — Tự động thử lại tối đa 3 lần khi gặp timeout hoặc lỗi mạng
- **Smart split** — Tin nhắn dài được chia nhỏ thông minh (~1900 ký tự) để gửi đẹp trên Discord

---

## 🚀 Cài đặt

### Yêu cầu

- Python **3.11+**
- Một bot Discord (tạo tại [Discord Developer Portal](https://discord.com/developers/applications))
- Một API key của nhà cung cấp AI (OpenAI-compatible API)

### Chạy local

```bash
# 1. Clone repo
git clone https://github.com/TDz888/DeniaGPT.git
cd DeniaGPT

# 2. Tạo virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Cài dependencies
pip install -r requirements.txt

# 4. Tạo file .env
cp .env.example .env
# Rồi điền các biến môi trường bên dưới vào .env

# 5. Chạy bot
python run.py
```

---

## 🔐 Biến môi trường

Tạo file `.env` ở thư mục gốc (hoặc set trực tiếp trên Railway):

| Biến | Bắt buộc | Mô tả |
|---|---|---|
| `DISCORD_TOKEN` | ✅ | Token của bot Discord |
| `AI_API_KEY` | ✅ | API key của nhà cung cấp AI |
| `AI_BASE_URL` | ❌ | Base URL của API (mặc định: `https://100milionseek.top/v1`) |
| `AI_MODEL` | ❌ | Tên model sử dụng (mặc định: `deepseek-v4.1-flash-free`) |
| `ADMIN_ID` | ❌ | Discord ID của Admin — người nhận DM chào/ngủ và có quyền dùng `/changeapikey` |

> 💡 **Lưu ý**: Không commit file `.env` hoặc `config.json` lên repo. Chỉ commit `.env.example` để người khác biết cần điền gì.

---

## 🚂 Deploy lên Railway

Repo đã được cấu hình sẵn cho Railway bằng **Dockerfile**:

```toml
# railway.toml
[build]
builder = "DOCKERFILE"
dockerfilePath = "Dockerfile"

[deploy]
startCommand = "python3 run.py"
restartPolicyType = "ON_FAILURE"
restartPolicyMaxRetries = 10
```

### Các bước deploy

1. Vào [railway.app](https://railway.app/) → **New Project** → **Deploy from GitHub repo**
2. Chọn repo `DeniaGPT`
3. Vào tab **Variables** → thêm các biến môi trường cần thiết (`DISCORD_TOKEN`, `AI_API_KEY`, `ADMIN_ID`)
4. Railway sẽ tự build bằng `Dockerfile` và khởi động bot 🎉

> ⚠️ **Quan trọng**: Không được push token hoặc API key lên GitHub. Nếu lỡ push, hãy **revoke** và tạo key mới ngay lập tức.

---

## 🎀 Slash Commands

| Lệnh | Quyền | Mô tả |
|---|---|---|
| `/status` | Mọi người | Xem ping, CPU, RAM, trạng thái API key |
| `/changeapikey` | Admin | Đổi API key / base URL / model (lưu vào `config.json`) |

---

## 📁 Cấu trúc repo

```
DeniaGPT/
├── run.py              # Toàn bộ logic bot: chat, memory, scheduler, slash commands
├── Dockerfile          # Build image Python 3.11-slim để deploy
├── railway.toml        # Cấu hình deploy Railway
├── requirements.txt    # Dependencies (discord.py, aiohttp, python-dotenv, psutil, tzdata)
├── .env.example        # Mẫu biến môi trường
└── README.md           # Bạn đang đọc đây 🌸
```

---

## 🧸 Ghi chú

- **Denia chỉ là một cô bé AI** — mọi câu trả lời do model ngôn ngữ sinh ra, có thể đôi lúc sai sót. Đừng tin tuyệt đối mọi thứ Denia nói nha~
- **Không có secret nào trong repo** — tất cả token/API key đều được nạp qua biến môi trường.
- **Tính cách nhân vật** — Denia lấy cảm hứng từ nhân vật cùng tên trong *Wuthering Waves*, nhưng được "nuôi dạy" lại bằng system prompt riêng của repo này.

---

<div align="center">

### 💕 Made with love by TDz888

*"Denia luôn ở đây, chỉ cần bạn gọi tên em một tiếng thôi~"* 🌸

[🐛 Báo lỗi](https://github.com/TDz888/DeniaGPT/issues) · [✨ Đề xuất tính năng](https://github.com/TDz888/DeniaGPT/issues)

</div>
