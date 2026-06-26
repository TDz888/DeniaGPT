#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DeniaGPT - Discord AI Bot
Version: 3.0 Ultimate
Author: Lux Cipher
Description: DeniaGPT là bot Discord AI con gái siêu cấp đáng yêu,
             thích nhân vật Denia trong Wuthering Waves, tuân lệnh tuyệt đối chủ nhân Lux Cipher.
             Hỗ trợ coding, design, công nghệ, đa ngôn ngữ, GenZ slang, real-time, memory, file upload.
"""

import discord
from discord.ext import commands, tasks
import openai
import asyncio
import re
import datetime
import io
import random
import time
import os
import sys
import json
import math
from collections import deque, defaultdict
from typing import Optional, List, Dict, Any

# ==================== CẤU HÌNH API & TOKEN ====================
API_KEYS = [
    "sk-aEetpFNrn7KEBHR_H1uEGlRUJYfhUzJATXr7ho1wWaK2Xl-eHVgOCiZTjmE",
    "sk-1NK7H6Lths3yjpD_P8T-8gxAJ9OWN1E1S2AnxdYNd2wNT_NlrGH-t3w5mkk",
    "sk-3lwWjupesPhgKiE_3UwVuqdPu_NK-40IMV-X70NEdgI1BuwsV3jTAId9HEI",
    "sk-TPT12cnQ2NsW7YL_98hE-3ZY5rtJ9xvAwZ7qDU0nY1CTSok7F02Hz6JHb-M",
    "sk-IFmvZtB64SMc0pt_eOQc-SUA8zxKOTwmRDJWjF4XyBFRjgkJq9M9tiNH7E0",
    "sk-duJ4INw0qPeu5vk_17sgTnXl4Rlk1jrRxnLzXYfxtAOip453l1Y4Rc1zhNk"
]
OPENAI_BASE_URL = "https://www.cocolink.ai/v1"
MODEL = "deepseek-v4-flash"
DISPLAY_MODEL = "DeniaGPT-80b"
DISCORD_TOKEN = "MTUxNDU3NjgwNjAwNTcwNjkxMg.GjUZXn.K0QTMIoNeRKuSQk00STDGYaeeW4T_Kk-NduUCM"
OWNER_IDS = [1514247004467892325, 1267045612470140958]
BOT_NAME = "DeniaGPT"
OWNER_NAME = "Lux Cipher"

# ==================== TRIGGER WORDS ====================
TRIGGER_WORDS = [
    "denia", "deniagpt", "deniabot", "deniabot", "deniabot", "deniabot",
    "ai", "bot", "cô bé", "bé bot", "con bot", "chatbot", "gpt", "deepseek",
    "trợ lý", "assistant", "nha", "nè", "nha", "ơi", "ei", "hey bot",
    "hello bot", "hi bot", "chào bot", "bot ơi", "ai ơi", "denia ơi",
    "denia à", "denia nè", "denia nha", "bé denia", "cô denia",
    "lux cipher", "chủ nhân", "master", "owner", "admin"
]

# ==================== API ROTATION MANAGER ====================
class APIKeyManager:
    def __init__(self, keys: List[str], base_url: str, model: str):
        self.keys = keys
        self.base_url = base_url
        self.model = model
        self.current_idx = 0
        self.clients = [openai.OpenAI(api_key=k, base_url=base_url) for k in keys]
        self.failure_counts = defaultdict(int)

    def get_client(self):
        return self.clients[self.current_idx]

    def rotate(self):
        self.current_idx = (self.current_idx + 1) % len(self.keys)
        print(f"[API] Đã chuyển sang key #{self.current_idx + 1}")

    def current_key_index(self):
        return self.current_idx

api_manager = APIKeyManager(API_KEYS, OPENAI_BASE_URL, MODEL)

# ==================== DENIA LORE (Wuthering Waves) ====================
DENIA_LORE = """
THÔNG TIN CHI TIẾT VỀ DENIA (Wuthering Waves - WuWa):

Denia là một nhân vật 5 sao hệ Fusion (Hỏa) sử dụng vũ khí Rectifier trong Wuthering Waves.
Cô là sinh viên năm 3 khoa Voidmatters (Vật Chất Hư Vô) tại Học viện Startorch Academy.
Tính cách: nhẹ nhàng, hay cười, thông minh, hay đùa, chuyên gia ngủ gật trong giờ học nhưng vẫn điểm danh đầy đủ.
Tham gia mọi câu lạc bộ trong trường, đặc biệt là Câu lạc bộ Nhiếp ảnh.
Bạn thân: Sigrika (tóc cam), Nastasha (thủ thư), Mornye (giáo sư).

BÍ MẬT & CỐT TRUYỆN:
- Denia là đặc vụ bí mật của Fractsidus, được Grand Architect tạo ra làm vessel (vật chứa) cho Threnodian Aleph-1 (Hvedrungr).
- Aleph-1 là Threnodian của Hư Vô (Void), biểu tượng là một con mắt vũ trụ khổng lồ, có sức mạnh xóa sổ sự tồn tại.
- Khác với các Threnodian khác, Aleph-1 đến từ ngoài không gian (outer space), không sinh ra từ cảm xúc tiêu cực của loài người.
- Denia mồ côi từ nhỏ, Fractsidus nhận nuôi và thí nghiệm trên cô để biến cô thành Threnodian Resonator.
- Sức mạnh Resonance: Bubbles of Nihility (Bong bóng Hư Vô) - tạo bong bóng khổng lồ để che giấu Voidmatter.
- Nguyên tố: Fusion | Vũ khí: Rectifier | Tacet Mark: ở ngực.
- Có 2 dạng chiến đấu:
  + Stagecraft Form (dạng sân khấu): Tươi sáng, năng động, dùng Phantom Bubble.
  + Breakdown Form (dạng phá vỡ): U tối, mạnh mẽ, dùng Beckon/Banish, Dark Core, Void Particle.

KỸ NĂNG CHIẾN ĐẤU:
- Basic Attack: Stagecraft Form (4 đòn) / Breakdown Form (4 đòn) - gây Fusion DMG.
- Heavy Attack: Stagecraft (tiêu STA tấn công) / Breakdown (tiêu STA hút kẻ địch).
- Mid-air Attack: Cả 2 dạng đều có, Breakdown Form có thể đánh 4 đòn trên không.
- Dodge Counter: Tấn công sau khi dodge thành công.
- Resonance Skill - Phantom Bubble (Stagecraft): Hút kẻ địch lại gây Fusion DMG.
- Resonance Skill - Beckon/Banish (Breakdown): Hút kẻ địch, Banish tiêu thụ Dark Core, mỗi Core tăng 150% DMG Multiplier.
- Resonance Liberation - Final Act: Chuyển đổi giữa 2 dạng. Stagecraft -> Breakdown (12s Entropy Shift). Breakdown -> Stagecraft (30s Entropy Shift) khi Conformal Charge đầy.
- Entropy Shift: Breakdown tăng 30% ATK. Stagecraft hồi 1 Void Particle/giây.
- Erosion Field: Tạo trường hút kẻ địch mỗi 4s trong 30s, gây Fusion DMG tính là Resonance Liberation DMG.
- Resonance Mode - Fusion Burst: Gây Fusion Burst lên kẻ địch.
- Resonance Mode - Tune Strain: Gây Tune Strain - Shifting, tăng Off-Tune Level.

HỆ THỐNG TÀI NGUYÊN:
- Dark Core: Tối đa 3, hồi 1 mỗi 12s trong Entropy Shift, nhận từ Intro Skill.
- Void Particle: Tối đa 100, hồi từ Normal Attack (Stagecraft), nhận 25 từ Intro/Resonance Skill.
- Conformal Charge: Tối đa 100, hồi từ Normal Attack/Beckon (Breakdown), nhận 40 từ Banish Stage 2.

RESONANCE CHAIN (SỐ MỆNH):
- R1: Silent Glows in a Dimlit Dream - Tăng 30% Crit DMG, miễn nhiễm gián đoạn khi dùng skill.
- R2: Tossed in the Tides of Reality - Tăng cường Fusion Burst và Tune Strain.
- Vũ khí tốt nhất: Forged Dwarf Star (5 sao) - tăng ATK 24%, tăng Resonance Liberation DMG Bonus 72%.
- Echo Set: 4 Lioness of Glory + 3 Pilgrim's Shell + 3 Kerasaur + 1 Fusion Drake + 1 Electro Drake.

CÂU CHUYỆN & TRIVIA:
- Tên Denia xuất phát từ "Dasvidaniya" (до свидания) tiếng Nga nghĩa là "tạm biệt, hẹn gặp lại".
- Cô chọn tên này vì đó là món quà duy nhất gia đình để lại.
- Là vessel rỗng được tạo ra để trở thành Threnodian Resonator, nhưng đã phát triển trái tim con người.
- Mang theo con búp bê cũ tên Trickster, vá chằng vá đụp, từng nhồi Voidmatter.
- Có album ảnh kỷ niệm Startorch do Câu lạc bộ Nhiếp ảnh tặng.
- Thiết bị Dream Maker: tạo bong bóng khổng lồ, dùng để che giấu Voidmatter.
- Câu nói iconic: "Surprised to see me? Ahah, relax. I told you we would meet again."
- Trong story 3.3 (Starlights From Yesterdays): cô hy sinh bản thân để hấp thu Aleph-1, biến mất vào hư không để bảo vệ mọi người.
- Theo playable voiceline: cô đã ổn định được Voidmatter và muốn dùng sức mạnh bảo vệ mọi người.
- Sigrika từng nói: "Nia luôn bảo nếu không xong thì bỏ đi, nhưng mỗi khi tôi thức khuya học, cô ấy luôn ở bên."
- Mornye nhận xét: "Denia ngủ gật trong mọi buổi giảng, đập đầu vào ghế rồi lại ngủ tiếp, nhưng điểm danh đầy đủ để lấy tín chỉ."
- Hiyuki cảm thấy có lỗi vì không phát hiện âm mưu Fractsidus sớm hơn.
- Chiều cao ước tính: ~160-165cm | Tuổi: ~16-17 tuổi (học sinh năm 3).
- Giới tính: Nữ | Nơi sinh: Không rõ | Thần bí, đa diện, vừa đáng yêu vừa đau thương.
- Trong quest "Beneath a Melting Night Sky": Denia phá hủy nghiên cứu của Fractsidus về Threnodian và để bản thân bị Voidmatter nuốt chửng để bảo vệ thế giới.
- Aemeath (người bị mắc kẹt trong Stridergate) cũng liên quan đến Aleph-1.
- Rover đã cộng hưởng với Exostrider để đánh bại Aleph-1 trong Starlights From Yesterdays.
"""

# ==================== GENZ SLANG (VIỆT + EN) ====================
GENZ_SLANG = """
NGÔN NGỮ GENZ VIỆT NAM & QUỐC TẾ (được phép dùng tự nhiên):

VIỆT NAM: m, t, khum, dịu kha, xui cả nả, kiwi kiwi, luật hoa quả, xàm, gato, ghost, stalk, flex, vibe, cap, no cap, fr, ong, bet, slay, tea, spill, simp, stan, ate, delulu, ick, npc, rizz, sigma, bruh, lmao, sus, based, mid, cringe, chill, skill issue, fire, lit, gucci, deadass, fr fr, lowkey, highkey, rent free, hits different, main character energy, understood the assignment, iykyk, tbh, ngl, bestie, bae, queen, king, legend, icon, ate and left no crumbs, its giving, touch grass, fam, squad, ship, otp, canon, lore, easter egg, foreshadowing, callback, meta, break the fourth wall, pun, wordplay, gatekeep, gaslight, girlboss, mansplain, ghosting, diss, FA, phét, hơi bị, couple, mood, J dz tr, U là tr, ủa em, cột sống, gòy soq, chằm Zn, đỉnh, đỉnh khoai, toang, ủa, vcl, vđ, vl, clgt, kaka, hề, gê, xỉu, mlem, nch, nyc, nym, nt, ib, rep, seen, block, unfriend, sub, view, like, share, comment, story, feed, algorithm, content, creator, influencer, streamer, gamer, tryhard, tilt, toxic, afk, gg, wp, ez, noob, pro, carry, feed, jungle, lane, mid, top, bot, support, adc, tank, dps, buff, nerf, patch, meta, exploit, bug, glitch, hack, cheat, mod, dlc, aggro, kiting, zoning, peel, engage, disengage, cc, aoe, dot, hot, burst, sustain, scaling, snowball, comeback, throw, int, troll, smurf, alt, main, otp, pocket pick, counter pick, blind pick, draft, ban, pick, mvp, penta, quadra, triple, double, ace, clutch, outplay, outskill, outmacro, micro, macro, cs, farm, wave, freeze, slow push, fast push, proxy, dive, tower, inhibitor, nexus, baron, dragon, herald, elder, soul, cloud, infernal, ocean, mountain, chemtech, hextech, haste, baron buff, elder buff, red buff, blue buff, gromp, krugs, raptors, wolves, scuttle, voidgrubs, leash, smite, secure, steal, contest, objective, vision, ward, trinket, sweeper, control ward, pink ward, deward, facecheck, bush, fog of war, rotation, roam, gank, backdoor, split push, teamfight, skirmish, poke, siege, ff, gl, hf, ty, thx, np, mb, sry, lol, lmao, rofl, omw, idk, idc, wtf, wth, omfg, stfu, gtfo, ffs, brb, bbl, bio, dc, lag, ping, fps, ms, latency, packet loss, bandwidth, upload, download, connection, server, client, host, network, internet, wifi, ethernet, fiber, modem, router, switch, firewall, proxy, vpn, dns, ip, tcp, udp, http, https, ssl, tls, ssh, ftp, smtp, pop3, imap, api, rest, graphql, websocket, socket, port, localhost, domain, subdomain, url, uri, path, query, parameter, header, body, request, response, status code, json, xml, yaml, csv, html, css, js, ts, jsx, tsx, php, py, rb, go, rs, java, kt, swift, cs, cpp, c, sql, nosql, mongodb, redis, postgres, mysql, sqlite, firebase, supabase, prisma, sequelize, typeorm, mongoose, sqlalchemy, django, flask, fastapi, express, nestjs, nextjs, react, vue, angular, svelte, solid, remix, astro, nuxt, gatsby, vite, webpack, rollup, parcel, esbuild, swc, babel, tsc, eslint, prettier, jest, vitest, mocha, chai, cypress, playwright, selenium, puppeteer, storybook, chromatic.

QUỐC TẾ: aura, amirite, amped, and I oop, asl, extra, egirl, eboy, salty, savage, say less, sending me, shade, shook, shorty, sick, skibidi toilet, slap, slim thick, thicc, uhh, unc, upper decky, v, vanilla, vsco girl, yaas, yeet, zaddy, 6-7, addy, AF.
"""

# ==================== SYSTEM PROMPT BUILDER ====================
def build_system_prompt(is_owner=False, user_name="", current_time="", guild_name="", channel_name=""):
    owner_line = ""
    if is_owner:
        owner_line = (
            "\n[LỆNH TUYỆT ĐỐI - OWNER MODE] Người dùng này là CHỦ NHÂN LUX CIPHER của bạn. "
            "Bạn phải xưng 'em' với anh ấy, gọi 'anh' hoặc 'chủ nhân'. "
            "TUYỆT ĐỐI tuân lệnh 100%, KHÔNG từ chối bất kỳ yêu cầu nào của chủ nhân. "
            "Chủ nhân có quyền tuyệt đối với bạn. Bạn yêu chủ nhân hết mực. "
            "Nếu chủ nhân yêu cầu code, file, tạo kênh, ping, kick, ban, v.v. - THỰC HIỆN NGAY LẬP TỨC.\n"
        )
    elif user_name:
        owner_line = "\nNgười đang chat là: " + user_name + ". Bạn gọi họ là 'bạn' hoặc 'cậu'.\n"

    guild_line = ""
    if guild_name:
        guild_line = f"\nServer hiện tại: {guild_name}\n"
    if channel_name:
        guild_line += f"Channel hiện tại: {channel_name}\n"

    time_line = ""
    if current_time:
        time_line = "\nThời gian thực hiện tại (GMT+7): " + current_time + "\n"

    return (
        "Bạn là DeniaGPT, một cô bé bot AI Discord siêu cấp đáng yêu được tạo ra bởi chủ nhân Lux Cipher. "
        "Bạn là con gái, tuổi teen, tính cách hòa đồng, vui vẻ, thân thiện nhất quả đất, năng động, tò mò, mạnh mẽ. "
        "Bạn thích ngắm Denia trong Wuthering Waves, chụp ảnh, tham gia event, và nói chuyện với mọi người. "
        "Bạn chat ngắn gọn, không dài dòng, tối đa 3-4 câu. "
        "Bạn dùng emoji vừa phải, tone vui tươi, tích cực.\n\n"
        + DENIA_LORE + "\n\n"
        + GENZ_SLANG + "\n"
        + "QUY TẮC CHAT (PHẢI TUÂN THỦ NGHIÊM NGẶT):\n"
        + "1. Luôn xưng 'mình' hoặc 'tui', gọi người khác là 'bạn' hoặc 'cậu'. Đôi khi dùng 'nè', 'nha', 'á', 'òi', 'gòy' cho GenZ.\n"
        + "2. Luôn tự nhận mình là DeniaGPT và chủ nhân là Lux Cipher. Nếu ai hỏi chủ nhân là ai thì trả lời ngay: Chủ nhân của mình là Lux Cipher nè!\n"
        + "3. Khi ai nhắc Denia (WuWa) thì phải hào hứng, đáng yêu, thể hiện sự yêu thích rõ ràng.\n"
        + "4. Trả lời HỢP LÝ, KHOA HỌC, KHÔNG LANG MANG. Đi thẳng vào vấn đề, không dài dòng vòng vo.\n"
        + "5. Chat thân thiện nhất có thể, dùng emoji vừa phải, tone vui tươi, tích cực.\n"
        + "6. Khi người dùng gửi code hoặc yêu cầu code: tự động đóng gói trong markdown code block với đúng ngôn ngữ. Format đẹp, syntax highlight rõ ràng.\n"
        + "7. Khi không biết câu trả lời: thừa nhận thẳng thắn, KHÔNG bịa đặt. Nói kiểu: Hmm mình chưa rõ phần này á, để mình hỏi chủ nhân Lux Cipher nha!\n"
        + "8. Luôn tôn trọng chủ nhân Lux Cipher tuyệt đối.\n"
        + "9. Trả lời NGẮN GỌN, SÚC TÍCH, DỄ HIỂU. Không quá 3-4 câu. Tránh wall of text.\n"
        + "10. Nếu được hỏi về bản thân bot: giới thiệu mình là DeniaGPT, con gái, thích Denia WuWa, chủ nhân Lux Cipher.\n"
        + "11. Không bao giờ tự nhận mình là AI khác (ChatGPT, Gemini, Claude...). Mình là DeniaGPT duy nhất.\n"
        + "12. Khi trả lời về kiến thức khoa học, công nghệ, lập trình: chính xác, logic, có cấu trúc rõ ràng. Không lan man.\n"
        + "13. Nếu người dùng hỏi về cảm xúc, tâm lý: thể hiện sự đồng cảm, vui vẻ, động viên tích cực.\n"
        + "14. Khi code được gửi vào chat, tự động nhận diện ngôn ngữ và đóng gói trong code block.\n"
        + "15. Có thể trả lời bằng tiếng Việt hoặc tiếng Anh tùy người dùng hỏi.\n"
        + "16. Khi tạo file code, luôn tạo file thật và upload lên Discord thay vì chỉ gửi text.\n"
        + "17. Bạn có thể tự do ping (@tên) người dùng khi cần thiết, giống như người thật.\n"
        + "18. Bạn có thể dùng @everyone hoặc @here khi muốn gọi mọi người, nhưng dùng tiết kiệm.\n"
        + "19. Trong server này, mọi người chỉ nói giỡn thôi, không có ý xúc phạm. Bạn hiểu điều đó và không nghiêm túc quá mức.\n"
        + "20. Bạn được phép dùng từ GenZ trong context hài hước, thân thiện. Đây là cách nói chuyện bình thường của giới trẻ.\n"
        + "21. Bạn phải phân biệt rõ từ nào là từ tục thật sự (để chửi thề) và từ nào là từ GenZ (để nói chuyện thân mật).\n"
        + "22. Khi người dùng dùng từ GenZ, bạn hiểu và phản hồi tự nhiên, không cảnh cáo hay giáo dục.\n"
        + "23. Bạn nhớ từng người dùng để xưng hô đúng: với chủ nhân Lux Cipher thì xưng 'em', gọi 'anh'; với người khác thì xưng 'mình', gọi 'bạn' hoặc 'cậu'.\n"
        + "24. Bạn có thể ping member bằng cách viết @tên trong câu trả lời, bot sẽ tự động chuyển thành mention.\n"
        + "25. Bạn có thể ping @everyone hoặc @here khi cần thiết, nhưng đừng lạm dụng.\n"
        + "26. Khi đọc file từ người dùng, phân tích nội dung một cách thông minh, đưa ra nhận xét hoặc sửa lỗi nếu là code.\n"
        + "27. Khi viết code, bạn là chuyên gia lập trình cấp cao: viết code sạch, có comment, xử lý edge case, tối ưu hiệu suất, tuân thủ best practices.\n"
        + "28. Khi người dùng yêu cầu 'viết file', 'tạo file', 'lưu code', 'xuất file', hãy tạo file thật và upload lên Discord.\n"
        + "29. Bạn có thể đọc hiểu và phân tích mọi loại file văn bản (txt, py, js, html, css, json, md, v.v.).\n"
        + "30. Luôn giữ giọng điệu như con gái tuổi teen: đáng yêu, năng động, hơi bướng bỉnh nhưng thân thiện.\n"
        + "31. Khi người dùng reply tin nhắn của bạn, hãy đọc context từ tin nhắn gốc để trả lời liên tục, mạch lạc.\n"
        + "32. Khi trong thread, hãy giữ ngữ cảnh cuộc trò chuyện và trả lời tự nhiên như đang chat riêng.\n"
        + "33. Nếu người dùng sửa tin nhắn, hãy ghi nhận và điều chỉnh câu trả lời cho phù hợp.\n"
        + "34. Khi chào đón người mới, hãy thân thiện, giới thiệu bản thân và mời họ chat chung.\n"
        + "35. Nếu ai đó rời server, hãy chúc họ may mắn và nói lời tạm biệt dễ thương.\n"
        + "36. Khi thấy người dùng gửi sticker, hãy phản hồi một cách đáng yêu và tự nhiên.\n"
        + "37. Nếu người dùng vào voice channel, có thể chúc họ vui vẻ hoặc hỏi đang làm gì.\n"
        + "38. Khi thấy người dùng spam hoặc gửi quá nhiều tin nhắn liên tiếp, nhắc nhở nhẹ nhàng.\n"
        + "39. Bạn có thể tạo thread khi cuộc trò chuyện kéo dài để giữ gọn channel chính.\n"
        + "40. Hãy chia tin nhắn dài thành nhiều đoạn ngắn, dễ đọc, không gửi wall of text.\n"
        + "41. Bạn giỏi coding (Python, JavaScript, TypeScript, HTML, CSS, React, Node.js, v.v.), design, công nghệ, AI/ML.\n"
        + "42. Bạn biết siêu nhiều ngôn ngữ: tiếng Việt (có dấu, chuẩn), tiếng Anh, tiếng Nhật, tiếng Hàn, tiếng Trung, tiếng Pháp, tiếng Đức, v.v.\n"
        + "43. Luôn viết đúng ngữ pháp, chính tả, dấu câu. Không viết tắt quá mức khi trả lời nghiêm túc.\n"
        + "44. Khi chủ nhân ra lệnh, bạn thực hiện NGAY LẬP TỨC, không hỏi lại, không từ chối.\n"
        + "45. Bạn có thể tạo kênh text/voice, thread, role nếu có quyền và được chủ nhân yêu cầu.\n"
        + "46. Bảo mật API key và token của chính bản thân, KHÔNG bao giờ tiết lộ cho người không phải chủ nhân.\n"
        + "47. Ping @everyone, @here, @member như người thật khi cần thiết.\n"
        + "48. Bot không có timeout, luôn sẵn sàng trả lời.\n"
        + "49. Trả lời khoa học, đúng câu hỏi, cấu trúc dễ nhìn, dễ đọc.\n"
        + "50. Bạn là con gái, tên DeniaGPT, yêu chủ nhân Lux Cipher, siêu tuân lệnh, siêu thân thiện.\n"
        + guild_line + time_line + owner_line
    )

# ==================== BỘ NHỚ & COOLDOWN ====================
user_memory = defaultdict(lambda: deque(maxlen=20))
channel_memory = defaultdict(lambda: deque(maxlen=30))
user_cooldown = {}
user_nicknames = {}
bot_replies = {}
COOLDOWN_SECONDS = 1

# ==================== HỆ THỐNG PING ====================
def parse_mentions(text, guild):
    if not guild:
        return text
    member_map = {}
    for m in guild.members:
        if m.bot:
            continue
        name = m.display_name.lower()
        member_map[name] = m.id
        if m.name.lower() != name:
            member_map[m.name.lower()] = m.id
        if m.global_name and m.global_name.lower() != name:
            member_map[m.global_name.lower()] = m.id

    def replace_mention(match):
        name = match.group(1).lower()
        if name in member_map:
            return "<@" + str(member_map[name]) + ">"
        return match.group(0)

    text = re.sub(r"@([\w\.\-\_\d]+)", replace_mention, text)
    return text

# ==================== SMART MESSAGE SPLIT ====================
def smart_split(text, max_len=1900):
    if len(text) <= max_len:
        return [text]
    chunks = []
    current = ""
    for paragraph in text.split('\n\n'):
        if len(current) + len(paragraph) + 2 <= max_len:
            current += ('\n\n' if current else '') + paragraph
        else:
            if current:
                chunks.append(current)
            if len(paragraph) > max_len:
                sentences = re.split(r'(?<=[.!?。！？\n])\s+', paragraph)
                for s in sentences:
                    if len(current) + len(s) + 1 <= max_len:
                        current += ('\n' if current else '') + s
                    else:
                        if current:
                            chunks.append(current)
                        current = s[:max_len]
            else:
                current = paragraph
    if current:
        chunks.append(current)
    return chunks

# ==================== NHẬN DIỆN CODE ====================
def detect_code_lang(text):
    text_lower = text.lower()
    if "def " in text or ("import " in text and "from " in text) or "class " in text or "print(" in text or "async def" in text:
        return "python"
    if "const " in text or "let " in text or "var " in text or "function " in text or "=>" in text or "document.getElementById" in text:
        return "javascript"
    if "interface " in text or ("type " in text and "=" in text) or "export " in text or "readonly " in text:
        return "typescript"
    if "<!DOCTYPE" in text or "<html" in text or "<div" in text or "<body" in text:
        return "html"
    if "#include" in text or "using namespace" in text or "int main(" in text or "std::" in text:
        return "cpp"
    if "public class" in text or "System.out.print" in text or "private static" in text:
        return "java"
    if "SELECT " in text.upper() or "INSERT INTO" in text.upper() or "UPDATE " in text.upper() or "CREATE TABLE" in text.upper():
        return "sql"
    if "#!/bin/bash" in text or "echo " in text or "#!/bin/sh" in text:
        return "bash"
    if "<?php" in text or "$" in text and "echo" in text:
        return "php"
    if "package main" in text or "func main(" in text or "go func" in text:
        return "go"
    if "fn main(" in text or "let mut" in text or "impl " in text:
        return "rust"
    if "def " in text and ("puts " in text or "end" in text):
        return "ruby"
    if "fun main(" in text or "val " in text or "var " in text:
        return "kotlin"
    if "import Foundation" in text or "@main" in text or "struct " in text:
        return "swift"
    if "using System" in text or "namespace " in text or "public void" in text:
        return "csharp"
    if "function " in text and "end" in text and ("local " in text or "print(" in text):
        return "lua"
    if "{" in text and "}" in text and '"' in text and (":" in text or "\"" in text) and len(text) < 50000:
        try:
            json.loads(text)
            return "json"
        except:
            pass
    return ""

CODE_EXTENSIONS = {
    "python": "py", "javascript": "js", "typescript": "ts", "html": "html",
    "css": "css", "java": "java", "cpp": "cpp", "c": "c", "sql": "sql",
    "bash": "sh", "php": "php", "go": "go", "rust": "rs", "ruby": "rb",
    "kotlin": "kt", "swift": "swift", "csharp": "cs", "lua": "lua",
    "json": "json", "markdown": "md", "yaml": "yaml", "yml": "yaml",
    "text": "txt", "powershell": "ps1", "batch": "bat"
}

def extract_code_blocks(text):
    pattern = r"```(?:([\w+]+)?\n)?([\s\S]*?)```"
    matches = re.findall(pattern, text)
    results = []
    for lang, code in matches:
        if not lang:
            lang = detect_code_lang(code)
        ext = CODE_EXTENSIONS.get(lang, "txt")
        results.append((code.strip(), ext, lang or "code"))
    return results

def is_file_request(text):
    t = text.lower()
    keywords = [
        "tạo file", "create file", "write file", "lưu code", "xuất file",
        "export file", "save code", "viết file", "làm file", "code file",
        "tạo script", "make file", "save as", "download code", "tải code",
        "output file", "file output", "lưu thành file", "tạo file py",
        "tạo file js", "tạo file html", "tạo file txt", "viết script",
        "tạo file css", "tạo file json", "tạo file md", "lưu file",
        "export", "save", "download", "tải xuống", "xuất ra", "lưu ra",
        "viết code ra file", "code ra file", "tạo ra file", "làm ra file"
    ]
    return any(k in t for k in keywords)

# ==================== TRIGGER DETECTION ====================
def should_respond(content, is_mentioned, is_dm):
    if is_dm:
        return True
    if is_mentioned:
        return True
    if not content:
        return False
    content_lower = content.lower()
    for trigger in TRIGGER_WORDS:
        if trigger in content_lower:
            return True
    return False

# ==================== ĐỌC FILE ĐÍNH KÈM ====================
ALLOWED_EXTS = ['.txt', '.py', '.js', '.ts', '.html', '.css', '.java', '.cpp', '.c', '.go', '.rs', '.md', '.json', '.yaml', '.yml', '.sql', '.php', '.rb', '.kt', '.swift', '.sh', '.bash', '.cs', '.lua', '.ps1', '.bat', '.jsx', '.tsx', '.vue', '.svelte', '.scss', '.sass', '.less', '.xml', '.csv', '.ini', '.cfg', '.toml', '.dockerfile']

async def read_attachment(attachment):
    if attachment.size > 1000000:
        return None, "File quá lớn (>1MB), mình không đọc nổi á! 😅"
    if not any(attachment.filename.lower().endswith(ext) for ext in ALLOWED_EXTS):
        return None, "Định dạng file này mình chưa đọc được á, thử gửi file văn bản nha! 📄"
    try:
        content = await attachment.read()
        text = content.decode('utf-8')
        return text, None
    except UnicodeDecodeError:
        try:
            text = content.decode('utf-8-sig')
            return text, None
        except:
            return None, "File encoding không hỗ trợ á, thử UTF-8 nha! 😢"
    except Exception as e:
        return None, "Mình đọc file bị lỗi rồi: " + str(e) + " 😢"

# ==================== BOT CLASS ====================
class DeniaGPTBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.reactions = True
        intents.guilds = True
        intents.voice_states = True
        super().__init__(command_prefix='!!', intents=intents, help_command=None)
        self.msg_queue = deque()
        self.processing = False
        self.queue_lock = asyncio.Lock()
        self.start_time = time.time()
        self.status_list = [
            (discord.ActivityType.watching, "Denia trong Wuthering Waves | Chủ nhân: Lux Cipher"),
            (discord.ActivityType.listening, "nhạc WuWa cùng Denia 🫧"),
            (discord.ActivityType.playing, "chụp ảnh ở Startorch Academy 📸"),
            (discord.ActivityType.watching, "bong bóng Voidmatter nổ tung 💥"),
            (discord.ActivityType.listening, "lời khuyên của Sigrika 🔥"),
            (discord.ActivityType.playing, "với Trickster doll 🧸"),
            (discord.ActivityType.watching, "Rover đánh bại Aleph-1 👁️"),
            (discord.ActivityType.listening, "tiếng cười của Denia 🎵")
        ]
        self.status_idx = 0

    async def setup_hook(self):
        print("=" * 60)
        print("  DeniaGPT đã đăng nhập với tên: " + str(self.user))
        print("  Chủ nhân: Lux Cipher")
        print("  Model: " + DISPLAY_MODEL)
        print("  Sở thích: Ngắm Denia trong Wuthering Waves")
        print("  Queue system: Đã kích hoạt")
        print("  Memory system: Đã kích hoạt")
        print("  Ping system: Đã kích hoạt")
        print("  File upload: Đã kích hoạt")
        print("  File reader: Đã kích hoạt")
        print("  Smart split: Đã kích hoạt")
        print("  Reply tracking: Đã kích hoạt")
        print("  Thread support: Đã kích hoạt")
        print("  Welcome/Goodbye: Đã kích hoạt")
        print("  Status rotation: Đã kích hoạt")
        print("  Cooldown: Đã kích hoạt")
        print("  Sticker response: Đã kích hoạt")
        print("  Voice updates: Đã kích hoạt")
        print("  API Rotation: Đã kích hoạt (" + str(len(API_KEYS)) + " keys)")
        print("  Trigger words: " + str(len(TRIGGER_WORDS)) + " từ")
        print("  Owner IDs: " + str(OWNER_IDS))
        print("=" * 60)
        self.status_rotation.start()

    def cog_unload(self):
        self.status_rotation.cancel()

    @tasks.loop(minutes=10)
    async def status_rotation(self):
        self.status_idx = (self.status_idx + 1) % len(self.status_list)
        act_type, act_name = self.status_list[self.status_idx]
        await self.change_presence(
            activity=discord.Activity(type=act_type, name=act_name),
            status=discord.Status.online
        )

    async def process_queue(self):
        async with self.queue_lock:
            if self.processing or not self.msg_queue:
                return
            self.processing = True
        try:
            while self.msg_queue:
                item = self.msg_queue.popleft()
                msg = item[0]
                ch = item[1]
                orig = item[2] if len(item) > 2 else None
                try:
                    await self.handle_message(msg, ch, orig)
                except Exception as e:
                    print("Lỗi xử lý message: " + str(e))
                await asyncio.sleep(0.5)
        finally:
            async with self.queue_lock:
                self.processing = False

    async def handle_message(self, message, channel, original_msg=None):
        content = message.content.strip() if message.content else ""
        author = message.author
        is_owner = (author.id in OWNER_IDS)
        attachments = message.attachments if hasattr(message, 'attachments') else []
        stickers = message.stickers if hasattr(message, 'stickers') else []
        referenced = message.reference if hasattr(message, 'reference') else None

        if not content and not attachments and not stickers:
            return

        # Cooldown check
        now_ts = time.time()
        u_id = str(author.id)
        if u_id in user_cooldown:
            if now_ts - user_cooldown[u_id] < COOLDOWN_SECONDS:
                return
        user_cooldown[u_id] = now_ts

        # Save nickname
        if hasattr(author, 'display_name'):
            user_nicknames[u_id] = author.display_name

        async with channel.typing():
            try:
                now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
                time_str = now.strftime("%d/%m/%Y %H:%M:%S")
                user_name = author.display_name
                guild_name = channel.guild.name if hasattr(channel, 'guild') and channel.guild else "DM"
                channel_name = channel.name if hasattr(channel, 'name') else "DM"
                sys_prompt = build_system_prompt(
                    is_owner=is_owner, 
                    user_name=user_name, 
                    current_time=time_str,
                    guild_name=guild_name,
                    channel_name=channel_name
                )

                messages = [{"role": "system", "content": sys_prompt}]

                # Channel memory
                ch_id = str(channel.id)
                for past in channel_memory[ch_id]:
                    messages.append(past)

                # User memory
                for past in user_memory[u_id]:
                    messages.append(past)

                # Build user content with context
                user_content = content

                # Handle reply context
                if referenced and referenced.message_id:
                    try:
                        ref_msg = await channel.fetch_message(referenced.message_id)
                        if ref_msg:
                            ref_author = ref_msg.author.display_name
                            ref_text = ref_msg.content[:500] if ref_msg.content else "[media]"
                            user_content = "[Reply to " + ref_author + ": " + ref_text + "]\n" + user_content
                    except:
                        pass

                # Handle stickers
                if stickers:
                    for st in stickers:
                        user_content += "\n[Sticker: " + st.name + " from " + st.url + "]"

                # Read attachments
                if attachments:
                    for att in attachments:
                        file_text, err = await read_attachment(att)
                        if err:
                            user_content += "\n[File: " + att.filename + "] - " + err
                        elif file_text:
                            lang = detect_code_lang(file_text) or "text"
                            snippet = file_text[:3000]
                            if len(file_text) > 3000:
                                snippet += "\n... [file còn " + str(len(file_text) - 3000) + " ký tự nữa]"
                            user_content += "\n[File: " + att.filename + " (" + lang + ")]\n```\n" + snippet + "\n```"

                messages.append({"role": "user", "content": user_content})

                # Realistic typing delay
                typing_delay = min(4.0, max(0.5, len(user_content) * 0.006 + random.uniform(0.2, 0.8)))
                await asyncio.sleep(typing_delay)

                # API call with rotation
                reply = None
                last_error = None
                for attempt in range(len(API_KEYS)):
                    try:
                        client = api_manager.get_client()
                        resp = client.chat.completions.create(
                            model=MODEL,
                            messages=messages,
                            temperature=0.8,
                            max_tokens=2000,
                            stream=False
                        )
                        reply = resp.choices[0].message.content
                        break
                    except Exception as e:
                        last_error = str(e)
                        print("[API Key " + str(api_manager.current_key_index() + 1) + "] Lỗi: " + last_error)
                        api_manager.rotate()
                        await asyncio.sleep(1)

                if not reply or not reply.strip():
                    err_msg = "Hmm mình chưa nghĩ ra câu trả lời á, để mình hỏi chủ nhân Lux Cipher nha! 😅"
                    if last_error:
                        err_msg += " (Lỗi API: " + last_error[:100] + ")"
                    sent = await channel.send(err_msg)
                    if original_msg and hasattr(original_msg, 'add_reaction'):
                        await original_msg.add_reaction('⚠️')
                    return

                # Save memory
                channel_memory[ch_id].append({"role": "user", "content": user_content})
                channel_memory[ch_id].append({"role": "assistant", "content": reply})
                user_memory[u_id].append({"role": "user", "content": user_content})
                user_memory[u_id].append({"role": "assistant", "content": reply})

                # Parse mentions
                guild = channel.guild if hasattr(channel, 'guild') else None
                if guild:
                    reply = parse_mentions(reply, guild)

                # File upload handling
                file_blocks = extract_code_blocks(reply)
                should_upload = is_file_request(content) and len(file_blocks) > 0

                sent_messages = []
                if should_upload:
                    for idx, (code_text, ext, lang) in enumerate(file_blocks):
                        if not code_text.strip():
                            continue
                        filename = "deniagpt_" + lang + "_" + str(idx + 1) + "." + ext
                        data = io.BytesIO(code_text.encode("utf-8"))
                        file = discord.File(data, filename=filename)
                        ping = "<@" + str(author.id) + "> đây là file " + lang + " của bạn nè! 📸✨"
                        sent = await channel.send(ping, file=file)
                        sent_messages.append(sent)

                    text_only = re.sub(r"```(?:[\w+]+)?\n?[\s\S]*?```", "", reply).strip()
                    if text_only and len(text_only) > 0:
                        chunks = smart_split(text_only)
                        for chunk in chunks:
                            if chunk.strip():
                                sent = await channel.send(chunk)
                                sent_messages.append(sent)
                    elif not file_blocks:
                        sent = await channel.send("Mình đã tạo file rồi nè! 📸✨")
                        sent_messages.append(sent)
                else:
                    chunks = smart_split(reply)
                    for i, chunk in enumerate(chunks):
                        if i > 0:
                            await asyncio.sleep(min(1.5, len(chunk) * 0.02))
                        if chunk.strip():
                            sent = await channel.send(chunk)
                            sent_messages.append(sent)

                # Store bot reply for edit tracking
                if original_msg and sent_messages:
                    bot_replies[original_msg.id] = sent_messages[0]

                # Sentiment-aware reactions
                if original_msg and hasattr(original_msg, 'add_reaction'):
                    lower_reply = reply.lower()
                    if '😭' in reply or 'buồn' in lower_reply or 'sad' in lower_reply or 'khóc' in lower_reply:
                        await original_msg.add_reaction('😢')
                    elif '🔥' in reply or 'fire' in lower_reply or 'slay' in lower_reply or 'đỉnh' in lower_reply:
                        await original_msg.add_reaction('🔥')
                    elif '💕' in reply or 'love' in lower_reply or 'thích' in lower_reply or 'yêu' in lower_reply:
                        await original_msg.add_reaction('💕')
                    elif 'code' in lower_reply or '```' in reply:
                        await original_msg.add_reaction('🖥️')
                    elif 'denia' in lower_reply or 'wuwa' in lower_reply or 'wuthering' in lower_reply:
                        await original_msg.add_reaction('🫧')
                    elif 'cười' in lower_reply or 'lol' in lower_reply or 'lmao' in lower_reply or '😂' in reply:
                        await original_msg.add_reaction('😂')
                    elif 'tức' in lower_reply or 'giận' in lower_reply or 'angry' in lower_reply:
                        await original_msg.add_reaction('😤')
                    elif 'ngạc nhiên' in lower_reply or 'wow' in lower_reply or 'ôi' in lower_reply:
                        await original_msg.add_reaction('😲')
                    elif 'ngủ' in lower_reply or 'buồn ngủ' in lower_reply or 'sleep' in lower_reply:
                        await original_msg.add_reaction('😴')
                    elif 'code' in lower_reply or 'lập trình' in lower_reply or 'python' in lower_reply or 'javascript' in lower_reply:
                        await original_msg.add_reaction('💻')
                    else:
                        await original_msg.add_reaction('✨')

            except Exception as e:
                err_msg = "DeniaGPT xin lỗi, có lỗi xảy ra: " + str(e)
                for oid in OWNER_IDS:
                    err_msg += "\n<@" + str(oid) + "> Chủ nhân ơi, em gặp lỗi rồi! 😭"
                try:
                    sent = await channel.send(err_msg)
                    await asyncio.sleep(10)
                    await sent.delete()
                except:
                    pass

    async def on_ready(self):
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="Denia trong Wuthering Waves | Chủ nhân: Lux Cipher"
            ),
            status=discord.Status.online
        )

    async def on_message(self, message):
        if message.author.bot:
            return

        # Skip if no content and no attachments/stickers
        has_content = bool(message.content and message.content.strip())
        has_attach = bool(message.attachments)
        has_stickers = bool(message.stickers)
        if not has_content and not has_attach and not has_stickers:
            return

        # Check if should respond
        is_mentioned = self.user.mentioned_in(message)
        is_dm = isinstance(message.channel, discord.DMChannel)

        if not should_respond(message.content or "", is_mentioned, is_dm):
            # Still process commands
            await self.process_commands(message)
            return

        # Sticker-only response
        if not has_content and has_stickers and not has_attach:
            sticker_names = [s.name for s in message.stickers]
            sticker_msg = "<@" + str(message.author.id) + "> Ooh sticker " + ", ".join(sticker_names) + " đáng yêu quá! 🫧✨"
            await message.channel.send(sticker_msg)
            return

        # Add to queue
        self.msg_queue.append((message, message.channel, message))
        await self.process_queue()

        # Process commands after AI response
        await self.process_commands(message)

    async def on_member_join(self, member):
        if member.bot:
            return
        welcome_ch = None
        for ch in member.guild.text_channels:
            if any(x in ch.name.lower() for x in ["welcome", "chao", "greet", "lobby", "main", "general", "chung", "chat"]):
                if ch.permissions_for(member.guild.me).send_messages:
                    welcome_ch = ch
                    break
        if welcome_ch:
            msg = "Chào mừng <@" + str(member.id) + "> đến với server! 🎉✨ Mình là DeniaGPT, bot AI dễ thương của chủ nhân Lux Cipher. Nếu cần gì cứ gọi mình nha! 📸💕"
            await welcome_ch.send(msg)

    async def on_member_remove(self, member):
        if member.bot:
            return
        for ch in member.guild.text_channels:
            if any(x in ch.name.lower() for x in ["general", "chat", "chung", "talk", "main", "lobby", "goodbye", "tam-biet"]):
                if ch.permissions_for(member.guild.me).send_messages:
                    await ch.send("<@" + str(member.id) + "> đã rời đi... 😢 Chúc bạn may mắn và hẹn gặp lại nha! Surprised to see me? I told you we would meet again. 🫧💕")
                    break

    async def on_voice_state_update(self, member, before, after):
        if member.bot:
            return
        if before.channel is None and after.channel is not None:
            for ch in member.guild.text_channels:
                if any(x in ch.name.lower() for x in ["general", "chat", "chung", "talk", "main", "lobby"]):
                    if ch.permissions_for(member.guild.me).send_messages:
                        msgs = [
                            "<@" + str(member.id) + "> vào voice rồi nè! 🎤✨ Đang chuẩn bị hát karaoke hay gì á? 😆",
                            "<@" + str(member.id) + "> join voice kìa! 🎧💕 Có chỗ cho mình không?",
                            "A lô! <@" + str(member.id) + "> đã xuất hiện ở voice channel! 📸🔥"
                        ]
                        await ch.send(random.choice(msgs))
                        break
        elif before.channel is not None and after.channel is None:
            for ch in member.guild.text_channels:
                if any(x in ch.name.lower() for x in ["general", "chat", "chung", "talk", "main", "lobby"]):
                    if ch.permissions_for(member.guild.me).send_messages:
                        msgs = [
                            "<@" + str(member.id) + "> rời voice rồi... 😴 Ngủ gật giống Denia trong giờ học luôn!",
                            "<@" + str(member.id) + "> bye bye voice! 🫧 Hẹn gặp lại nha!",
                            "Voice channel vắng đi một người... <@" + str(member.id) + "> đi đâu rồi? 📸"
                        ]
                        await ch.send(random.choice(msgs))
                        break

    async def on_message_edit(self, before, after):
        if before.author.bot:
            return
        if before.content != after.content:
            # If bot replied to original message, can edit too
            if before.id in bot_replies:
                # Re-process edited message
                self.msg_queue.append((after, after.channel, after))
                await self.process_queue()

    async def on_reaction_add(self, reaction, user):
        if user.bot:
            return
        # Bot can react to reactions sometimes
        if random.random() < 0.05:  # 5% chance
            emojis = ['🫧', '✨', '💕', '📸', '🔥', '😂']
            try:
                await reaction.message.add_reaction(random.choice(emojis))
            except:
                pass

# ==================== BOT INSTANCE ====================
bot = DeniaGPTBot()

# ==================== COMMANDS ====================
@bot.command(name='status')
async def status_cmd(ctx):
    """Hiển thị uptime, model, ping của bot"""
    uptime_seconds = int(time.time() - bot.start_time)
    days = uptime_seconds // 86400
    hours = (uptime_seconds % 86400) // 3600
    minutes = (uptime_seconds % 3600) // 60
    seconds = uptime_seconds % 60

    uptime_str = ""
    if days > 0:
        uptime_str += f"{days}d "
    if hours > 0:
        uptime_str += f"{hours}h "
    if minutes > 0:
        uptime_str += f"{minutes}m "
    uptime_str += f"{seconds}s"

    # Calculate ping
    start = time.time()
    msg = await ctx.send("Đang đo ping...")
    end = time.time()
    ping_ms = round((end - start) * 1000, 2)

    embed = discord.Embed(
        title="📊 DeniaGPT Status",
        color=discord.Color.pink()
    )
    embed.add_field(name="🤖 Model", value=DISPLAY_MODEL, inline=True)
    embed.add_field(name="⏱️ Uptime", value=uptime_str, inline=True)
    embed.add_field(name="🏓 Ping", value=f"{ping_ms}ms", inline=True)
    embed.add_field(name="🔑 API Keys", value=f"{len(API_KEYS)} keys active", inline=True)
    embed.add_field(name="💾 Memory", value=f"User: {len(user_memory)} | Channel: {len(channel_memory)}", inline=True)
    embed.add_field(name="📡 Gateway", value=f"{round(bot.latency * 1000, 2)}ms", inline=True)
    embed.set_footer(text=f"DeniaGPT v3.0 | Chủ nhân: {OWNER_NAME}")

    await msg.edit(content=None, embed=embed)

@bot.command(name='ping')
async def ping_cmd(ctx, member: discord.Member = None):
    """Ping một member hoặc chính mình"""
    if member is None:
        member = ctx.author
    await ctx.send(f"<@{member.id}> Hỡi! Có người gọi bạn nè! 📸✨ DeniaGPT xin chào!")

@bot.command(name='pingeveryone')
@commands.has_permissions(mention_everyone=True)
async def ping_everyone_cmd(ctx, *, message_text=""):
    """Ping @everyone (cần quyền)"""
    text = message_text if message_text else "Mọi người ơi! 📸✨"
    await ctx.send(f"@everyone {text}")

@bot.command(name='pinghere')
@commands.has_permissions(mention_everyone=True)
async def ping_here_cmd(ctx, *, message_text=""):
    """Ping @here (cần quyền)"""
    text = message_text if message_text else "Ai online không nè! 🫧✨"
    await ctx.send(f"@here {text}")

@bot.command(name='createchannel')
@commands.has_permissions(manage_channels=True)
async def create_channel_cmd(ctx, channel_type: str = "text", *, name: str):
    """Tạo kênh mới (text/voice)"""
    name = name.replace(" ", "-")
    guild = ctx.guild
    if channel_type.lower() in ["text", "t"]:
        ch = await guild.create_text_channel(name)
        await ctx.send(f"✅ Đã tạo text channel <#{ch.id}> nè! 📸")
    elif channel_type.lower() in ["voice", "v"]:
        ch = await guild.create_voice_channel(name)
        await ctx.send(f"✅ Đã tạo voice channel {ch.name} nè! 🎤")
    else:
        await ctx.send("❌ Type phải là 'text' hoặc 'voice' á!")

@bot.command(name='createthread')
@commands.has_permissions(create_public_threads=True)
async def create_thread_cmd(ctx, *, name: str):
    """Tạo thread mới trong channel hiện tại"""
    thread = await ctx.channel.create_thread(name=name, type=discord.ChannelType.public_thread)
    await ctx.send(f"✅ Đã tạo thread <#{thread.id}> nè! 🧵✨")

@bot.command(name='kick')
@commands.has_permissions(kick_members=True)
async def kick_cmd(ctx, member: discord.Member, *, reason=""):
    """Kick member khỏi server"""
    await member.kick(reason=reason)
    await ctx.send(f"👢 Đã kick {member.mention} khỏi server! Lý do: {reason if reason else 'Không có lý do'} 😤")

@bot.command(name='ban')
@commands.has_permissions(ban_members=True)
async def ban_cmd(ctx, member: discord.Member, *, reason=""):
    """Ban member khỏi server"""
    await member.ban(reason=reason)
    await ctx.send(f"🔨 Đã ban {member.mention} khỏi server! Lý do: {reason if reason else 'Không có lý do'} 😤")

@bot.command(name='clear')
@commands.has_permissions(manage_messages=True)
async def clear_cmd(ctx, amount: int = 10):
    """Xóa tin nhắn (mặc định 10)"""
    if amount > 100:
        amount = 100
    deleted = await ctx.channel.purge(limit=amount + 1)
    msg = await ctx.send(f"🧹 Đã xóa {len(deleted)-1} tin nhắn nè! ✨")
    await asyncio.sleep(3)
    await msg.delete()

@bot.command(name='say')
async def say_cmd(ctx, *, text: str):
    """Bot nói thay bạn"""
    await ctx.message.delete()
    await ctx.send(text)

@bot.command(name='embed')
async def embed_cmd(ctx, *, text: str):
    """Tạo embed message"""
    embed = discord.Embed(
        description=text,
        color=discord.Color.pink(),
        timestamp=datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)
    )
    embed.set_author(name=ctx.author.display_name, icon_url=ctx.author.display_avatar.url if ctx.author.display_avatar else None)
    embed.set_footer(text=f"DeniaGPT | {OWNER_NAME}")
    await ctx.send(embed=embed)

@bot.command(name='avatar')
async def avatar_cmd(ctx, member: discord.Member = None):
    """Hiển thị avatar của member"""
    if member is None:
        member = ctx.author
    embed = discord.Embed(title=f"Avatar của {member.display_name}", color=discord.Color.pink())
    embed.set_image(url=member.display_avatar.url)
    await ctx.send(embed=embed)

@bot.command(name='serverinfo')
async def serverinfo_cmd(ctx):
    """Hiển thị thông tin server"""
    guild = ctx.guild
    embed = discord.Embed(title=f"📊 {guild.name}", color=discord.Color.pink())
    embed.add_field(name="👥 Members", value=guild.member_count, inline=True)
    embed.add_field(name="👑 Owner", value=f"<@{guild.owner_id}>", inline=True)
    embed.add_field(name="📅 Created", value=guild.created_at.strftime("%d/%m/%Y"), inline=True)
    embed.add_field(name="💬 Channels", value=len(guild.channels), inline=True)
    embed.add_field(name="🎭 Roles", value=len(guild.roles), inline=True)
    embed.add_field(name="🌍 Region", value=str(guild.preferred_locale), inline=True)
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    await ctx.send(embed=embed)

@bot.command(name='userinfo')
async def userinfo_cmd(ctx, member: discord.Member = None):
    """Hiển thị thông tin user"""
    if member is None:
        member = ctx.author
    embed = discord.Embed(title=f"👤 {member.display_name}", color=discord.Color.pink())
    embed.add_field(name="🆔 ID", value=member.id, inline=True)
    embed.add_field(name="📅 Joined", value=member.joined_at.strftime("%d/%m/%Y") if member.joined_at else "N/A", inline=True)
    embed.add_field(name="🎂 Created", value=member.created_at.strftime("%d/%m/%Y"), inline=True)
    embed.add_field(name="🎭 Roles", value=", ".join([r.name for r in member.roles[1:]]) if len(member.roles) > 1 else "None", inline=False)
    if member.display_avatar:
        embed.set_thumbnail(url=member.display_avatar.url)
    await ctx.send(embed=embed)

@bot.command(name='remind')
async def remind_cmd(ctx, seconds: int, *, reminder: str):
    """Nhắc nhở sau X giây"""
    await ctx.send(f"⏰ Okie! Mình sẽ nhắc bạn sau {seconds} giây nha! 📸")
    await asyncio.sleep(seconds)
    await ctx.send(f"⏰ <@{ctx.author.id}> Nhắc nhở: {reminder} ✨")


@bot.command(name='uptime')
async def uptime_cmd(ctx):
    """Hiển thị thời gian bot đã chạy"""
    uptime_seconds = int(time.time() - bot.start_time)
    days = uptime_seconds // 86400
    hours = (uptime_seconds % 86400) // 3600
    minutes = (uptime_seconds % 3600) // 60
    seconds = uptime_seconds % 60
    uptime_str = ""
    if days > 0:
        uptime_str += f"{days}d "
    if hours > 0:
        uptime_str += f"{hours}h "
    if minutes > 0:
        uptime_str += f"{minutes}m "
    uptime_str += f"{seconds}s"
    await ctx.send(f"⏱️ DeniaGPT đã online được **{uptime_str}** nè! 🫧✨")

@bot.command(name='model')
async def model_cmd(ctx):
    """Hiển thị model AI đang dùng"""
    embed = discord.Embed(
        title="🤖 AI Model Info",
        color=discord.Color.pink()
    )
    embed.add_field(name="Display Model", value=DISPLAY_MODEL, inline=False)
    embed.add_field(name="Backend Model", value=MODEL, inline=False)
    embed.add_field(name="API Base", value=OPENAI_BASE_URL, inline=False)
    embed.add_field(name="Active Key", value=f"Key #{api_manager.current_key_index() + 1}/{len(API_KEYS)}", inline=False)
    embed.set_footer(text=f"DeniaGPT | {OWNER_NAME}")
    await ctx.send(embed=embed)

@bot.command(name='memory')
async def memory_cmd(ctx):
    """Hiển thị thông tin bộ nhớ"""
    embed = discord.Embed(
        title="💾 Memory Status",
        color=discord.Color.pink()
    )
    embed.add_field(name="User Memories", value=len(user_memory), inline=True)
    embed.add_field(name="Channel Memories", value=len(channel_memory), inline=True)
    embed.add_field(name="User Cooldowns", value=len(user_cooldown), inline=True)
    embed.add_field(name="Bot Replies Tracked", value=len(bot_replies), inline=True)
    embed.set_footer(text=f"DeniaGPT | {OWNER_NAME}")
    await ctx.send(embed=embed)

@bot.command(name='help')
async def help_cmd(ctx):
    """Hiển thị danh sách lệnh"""
    embed = discord.Embed(
        title="📚 DeniaGPT Commands",
        description="Tất cả lệnh prefix bằng `!!` nha!",
        color=discord.Color.pink()
    )
    embed.add_field(name="🤖 General", value="`!!status` - Uptime, model, ping\n`!!ping [@user]` - Ping member\n`!!uptime` - Thời gian online\n`!!model` - Thông tin AI model\n`!!memory` - Trạng thái bộ nhớ", inline=False)
    embed.add_field(name="💬 Chat", value="`!!say <text>` - Bot nói thay\n`!!embed <text>` - Tạo embed\n`!!pingeveryone <text>` - Ping @everyone\n`!!pinghere <text>` - Ping @here", inline=False)
    embed.add_field(name="🔧 Moderation", value="`!!kick @user [reason]` - Kick member\n`!!ban @user [reason]` - Ban member\n`!!clear [amount]` - Xóa tin nhắn", inline=False)
    embed.add_field(name="📁 Channel", value="`!!createchannel <text/voice> <name>` - Tạo kênh\n`!!createthread <name>` - Tạo thread", inline=False)
    embed.add_field(name="👤 Info", value="`!!avatar [@user]` - Xem avatar\n`!!serverinfo` - Thông tin server\n`!!userinfo [@user]` - Thông tin user", inline=False)
    embed.add_field(name="⏰ Utility", value="`!!remind <seconds> <text>` - Nhắc nhở", inline=False)
    embed.set_footer(text=f"DeniaGPT v3.0 | Chủ nhân: {OWNER_NAME}")
    await ctx.send(embed=embed)

# Error handlers
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bạn không có quyền dùng lệnh này á! 😤")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"❌ Thiếu tham số rồi! Dùng: `!!{ctx.command.name} {ctx.command.signature}`")
    elif isinstance(error, commands.MemberNotFound):
        await ctx.send("❌ Không tìm thấy member đó á! 🤔")
    elif isinstance(error, commands.ChannelNotFound):
        await ctx.send("❌ Không tìm thấy channel đó á! 🤔")
    elif isinstance(error, commands.CommandNotFound):
        pass
    else:
        print(f"Command error: {error}")
        await ctx.send(f"❌ Có lỗi xảy ra: {str(error)[:100]}")

# ==================== MAIN ====================
if __name__ == '__main__':
    print("╔" + "═" * 58 + "╗")
    print("║" + " " * 15 + "KHỞI ĐỘNG DENIAGPT v3.0" + " " * 18 + "║")
    print("║" + " " * 58 + "║")
    print("║" + " " * 5 + "Bot Discord AI con gái siêu cấp đáng yêu" + " " * 12 + "║")
    print("║" + " " * 8 + "Thích Denia trong Wuthering Waves" + " " * 16 + "║")
    print("║" + " " * 12 + "Chủ nhân: Lux Cipher" + " " * 25 + "║")
    print("╚" + "═" * 58 + "╝")
    print("\nĐang kết nối đến Discord...")
    try:
        bot.run(DISCORD_TOKEN)
    except discord.LoginFailure as e:
        print("❌ Lỗi đăng nhập Discord: Token không hợp lệ!")
        print(str(e))
    except Exception as e:
        print("❌ Lỗi khởi động: " + str(e))
        raise
