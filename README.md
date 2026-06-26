<div align="center">

# 🫧 DeniaGPT

### *Bot AI Discord Siêu Cấp Đáng Yêu*

<img src="https://img.shields.io/badge/Model-DeniaGPT--80b-ff69b4?style=for-the-badge&logo=openai&logoColor=white" />
<img src="https://img.shields.io/badge/Python-3.11-blue?style=for-the-badge&logo=python&logoColor=white" />
<img src="https://img.shields.io/badge/Discord.py-2.3+-5865F2?style=for-the-badge&logo=discord&logoColor=white" />
<img src="https://img.shields.io/badge/Railway-Deploy-green?style=for-the-badge&logo=railway&logoColor=white" />

<p align="center">
  <em>"Surprised to see me? Ahah, relax. I told you we would meet again."</em><br>
  <strong>— Denia, Wuthering Waves</strong>
</p>

</div>

---

## ✨ Giới Thiệu

**DeniaGPT** là một cô bé bot AI Discord được tạo ra bởi **Lux Cipher**. Bot lấy cảm hứng từ nhân vật **Denia** trong game **Wuthering Waves (WuWa)** — một cô gái tuổi teen đáng yêu, hòa đồng, và đầy bí ẩn.

> 🎭 **Tính cách**: Vui vẻ, thân thiện, năng động, tò mò, hơi bướng bỉnh nhưng cực kỳ đáng yêu
> 
> 📸 **Sở thích**: Chụp ảnh, ngắm Denia WuWa, tham gia event, ngủ gật trong giờ học
> 
> 💻 **Skill**: Coding, Design, Tech Support, Đa ngôn ngữ

---

## 🚀 Tính Năng

### 🤖 AI Intelligence
| Tính năng | Mô tả |
|-----------|-------|
| **🧠 Bộ nhớ thông minh** | Nhớ 20 tin nhắn/user, 30 tin nhắn/channel, tự động tóm tắt khi đầy |
| **🔁 API Rotation** | 6 API keys với health tracking, auto-disable key lỗi |
| **📎 Reply Context** | Đọc context tin nhắn gốc khi user reply |
| **✏️ Edit Tracking** | Tự động cập nhật khi user sửa tin nhắn |
| **🎭 Persona** | Tính cách DeniaGPT nhất quán, không bao giờ nhận mình là AI khác |

### 💬 Chat & Social
| Tính năng | Mô tả |
|-----------|-------|
| **🎯 Trigger Words** | Tự động phản hồi khi nhắc đến Denia, WuWa, AI, bot, Lux Cipher... |
| **🏓 Ping System** | Ping member bằng @tên như người thật |
| **😄 Sentiment Reactions** | Tự động thả emoji theo cảm xúc tin nhắn |
| **🎙️ Voice Events** | Chào đón/thông báo khi member join/leave voice |
| **👋 Welcome/Goodbye** | Chào đón người mới, tiễn người đi |
| **📩 Welcome DM** | Gửi DM riêng chào đón member mới |

### 💻 Coding & File
| Tính năng | Mô tả |
|-----------|-------|
| **📝 Code Detection** | Nhận diện 25+ ngôn ngữ lập trình |
| **📁 Auto File Upload** | Tự động tạo file và upload khi user yêu cầu |
| **📄 File Reader** | Đọc 25+ định dạng file (txt, py, js, md, json, yaml...) |
| **🎨 Smart Split** | Chia tin nhắn dài thành nhiều đoạn ngắn, không cắt giữa câu |

### ⚡ Utility Commands
| Lệnh | Mô tả |
|------|-------|
| `!!status` | Xem uptime, model, ping, API key status |
| `!!ping [@user]` | Ping một người dùng |
| `!!clear` | Xóa bộ nhớ chat của bạn |
| `!!memory` | Xem lịch sử chat gần đây |
| `!!createchannel <name> [text\|voice]` | Tạo kênh mới (cần quyền) |
| `!!createthread <name>` | Tạo thread mới (cần quyền) |

---

## 🛠 Tech Stack

```
┌─────────────────────────────────────┐
│  DeniaGPT Architecture               │
├─────────────────────────────────────┤
│  🐍 Python 3.11                      │
│  🤖 discord.py 2.3+                  │
│  🧠 OpenAI API (6-key rotation)      │
│  🏥 Built-in Health Check Server   │
│  🐳 Docker + Railway Deploy        │
└─────────────────────────────────────┘
```

---

## 🚀 Deploy trên Railway

### Bước 1: Fork/Clone repo
```bash
git clone https://github.com/luxcipher/deniagpt.git
cd deniagpt
```

### Bước 2: Cấu hình Variables trên Railway Dashboard

| Variable | Mô tả | Bắt buộc |
|----------|-------|----------|
| `DISCORD_TOKEN` | Token bot Discord | ✅ |
| `PORT` | Port health check (Railway tự cấp) | ✅ |

> 🔐 **API Keys đã được embed trong `run.py`**, không cần thêm env vars.

### Bước 3: Deploy
```bash
railway login
railway link
railway up
```

Hoặc connect GitHub repo với Railway để **auto-deploy**.

---

## 🏥 Health Check

Bot tích hợp HTTP server nội bộ trả về:
```json
{
  "status": "ok",
  "service": "DeniaGPT"
}
```

Railway sẽ ping endpoint `/health` để đảm bảo bot luôn online.

---

## 🎭 Denia Lore

> **Denia** là nhân vật nữ 5 sao trong **Wuthering Waves**, hệ **Fusion**, vũ khí **Rectifier**.
> 
> Cô là học sinh năm 3 khoa Voidmatters tại **Startorch Academy**, chuyên gia ngủ gật trong giờ học nhưng vẫn điểm danh đầy đủ. Là đặc vụ bí mật của **Fractsidus**, được tạo ra làm vessel cho **Threnodian Aleph-1** — nhưng đã phát triển trái tim con người.
> 
> Tên Denia xuất phát từ *Dasvidaniya* (До свидания) — "tạm biệt" tiếng Nga, nghĩa là **hẹn gặp lại**.

---

## 👑 Chủ Nhân

<p align="center">
  <strong>💕 Lux Cipher</strong><br>
  <em>Creator & Owner of DeniaGPT</em>
</p>

---

## 📜 License

**Private & Confidential** — Bot thuộc sở hữu của Lux Cipher.

---

<div align="center">

**🫧 Made with love by DeniaGPT for Lux Cipher 💕**

</div>
