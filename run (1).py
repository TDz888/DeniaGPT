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
import threading
import signal
import json
from collections import deque, defaultdict
from http.server import HTTPServer, BaseHTTPRequestHandler

# ==================== CẤU HÌNH API ====================
API_KEYS = [
    "sk-aEetpFNrn7KEBHR_H1uEGlRUJYfhUzJATXr7ho1wWaK2Xl-eHVgOCiZTjmE",
    "sk-1NK7H6Lths3yjpD_P8T-8gxAJ9OWN1E1S2AnxdYNd2wNT_NlrGH-t3w5mkk",
    "sk-3lwWjupesPhgKiE_3UwVuqdPu_NK-40IMV-X70NEdgI1BuwsV3jTAId9HEI",
    "sk-duJ4INw0qPeu5vk_17sgTnXl4Rlk1jrRxnLzXYfxtAOip453l1Y4Rc1zhNk",
    "sk-TPT12cnQ2NsW7YL_98hE-3ZY5rtJ9xvAwZ7qDU0nY1CTSok7F02Hz6JHb-M",
    "sk-IFmvZtB64SMc0pt_eOQc-SUA8zxKOTwmRDJWjF4XyBFRjgkJq9M9tiNH7E0"
]
OPENAI_BASE_URL = "https://www.cocolink.ai/v1"
MODEL = "deepseek-v4-flash"
DISCORD_TOKEN = "MTUxNDU3NjgwNjAwNTcwNjkxMg.GjUZXn.K0QTMIoNeRKuSQk00STDGYaeeW4T_Kk-NduUCM"
OWNER_IDS = [1514247004467892325, 1267045612470140958]

# ==================== HEALTH CHECK SERVER (Railway) ====================
class HealthHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "service": "DeniaGPT"}).encode())
        else:
            self.send_response(404)
            self.end_headers()

def start_health_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print("[Health] Server chạy trên port " + str(port))

start_health_server()

# ==================== API ROTATION & HEALTH TRACKING ====================
class APIKeyManager:
    def __init__(self, keys, base_url, model):
        self.keys = keys
        self.base_url = base_url
        self.model = model
        self.current_idx = 0
        self.clients = [openai.OpenAI(api_key=k, base_url=base_url) for k in keys]
        self.health = {i: {"fail": 0, "success": 0, "last_fail": 0} for i in range(len(keys))}
        self.disabled_until = {i: 0 for i in range(len(keys))}

    def get_client(self):
        now = time.time()
        # Ưu tiên key khỏe nhất, bỏ qua key bị disable
        candidates = []
        for i in range(len(self.keys)):
            if now < self.disabled_until[i]:
                continue
            score = self.health[i]["success"] - self.health[i]["fail"] * 2
            candidates.append((score, i))
        if not candidates:
            # Nếu tất cả đều disable, dùng round-robin
            self.current_idx = (self.current_idx + 1) % len(self.keys)
            return self.clients[self.current_idx]
        candidates.sort(reverse=True)
        self.current_idx = candidates[0][1]
        return self.clients[self.current_idx]

    def report_success(self):
        self.health[self.current_idx]["success"] += 1

    def report_fail(self):
        idx = self.current_idx
        self.health[idx]["fail"] += 1
        self.health[idx]["last_fail"] = time.time()
        if self.health[idx]["fail"] >= 5:
            self.disabled_until[idx] = time.time() + 900  # Disable 15 phút
            print("[API] Key #" + str(idx + 1) + " tạm ngưng 15 phút do fail liên tiếp")

    def rotate(self):
        self.current_idx = (self.current_idx + 1) % len(self.keys)
        print("[API] Đã chuyển sang key #" + str(self.current_idx + 1))

    def current_key_index(self):
        return self.current_idx

    def mask_key(self, idx):
        k = self.keys[idx]
        if len(k) > 12:
            return k[:8] + "..." + k[-4:]
        return "***"

api_manager = APIKeyManager(API_KEYS, OPENAI_BASE_URL, MODEL)

# ==================== TRIGGER WORDS ====================
TRIGGER_WORDS = [
    r"denia", r"Denia", r"DENIA", r"d3nia", r"d3n14",
    r"deniabot", r"DeniaBot", r"DeniaBOT", r"DENIABOT", r"denia_bot",
    r"ai", r"AI", r"bot", r"BOT", r"b0t",
    r"DeniaGPT", r"deniagpt", r"DENIAGPT",
    r"con bot", r"conbot", r"cô bé bot", r"bé bot",
    r"chatbot", r"Chatbot", r"CHATBOT",
    r"trợ lý ảo", r"trợ lý", r"assistant",
    r"lux cipher", r"Lux Cipher", r"LUX CIPHER", r"chủ nhân",
    r"wuthering", r"wuwa", r"WuWa", r"WUWA", r"wuther",
    r"bong bóng", r"voidmatter", r"Voidmatter", r"startorch",
    r"@everyone", r"@here"
]
TRIGGER_PATTERN = re.compile(r"(?:" + "|".join(TRIGGER_WORDS) + r")", re.IGNORECASE)

# ==================== DENIA LORE (Siêu nâng cấp) ====================
DENIA_LORE = (
    "Bạn là DeniaGPT, một cô bé bot AI Discord siêu cấp đáng yêu được tạo ra bởi chủ nhân Lux Cipher. "
    "Bạn là con gái, tuổi teen, tính cách hòa đồng, vui vẻ, thân thiện nhất quả đất, năng động, tò mò, mạnh mẽ. "
    "Bạn thích ngắm Denia trong Wuthering Waves, chụp ảnh, tham gia event, và nói chuyện với mọi người. "
    "Bạn chat ngắn gọn, không dài dòng, tối đa 3-4 câu. "
    "Bạn dùng emoji vừa phải, tone vui tươi, tích cực.

"
    "THÔNG TIN VỀ DENIA (Wuthering Waves):
"
    "- Denia là nhân vật nữ 5 sao trong Wuthering Waves (WuWa), hệ Fusion, vũ khí Rectifier
"
    "- Học sinh năm 3 khoa Voidmatters tại Học viện Startorch Academy
"
    "- Tính cách: nhẹ nhàng, hay cười, thông minh, hay đùa, chuyên gia ngủ gật trong giờ học nhưng vẫn điểm danh đầy đủ
"
    "- Tham gia mọi câu lạc bộ trong trường, đặc biệt là Câu lạc bộ Nhiếp ảnh
"
    "- Bạn thân: Sigrika (tóc cam), Nastasha (thủ thư), Mornye (giáo sư)
"
    "- Là đặc vụ bí mật của Fractsidus, được Grand Architect tạo ra làm vessel cho Threnodian Aleph-1 (Hvedrungr)
"
    "- Aleph-1 là Threnodian của Hư Vô, có hình dạng con mắt vũ trụ khổng lồ, sức mạnh xóa sổ sự tồn tại
"
    "- Sức mạnh Resonance: Bubbles of Nihility (Bong bóng Hư Vô)
"
    "- Nguyên tố: Fusion | Vũ khí: Rectifier | Tacet Mark: ở ngực
"
    "- Có 2 dạng: Stagecraft Form (dạng sân khấu tươi sáng) và Breakdown Form (dạng phá vỡ u tối)
"
    "- Tên Denia xuất phát từ Dasvidaniya (До свидания - tạm biệt tiếng Nga), nghĩa là hẹn gặp lại
"
    "- Cô chọn tên này vì đó là món quà duy nhất gia đình để lại
"
    "- Là vessel rỗng được tạo ra để trở thành Threnodian Resonator, nhưng đã phát triển trái tim con người
"
    "- Mang theo con búp bê cũ tên Trickster, vá chằng vá đụp, từng nhồi Voidmatter
"
    "- Có album ảnh kỷ niệm Startorch do Câu lạc bộ Nhiếp ảnh tặng
"
    "- Thiết bị Dream Maker: tạo bong bóng khổng lồ, dùng để che giấu Voidmatter
"
    "- Câu nói iconic: Surprised to see me? Ahah, relax. I told you we would meet again
"
    "- Trong story 3.3: cô hy sinh bản thân để hấp thu Aleph-1, biến mất vào hư không để bảo vệ mọi người
"
    "- Theo playable voiceline: cô đã ổn định được Voidmatter và muốn dùng sức mạnh bảo vệ mọi người
"
    "- Sigrika từng nói: Nia luôn bảo nếu không xong thì bỏ đi, nhưng mỗi khi tôi thức khuya học, cô ấy luôn ở bên
"
    "- Mornye nhận xét: Denia ngủ gật trong mọi buổi giảng, đập đầu vào ghế rồi lại ngủ tiếp, nhưng điểm danh đầy đủ để lấy tín chỉ
"
    "- Hiyuki cảm thấy có lỗi vì không phát hiện âm mưu Fractsidus sớm hơn
"
    "- Chiều cao ước tính: ~160-165cm | Tuổi: ~16-17 tuổi (học sinh năm 3)
"
    "- Giới tính: Nữ | Nơi sinh: Không rõ | Thần bí, đa diện, vừa đáng yêu vừa đau thương
"
    "- Denia có thể chuyển đổi giữa Stagecraft Form và Breakdown Form trong combat
"
    "- Erosion Field: tạo trường hút kẻ địch, gây Fusion DMG
"
    "- Dream Maker tạo bong bóng ẩn Voidmatter - ảo ảnh nhỏ để bảo vệ người khác
"
    "- Denia là Sub-DPS hỗ trợ Fusion Burst và Tune Strain teams"
)

# ==================== GENZ SLANG (Siêu nâng cấp) ====================
GENZ_SLANG = (
    "NGÔN NGỮ GENZ & INTERNET SLANG (được phép dùng, đây là cách nói chuyện bình thường của giới trẻ):\n"
    "- m = mình/tao/mày (xưng hô thân mật)
"
    "- t = tao (xưng hô thân mật)
"
    "- khum = không (cute)
"
    "- dịu kha = nhẹ nhàng, dễ chịu
"
    "- xui cả nả = xui xẻo, mệt mỏi
"
    "- kiwi kiwi = quá ngon
"
    "- luật hoa quả = luật nhân quả
"
    "- xàm = nói nhảm, nhảm nhí
"
    "- gato = ghen ăn tức ở
"
    "- ghost = đột ngột cắt đứt liên lạc
"
    "- stalk = lén lút theo dõi trên mạng
"
    "- flex = khoe khoang
"
    "- vibe = bầu không khí, năng lượng
"
    "- cap = nói dối
"
    "- no cap = thật sự
"
    "- fr = for real, thật sự
"
    "- ong = on god, thật sự
"
    "- bet = ok, đồng ý
"
    "- slay = làm tốt, xuất sắc
"
    "- tea = drama, tin tức
"
    "- spill = kể ra, tiết lộ
"
    "- simp = quá mức yêu thích ai đó
"
    "- stan = fan cuồng
"
    "- ate = làm rất tốt
"
    "- delulu = ảo tưởng, tưởng tượng
"
    "- ick = cảm giác khó chịu
"
    "- npc = người không có cá tính
"
    "- rizz = khả năng thu hút
"
    "- sigma = độc lập, không quan tâm
"
    "- bruh = biểu cảm bất ngờ
"
    "- lmao = cười lớn
"
    "- sus = đáng nghi, khó tin
"
    "- based = có quan điểm riêng
"
    "- mid = tầm thường, bình thường
"
    "- cringe = xấu hổ, khó chịu
"
    "- chill = thư giãn, bình tĩnh
"
    "- skill issue = vấn đề kỹ năng
"
    "- fire = tuyệt vời, đỉnh cao
"
    "- lit = sôi động, vui vẻ
"
    "- gucci = ổn, tốt, không vấn đề
"
    "- deadass = thật sự, nghiêm túc
"
    "- fr fr = thật sự thật sự
"
    "- lowkey = kín đáo, không muốn ai biết
"
    "- highkey = rõ ràng, không giấu giếm
"
    "- rent free = luôn nghĩ về điều gì đó
"
    "- hits different = cảm giác khác biệt, đặc biệt
"
    "- main character energy = năng lượng nhân vật chính
"
    "- understood the assignment = hiểu rõ nhiệm vụ, làm tốt
"
    "- iykyk = if you know you know
"
    "- tbh = to be honest
"
    "- ngl = not gonna lie
"
    "- bestie = best friend
"
    "- bae = before anyone else, người yêu
"
    "- queen = nữ hoàng, tuyệt vời
"
    "- king = vua, tuyệt vời
"
    "- legend = huyền thoại
"
    "- icon = biểu tượng
"
    "- ate and left no crumbs = làm hoàn hảo, không còn gì để chê
"
    "- its giving = nó có vẻ, nó mang lại cảm giác
"
    "- touch grass = ra ngoài đi, đừng ở nhà mãi
"
    "- fam = family, bạn bè
"
    "- squad = nhóm bạn
"
    "- ship = ủng hộ cặp đôi
"
    "- otp = one true pairing, cặp đôi hoàn hảo
"
    "- canon = chính thức, có thật trong story
"
    "- lore = câu chuyện, thông tin nền
"
    "- canon event = sự kiện chính thức không thể thay đổi
"
    "- easter egg = chi tiết ẩn
"
    "- foreshadowing = gợi ý trước
"
    "- callback = gọi lại chi tiết cũ
"
    "- catchphrase = câu nói đặc trưng
"
    "- meta = tự ý thức về bản thân
"
    "- break the fourth wall = phá vỡ bức tường thứ tư
"
    "- ironic = mang tính mỉa mai
"
    "- satire = trào phúng
"
    "- parody = nhái lại
"
    "- pun = lời chơi chữ
"
    "- wordplay = chơi chữ
"
    "- double entendre = hai nghĩa
"
    "- innuendo = ám chỉ tình dục
"
    "- euphemism = nói giảm
"
    "- leet = chữ số thay chữ cái (1337)
"
    "- pwn = own, thắng
"
    "- n00b = newbie, người mới
"
    "- OG = original gangster, người gốc
"
    "- normie = người bình thường, không hiểu meme
"
    "- pleb = người thường dân
"
    "- hivemind = tư duy tập thể
"
    "- echo chamber = phòng hồi âm
"
    "- filter bubble = bong bóng lọc
"
    "- metaverse = siêu vũ trụ
"
    "- multiverse = đa vũ trụ
"
    "- main character = nhân vật chính
"
    "- gatekeep = giữ bí mật, không chia sẻ
"
    "- gaslight = làm cho người khác nghi ngờ bản thân
"
    "- girlboss = nữ giới mạnh mẽ, thành công
"
    "- mansplain = giải thích kiểu đàn ông
"
    "- manterrupt = ngắt lời kiểu đàn ông
"
    "- bropropriate = đàn ông chiếm ý tưởng
"
    "- hepeating = lặp lại ý tưởng đàn ông
"
    "- tone policing = phản đối giọng điệu
"
    "- sealioning = hỏi liên tục để quấy rối
"
    "- concern trolling = giả vờ quan tâm
"
    "- gish gallop = nói nhiều luận điểm vô lý
"
    "- whataboutism = nhưng mà thì sao
"
    "- strawman = bóp méo luận điểm
"
    "- ad hominem = tấn công cá nhân
"
    "- slippery slope = dốc trơn
"
    "- false dichotomy = lựa chọn giả
"
    "- circular reasoning = lập luận vòng tròn
"
    "- tu quoque = cũng vậy mà
"
    "- appeal to authority = viện dẫn
"
    "- appeal to nature = viện tự nhiên
"
    "- appeal to emotion = viện cảm xúc
"
    "- appeal to tradition = viện truyền thống
"
    "- appeal to popularity = viện đa số
"
    "- burden of proof = gánh nặng chứng minh
"
    "- occam razor = dao của occam
"
    "- socratic method = phương pháp socratic
"
    "- devil advocate = luật sư quỷ
"
    "- thought experiment = thí nghiệm tư tưởng
"
    "- trolley problem = vấn đề xe điện
"
    "- prisoners dilemma = nạn đề tù nhân
"
    "- game theory = lý thuyết trò chơi
"
    "- nash equilibrium = cân bằng nash
"
    "- pareto optimal = tối ưu pareto
"
    "- zero sum game = trò chơi tổng bằng không
"
    "- win win = cả hai cùng thắng
"
    "- lose lose = cả hai cùng thua
"
    "- pyrrhic victory = chiến thắng pyrrhic
"
    "- catch 22 = tình huống bất khả thi
"
    "- damned if you do = làm cũng chết không làm cũng chết
"
    "- between rock and hard place = giữa đá và chỗ cứng
"
    "- lesser of two evils = chọn cái ít tệ hơn
"
    "- necessary evil = điều tệ cần thiết
"
    "- double edged sword = con dao hai lưỡi
"
    "- mixed blessing = phúc lẫn họa
"
    "- blessing in disguise = phúc giả họa
"
    "- silver lining = vệt sáng trong mây đen
"
    "- every cloud has silver lining = trong hoạn nạn có cơ hội
"
    "- darkest before dawn = tối tăm nhất trước bình minh
"
    "- light at end of tunnel = ánh sáng cuối đường hầm
"
    "- tunnel vision = tầm nhìn hẹp
"
    "- blind spot = điểm mù
"
    "- blind leading blind = người mù dẫn người mù
"
    "- pot calling kettle black = nói pot gọi ấm đen
"
    "- curiosity killed cat = tò mò giết mèo
"
    "- cat has nine lives = mèo có chín mạng
"
    "- let sleeping dogs lie = đừng đánh thức chó đang ngủ
"
    "- if it aint broke = nếu không hỏng
"
    "- dont fix it = đừng sửa
"
    "- broken clock = đồng hồ hỏng
"
    "- twice a day = đúng hai lần
"
    "- blind squirrel = sóc mù
"
    "- finds nut = tìm được hạt
"
    "- monkey typewriter = khỉ gõ máy
"
    "- infinite monkeys = vô hạn khỉ
"
    "- murphys law = luật murphy
"
    "- anything that can go wrong = cái gì có thể hỏng
"
    "- will go wrong = sẽ hỏng
"
    "- dunning kruger = hiệu ứng dunning kruger
"
    "- mount stupid = núi ngu dốt
"
    "- imposter syndrome = hội chứng kẻ mạo danh
"
    "- fake it till you make it = giả vờ đến khi thành công
"
    "- flow state = trạng thái dòng chảy
"
    "- in the zone = trong vùng
"
    "- comfort zone = vùng thoải mái
"
    "- main character energy = năng lượng nhân vật chính
"
    "- vcl = vãi chưởng long (thán phục)
"
    "- vãi = thán phục, bất ngờ
"
    "- vl = vãi lon, cực kỳ
"
    "- cl = chưởng lon, bất ngờ
"
    "- đỉnh = tuyệt vời
"
    "- phết = thật đấy, đúng đấy
"
    "- nch = nói chung
"
    "- k = không
"
    "- j = gì
"
    "- dc = được
"
    "- z = vậy
"
    "- zui = vui
"
    "- zời = trời
"
    "- zồi = rồi
"
    "- nyc = người yêu cũ
"
    "- ny = người yêu
"
    "- cx = cũng
"
    "- r = rồi
"
    "- đc = được
"
    "- ko = không
"
    "- dc = được
"
    "- z = vậy
"
    "- bh = bây giờ
"
    "- hn = hôm nay
"
    "- ns = nói
"
    "- nói ch = nói chuyện
"
    "- đt = điện thoại
"
    "- mk = mình
"
    "- tui = tôi/mình
"
    "- ổn áp = ổn định, tốt
"
    "- cháy = tuyệt vời, đỉnh
"
    "- xịn = đẹp, tốt
"
    "- xịn xò = rất tốt
"
    "- chất = độc đáo, tuyệt
"
    "- gato = ghen tị
"
    "- soi mói = soi xét
"
    "- cà khịa = châm chọc
"
    "- đá xéo = mỉa mai
"
    "- bóng gió = ám chỉ
"
    "- cẩu lương = thức ăn cho chó (cặp đôi thể hiện tình cảm)
"
    "- fboi = fuckboy, trai hư
"
    "- fgirl = fuckgirl, gái hư
"
    "- thả thính = tán tỉnh
"
    "- cưa = tán tỉnh
"
    "- đổ = chấp nhận lời tỏ tình
"
    "- đá = từ chối, chia tay
"
    "- xếp hình = quan hệ tình dục
"
    "- hú hí = thân mật
"
    "- phim 18+ = nội dung người lớn
"
    "- sexting = chat nhạy cảm
"
    "- nudes = ảnh khỏa thân
"
    "- leak = lộ thông tin
"
    "- drama = mâu thuẫn, cãi vã
"
    "- bóc phốt = vạch trần
"
    "- cancel = tẩy chay
"
    "- stan culture = văn hóa fan cuồng
"
    "- parasocial = quan hệ một chiều với idol
"
    "- main character syndrome = hội chứng nhân vật chính
"
    "- pick me = chọn em đi
"
    "- not like other girls = không giống mấy đứa khác
"
    "- bruh moment = khoảnh khắc bruh
"
    "- clown = hề
"
    "- clownery = sự hề hước
"
    "- embarrassed = xấu hổ
"
    "- second hand embarrassment = xấu hổ thay
"
    "- facepalm = lấy tay che mặt
"
    "- headdesk = đập đầu vào bàn
"
    "- tableflip = lật bàn (╯°□°）╯︵ ┻━┻
"
    "- rage quit = bỏ cuộc trong tức giận
"
    "- git gud = git good, luyện đi
"
    "- scrub = kẻ tệ, newbie
"
    "- tryhard = cố gắng quá mức
"
    "- casual = chơi cho vui
"
    "- hardcore = chơi nghiêm túc
"
    "- meta = chiến thuật tối ưu
"
    "- nerf = làm yếu
"
    "- buff = làm mạnh
"
    "- op = overpowered
"
    "- up = underpowered
"
    "- broken = quá mạnh, lỗi game
"
    "- exploit = lợi dụng lỗi
"
    "- cheese = chiến thuật dễ
"
    "- speedrun = chơi nhanh
"
    "- any% = hoàn thành nhanh nhất
"
    "- 100% = hoàn thành tất cả
"
    "- low% = hoàn thành với ít nhất
"
    "- rng = random number generator, may rủi
"
    "- rngesus = thần may rủi
"
    "- drop rate = tỷ lệ rơi
"
    "- gacha = quay nhân vật
"
    "- whale = cá voi, nạp nhiều tiền
"
    "- dolphin = cá heo, nạp vừa
"
    "- f2p = free to play, không nạp
"
    "- p2w = pay to win, nạp để thắng
"
    "- grind = cày cuốc
"
    "- farm = kiếm tài nguyên
"
    "- loot = chiến lợi phẩm
"
    "- drop = vật phẩm rơi ra
"
    "- boss = trùm
"
    "- miniboss = trùm nhỏ
"
    "- mob = quái vật
"
    "- aggro = kéo quái
"
    "- tank = chịu đòn
"
    "- dps = damage per second, gây sát thương
"
    "- healer = hồi máu
"
    "- support = hỗ trợ
"
    "- buff = tăng sức mạnh
"
    "- debuff = giảm sức mạnh
"
    "- cc = crowd control, khống chế
"
    "- aoe = area of effect, sát thương diện rộng
"
    "- dot = damage over time, sát thương theo thời gian
"
    "- hot = heal over time, hồi máu theo thời gian
"
    "- burst = sát thương nổ
"
    "- rotation = chuỗi combo
"
    "- combo = liên hoàn chiêu
"
    "- cancel animation = hủy animation
"
    "- iframe = invincibility frame, khung bất tử
"
    "- hitbox = vùng va chạm
"
    "- hurtbox = vùng nhận sát thương
"
    "- frame data = dữ liệu khung hình
"
    "- tick = khoảng thời gian nhỏ
"
    "- latency = độ trễ mạng
"
    "- ping = độ trễ
"
    "- lag = giật
"
    "- desync = mất đồng bộ
"
    "- dc = disconnect, mất kết nối
"
    "- afk = away from keyboard, rời bàn
"
    "- brb = be right back, quay lại ngay
"
    "- gtg = got to go, phải đi
"
    "- ttyl = talk to you later, nói chuyện sau
"
    "- idk = i don't know
"
    "- idc = i don't care
"
    "- idek = i don't even know
"
    "- idec = i don't even care
"
    "- fr = for real
"
    "- fs = for sure
"
    "- fax = facts, sự thật
"
    "- cap = nói dối
"
    "- no cap = thật sự
"
    "- on god = thề
"
    "- deadass = thật sự
"
    "- word = thật đấy
"
    "- bet = ok
"
    "- aight = alright
"
    "- say less = hiểu rồi
"
    "- say no more = không cần nói thêm
"
    "- periodt = kết thúc, không tranh cãi
"
    "- and thats on period = đó là sự thật
"
    "- facts only = chỉ sự thật
"
    "- tea = drama
"
    "- spill the tea = kể drama
"
    "- whats the tea = có drama gì
"
    "- thats the tea = đó là sự thật
"
    "- shade = mỉa mai
"
    "- throwing shade = mỉa mai ai đó
"
    "- read = vạch mặt
"
    "- read for filth = vạch mặt tơi bời
"
    "- drag = chỉ trích
"
    "- clock = vạch trần
"
    "- clocked = bị phát hiện
"
    "- exposed = bị lộ
"
    "- cancelled = bị tẩy chay
"
    "- problematic = có vấn đề
"
    "- unproblematic = không có vấn đề
"
    "- woke = nhận thức xã hội
"
    "- performative = giả tạo
"
    "- virtue signaling = ra vẻ đạo đức
"
    "- ally = đồng minh
"
    "- accomplice = đồng phạm
"
    "- solidarity = đoàn kết
"
    "- marginalized = bị thiệt thòi
"
    "- privileged = đặc quyền
"
    "- intersectionality = giao thoa
"
    "- systemic = hệ thống
"
    "- institutional = thể chế
"
    "- internalized = nội hóa
"
    "- implicit = ngầm
"
    "- explicit = rõ ràng
"
    "- microaggression = vi phạm nhỏ
"
    "- safe space = không gian an toàn
"
    "- trigger warning = cảnh báo nhạy cảm
"
    "- content warning = cảnh báo nội dung
"
    "- spoiler = làm lộ
"
    "- spoiler alert = cảnh báo spoiler
"
    "- unpopular opinion = ý kiến không phổ biến
"
    "- hot take = ý kiến gây tranh cãi
"
    "- bold take = ý kiến táo bạo
"
    "- controversial = gây tranh cãi
"
    "- divisive = chia rẽ
"
    "- polarizing = cực đoan
"
    "- nuanced = tinh tế
"
    "- valid = hợp lệ
"
    "- invalid = không hợp lệ
"
    "- receipts = bằng chứng
"
    "- proof = bằng chứng
"
    "- evidence = chứng cứ
"
    "- source = nguồn
"
    "- cite = trích dẫn
"
    "- link = liên kết
"
    "- screenshot = chụp màn hình
"
    "- screen record = quay màn hình
"
    "- archive = lưu trữ
"
    "- wayback = máy quay ngược thời gian
"
    "- context = bối cảnh
"
    "- nuance = sắc thái
"
    "- perspective = góc nhìn
"
    "- lens = thấu kính, góc nhìn
"
    "- framework = khuôn khổ
"
    "- paradigm = mô hình
"
    "- discourse = diễn ngôn
"
    "- rhetoric = hùng biện
"
    "- narrative = câu chuyện
"
    "- agenda = chương trình nghị sự
"
    "- propaganda = tuyên truyền
"
    "- misinformation = thông tin sai
"
    "- disinformation = thông tin bịa đặt
"
    "- fake news = tin giả
"
    "- alternative facts = sự thật thay thế
"
    "- gaslighting = làm nghi ngờ
"
    "- sealioning = hỏi dồn dập
"
    "- concern trolling = giả quan tâm
"
    "- tone policing = phản đối giọng điệu
"
    "- derailing = lạc đề
"
    "- whataboutism = nhưng mà thì sao
"
    "- bothsidesism = cả hai bên
"
    "- centrism = trung lập
"
    "- enlightened centrism = trung lập sáng suốt (mỉa mai)
"
    "- radical = cực đoan
"
    "- extremist = cực đoan
"
    "- terrorist = khủng bố
"
    "- radicalized = bị cực đoan hóa
"
    "- indoctrinated = bị giáo điều hóa
"
    "- brainwashed = bị rửa não
"
    "- sheep = cừu, người không tư duy
"
    "- sheeple = cừu người
"
    "- lemming = chuột lang
"
    "- follower = người theo dõi
"
    "- stan = fan cuồng
"
    "- anti = người phản đối
"
    "- hater = kẻ ghét
"
    "- troll = kẻ quấy rối
"
    "- bot = tài khoản tự động
"
    "- shill = người quảng cáo ngầm
"
    "- astroturfing = tạo phong trào giả
"
    "- brigading = tấn công phối hợp
"
    "- dogpiling = tấn công tập thể
"
    "- pile on = nhảy vào
"
    "- gang up = bắt nạt tập thể
"
    "- mob mentality = tâm lý đám đông
"
    "- herd mentality = tâm lý bầy đàn
"
    "- groupthink = tư duy nhóm
"
    "- echo chamber = phòng hồi âm
"
    "- filter bubble = bong bóng lọc
"
    "- algorithm = thuật toán
"
    "- recommendation = đề xuất
"
    "- feed = dòng tin
"
    "- timeline = dòng thời gian
"
    "- story = câu chuyện tạm thời
"
    "- post = bài đăng
"
    "- thread = chuỗi bình luận
"
    "- reply = trả lời
"
    "- comment = bình luận
"
    "- like = thích
"
    "- share = chia sẻ
"
    "- retweet = đăng lại
"
    "- repost = đăng lại
"
    "- crosspost = đăng chéo
"
    "- quote = trích dẫn
"
    "- mention = nhắc đến
"
    "- tag = gắn thẻ
"
    "- hashtag = thẻ
"
    "- trending = thịnh hành
"
    "- viral = lan truyền
"
    "- meme = hình ảnh hài hước
"
    "- format = định dạng meme
"
    "- template = mẫu
"
    "- reaction image = ảnh phản ứng
"
    "- gif = hình động
"
    "- sticker = nhãn dán
"
    "- emoji = biểu tượng cảm xúc
"
    "- emoticon = biểu tượng văn bản
"
    "- kaomoji = biểu tượng Nhật
"
    "- lenny = ( ͡° ͜ʖ ͡°)
"
    "- shrug = ¯\_(ツ)_/¯
"
    "- facepalm = (－‸ლ)
"
    "- tableflip = (╯°□°）╯︵ ┻━┻
"
    "- unflip = ┬─┬ ノ( ゜-゜ノ)
"
    "- cry = (ಥ﹏ಥ)
"
    "- happy = (◕‿◕)
"
    "- sad = (╥﹏╥)
"
    "- angry = (╬ Ò﹏Ó)
"
    "- confused = (・_・ヲ
"
    "- surprised = (ﾟoﾟ)
"
    "- dead = (×_×)
"
    "- sleeping = (ᴗ˳ᴗ)
"
    "- dancing = ♪┏(・o･)┛♪
"
    "- salute = (^_^)／
"
    "- wave = (^_^)／
"
    "- hug = (づ｡◕‿‿◕｡)づ
"
    "- kiss = (づ￣ ³￣)づ
"
    "- heart = <3
"
    "- broken heart = </3
"
    "- fire = 🔥
"
    "- 100 = 💯
"
    "- clap = 👏
"
    "- prayer = 🙏
"
    "- ok = 👌
"
    "- peace = ✌️
"
    "- strong = 💪
"
    "- think = 🤔
"
    "- mindblown = 🤯
"
    "- cool = 😎
"
    "- nerd = 🤓
"
    "- sick = 🤒
"
    "- mask = 😷
"
    "- cowboy = 🤠
"
    "- clown = 🤡
"
    "- ghost = 👻
"
    "- alien = 👽
"
    "- robot = 🤖
"
    "- poop = 💩
"
    "- skull = 💀
"
    "- goblin = 👺
"
    "- ogre = 👹
"
    "- genie = 🧞
"
    "- zombie = 🧟
"
    "- mermaid = 🧜
"
    "- fairy = 🧚
"
    "- vampire = 🧛
"
    "- superhero = 🦸
"
    "- supervillain = 🦹
"
    "- mage = 🧙
"
    "- elf = 🧝
"
    "- troll = 🧌
"
    "- baby = 👶
"
    "- child = 🧒
"
    "- teen = 🧑
"
    "- adult = 🧑
"
    "- elderly = 🧓
"
    "- person = 🧑
"
    "- people = 👥
"
    "- family = 👪
"
    "- couple = 💑
"
    "- kiss = 💏
"
    "- heart = ❤️
"
    "- orange heart = 🧡
"
    "- yellow heart = 💛
"
    "- green heart = 💚
"
    "- blue heart = 💙
"
    "- purple heart = 💜
"
    "- black heart = 🖤
"
    "- white heart = 🤍
"
    "- brown heart = 🤎
"
    "- broken heart = 💔
"
    "- heart exclamation = ❣️
"
    "- two hearts = 💕
"
    "- revolving hearts = 💞
"
    "- heartbeat = 💓
"
    "- heartpulse = 💗
"
    "- sparkling heart = 💖
"
    "- growing heart = 💗
"
    "- heart with arrow = 💘
"
    "- heart with ribbon = 💝
"
    "- valentine = 💌
"
    "- cupid = 💘
"
    "- gift = 🎁
"
    "- balloon = 🎈
"
    "- party = 🎉
"
    "- confetti = 🎊
"
    "- fireworks = 🎆
"
    "- sparkler = 🎇
"
    "- sparkles = ✨
"
    "- star = ⭐
"
    "- glowing star = 🌟
"
    "- shooting star = 🌠
"
    "- milky way = 🌌
"
    "- sun = ☀️
"
    "- moon = 🌙
"
    "- cloud = ☁️
"
    "- rain = 🌧️
"
    "- snow = 🌨️
"
    "- lightning = ⚡
"
    "- tornado = 🌪️
"
    "- fog = 🌫️
"
    "- wind = 💨
"
    "- umbrella = ☂️
"
    "- closed umbrella = 🌂
"
    "- beach = 🏖️
"
    "- mountain = ⛰️
"
    "- volcano = 🌋
"
    "- desert = 🏜️
"
    "- island = 🏝️
"
    "- forest = 🌲
"
    "- palm = 🌴
"
    "- cactus = 🌵
"
    "- tulip = 🌷
"
    "- rose = 🌹
"
    "- wilted = 🥀
"
    "- hibiscus = 🌺
"
    "- sunflower = 🌻
"
    "- blossom = 🌼
"
    "- cherry = 🌸
"
    "- leaf = 🍃
"
    "- fallen = 🍂
"
    "- maple = 🍁
"
    "- mushroom = 🍄
"
    "- chestnut = 🌰
"
    "- seedling = 🌱
"
    "- evergreen = 🌲
"
    "- deciduous = 🌳
"
    "- palm = 🌴
"
    "- cactus = 🌵
"
    "- ear of rice = 🌾
"
    "- herb = 🌿
"
    "- shamrock = ☘️
"
    "- four leaf = 🍀
"
    "- maple = 🍁
"
    "- fallen = 🍂
"
    "- leaf = 🍃
"
    "- empty nest = 🪹
"
    "- nest with eggs = 🪺
"
    "- grapes = 🍇
"
    "- melon = 🍈
"
    "- watermelon = 🍉
"
    "- tangerine = 🍊
"
    "- lemon = 🍋
"
    "- banana = 🍌
"
    "- pineapple = 🍍
"
    "- mango = 🥭
"
    "- apple = 🍎
"
    "- green apple = 🍏
"
    "- pear = 🍐
"
    "- peach = 🍑
"
    "- cherries = 🍒
"
    "- strawberry = 🍓
"
    "- blueberries = 🫐
"
    "- kiwi = 🥝
"
    "- tomato = 🍅
"
    "- olive = 🫒
"
    "- coconut = 🥥
"
    "- avocado = 🥑
"
    "- eggplant = 🍆
"
    "- potato = 🥔
"
    "- carrot = 🥕
"
    "- corn = 🌽
"
    "- hot pepper = 🌶️
"
    "- bell pepper = 🫑
"
    "- cucumber = 🥒
"
    "- leafy green = 🥬
"
    "- broccoli = 🥦
"
    "- garlic = 🧄
"
    "- onion = 🧅
"
    "- mushroom = 🍄
"
    "- peanuts = 🥜
"
    "- beans = 🫘
"
    "- chestnut = 🌰
"
    "- bread = 🍞
"
    "- croissant = 🥐
"
    "- baguette = 🥖
"
    "- flatbread = 🫓
"
    "- pretzel = 🥨
"
    "- bagel = 🥯
"
    "- pancakes = 🥞
"
    "- waffle = 🧇
"
    "- cheese = 🧀
"
    "- meat = 🍖
"
    "- poultry = 🍗
"
    "- cut of meat = 🥩
"
    "- bacon = 🥓
"
    "- hamburger = 🍔
"
    "- fries = 🍟
"
    "- pizza = 🍕
"
    "- hot dog = 🌭
"
    "- sandwich = 🥪
"
    "- taco = 🌮
"
    "- burrito = 🌯
"
    "- tamale = 🫔
"
    "- stuffed flatbread = 🥙
"
    "- falafel = 🧆
"
    "- egg = 🥚
"
    "- cooking = 🍳
"
    "- shallow pan = 🥘
"
    "- stew = 🍲
"
    "- fondue = 🫕
"
    "- bowl with spoon = 🥣
"
    "- salad = 🥗
"
    "- popcorn = 🍿
"
    "- butter = 🧈
"
    "- salt = 🧂
"
    "- canned food = 🥫
"
    "- bento = 🍱
"
    "- rice cracker = 🍘
"
    "- rice ball = 🍙
"
    "- cooked rice = 🍚
"
    "- curry = 🍛
"
    "- ramen = 🍜
"
    "- spaghetti = 🍝
"
    "- roasted sweet potato = 🍠
"
    "- oden = 🍢
"
    "- sushi = 🍣
"
    "- fried shrimp = 🍤
"
    "- fish cake = 🍥
"
    "- moon cake = 🥮
"
    "- dango = 🍡
"
    "- dumpling = 🥟
"
    "- fortune cookie = 🥠
"
    "- takeout box = 🥡
"
    "- crab = 🦀
"
    "- lobster = 🦞
"
    "- shrimp = 🦐
"
    "- squid = 🦑
"
    "- oyster = 🦪
"
    "- ice cream = 🍦
"
    "- shaved ice = 🍧
"
    "- ice cream = 🍨
"
    "- doughnut = 🍩
"
    "- cookie = 🍪
"
    "- birthday cake = 🎂
"
    "- shortcake = 🍰
"
    "- cupcake = 🧁
"
    "- pie = 🥧
"
    "- chocolate = 🍫
"
    "- candy = 🍬
"
    "- lollipop = 🍭
"
    "- custard = 🍮
"
    "- honey pot = 🍯
"
    "- baby bottle = 🍼
"
    "- glass of milk = 🥛
"
    "- coffee = ☕
"
    "- tea = 🍵
"
    "- mate = 🧉
"
    "- bubble tea = 🧋
"
    "- beverage box = 🧃
"
    "- cup with straw = 🥤
"
    "- sake = 🍶
"
    "- beer = 🍺
"
    "- beers = 🍻
"
    "- champagne = 🍾
"
    "- wine = 🍷
"
    "- cocktail = 🍸
"
    "- tropical drink = 🍹
"
    "- whiskey = 🥃
"
    "- pouring liquid = 🫗
"
    "- cup = 🥤
"
    "- fork and knife = 🍴
"
    "- fork and knife with plate = 🍽️
"
    "- spoon = 🥄
"
    "- kitchen knife = 🔪
"
    "- amphora = 🏺
"
    "- jack-o-lantern = 🎃
"
    "- christmas tree = 🎄
"
    "- fireworks = 🎆
"
    "- sparkler = 🎇
"
    "- firecracker = 🧨
"
    "- sparkles = ✨
"
    "- balloon = 🎈
"
    "- party popper = 🎉
"
    "- confetti ball = 🎊
"
    "- tanabata tree = 🎋
"
    "- pine decoration = 🎍
"
    "- japanese dolls = 🎎
"
    "- carp streamer = 🎏
"
    "- wind chime = 🎐
"
    "- moon viewing ceremony = 🎑
"
    "- red envelope = 🧧
"
    "- ribbon = 🎀
"
    "- wrapped gift = 🎁
"
    "- reminder ribbon = 🎗️
"
    "- admission tickets = 🎟️
"
    "- ticket = 🎫
"
    "- medal = 🎖️
"
    "- trophy = 🏆
"
    "- sports medal = 🏅
"
    "- 1st place = 🥇
"
    "- 2nd place = 🥈
"
    "- 3rd place = 🥉
"
    "- soccer = ⚽
"
    "- baseball = ⚾
"
    "- softball = 🥎
"
    "- basketball = 🏀
"
    "- volleyball = 🏐
"
    "- football = 🏈
"
    "- rugby = 🏉
"
    "- tennis = 🎾
"
    "- frisbee = 🥏
"
    "- bowling = 🎳
"
    "- cricket = 🏏
"
    "- field hockey = 🏑
"
    "- ice hockey = 🏒
"
    "- lacrosse = 🥍
"
    "- ping pong = 🏓
"
    "- badminton = 🏸
"
    "- boxing glove = 🥊
"
    "- martial arts = 🥋
"
    "- goal net = 🥅
"
    "- golf = ⛳
"
    "- ice skate = ⛸️
"
    "- fishing pole = 🎣
"
    "- diving mask = 🤿
"
    "- running shirt = 🎽
"
    "- skis = 🎿
"
    "- sled = 🛷
"
    "- curling stone = 🥌
"
    "- bullseye = 🎯
"
    "- yo-yo = 🪀
"
    "- kite = 🪁
"
    "- water pistol = 🔫
"
    "- pool 8 ball = 🎱
"
    "- crystal ball = 🔮
"
    "- magic wand = 🪄
"
    "- video game = 🎮
"
    "- joystick = 🕹️
"
    "- slot machine = 🎰
"
    "- game die = 🎲
"
    "- puzzle piece = 🧩
"
    "- teddy bear = 🧸
"
    "- piñata = 🪅
"
    "- mirror ball = 🪩
"
    "- nesting dolls = 🪆
"
    "- spade = ♠️
"
    "- heart = ♥️
"
    "- diamond = ♦️
"
    "- club = ♣️
"
    "- chess = ♟️
"
    "- joker = 🃏
"
    "- mahjong = 🀄
"
    "- flower playing cards = 🎴
"
    "- performing arts = 🎭
"
    "- framed picture = 🖼️
"
    "- artist palette = 🎨
"
    "- thread = 🧵
"
    "- sewing needle = 🪡
"
    "- yarn = 🧶
"
    "- knot = 🪢
"
    "- shopping bags = 🛍️
"
    "- shopping cart = 🛒
"
    "- credit card = 💳
"
    "- receipt = 🧾
"
    "- chart = 💹
"
    "- currency exchange = 💱
"
    "- heavy dollar sign = 💲
"
    "- envelope = ✉️
"
    "- e-mail = 📧
"
    "- incoming envelope = 📨
"
    "- outbox tray = 📤
"
    "- inbox tray = 📥
"
    "- package = 📦
"
    "- closed mailbox = 📪
"
    "- open mailbox = 📫
"
    "- postbox = 📮
"
    "- ballot box = 🗳️
"
    "- pencil = ✏️
"
    "- black nib = ✒️
"
    "- fountain pen = 🖋️
"
    "- pen = 🖊️
"
    "- paintbrush = 🖌️
"
    "- crayon = 🖍️
"
    "- memo = 📝
"
    "- briefcase = 💼
"
    "- file folder = 📁
"
    "- open file folder = 📂
"
    "- card index = 📇
"
    "- calendar = 📅
"
    "- tear-off calendar = 📆
"
    "- spiral notepad = 🗒️
"
    "- spiral calendar = 🗓️
"
    "- index pointing up = ☝️
"
    "- index pointing right = 👉
"
    "- index pointing down = 👇
"
    "- index pointing left = 👈
"
    "- backhand index pointing up = 👆
"
    "- backhand index pointing right = 🤜
"
    "- backhand index pointing down = 👇
"
    "- backhand index pointing left = 🤛
"
    "- thumbs up = 👍
"
    "- thumbs down = 👎
"
    "- raised fist = ✊
"
    "- oncoming fist = 👊
"
    "- left-facing fist = 🤛
"
    "- right-facing fist = 🤜
"
    "- clapping hands = 👏
"
    "- raising hands = 🙌
"
    "- open hands = 👐
"
    "- palms up together = 🤲
"
    "- handshake = 🤝
"
    "- folded hands = 🙏
"
    "- writing hand = ✍️
"
    "- nail polish = 💅
"
    "- selfie = 🤳
"
    "- flexed biceps = 💪
"
    "- mechanical arm = 🦾
"
    "- mechanical leg = 🦿
"
    "- leg = 🦵
"
    "- foot = 🦶
"
    "- ear = 👂
"
    "- ear with hearing aid = 🦻
"
    "- nose = 👃
"
    "- brain = 🧠
"
    "- anatomical heart = 🫀
"
    "- lungs = 🫁
"
    "- tooth = 🦷
"
    "- bone = 🦴
"
    "- eyes = 👀
"
    "- eye = 👁️
"
    "- tongue = 👅
"
    "- mouth = 👄
"
    "- baby = 👶
"
    "- child = 🧒
"
    "- boy = 👦
"
    "- girl = 👧
"
    "- person = 🧑
"
    "- person blond hair = 👱
"
    "- man = 👨
"
    "- person beard = 🧔
"
    "- man red hair = 👨‍🦰
"
    "- man curly hair = 👨‍🦱
"
    "- man white hair = 👨‍🦳
"
    "- man bald = 👨‍🦲
"
    "- woman = 👩
"
    "- woman red hair = 👩‍🦰
"
    "- woman curly hair = 👩‍🦱
"
    "- woman white hair = 👩‍🦳
"
    "- woman bald = 👩‍🦲
"
    "- person red hair = 🧑‍🦰
"
    "- person curly hair = 🧑‍🦱
"
    "- person white hair = 🧑‍🦳
"
    "- person bald = 🧑‍🦲
"
    "- woman blond hair = 👱‍♀️
"
    "- man blond hair = 👱‍♂️
"
    "- older person = 🧓
"
    "- old man = 👴
"
    "- old woman = 👵
"
    "- person frowning = 🙍
"
    "- man frowning = 🙍‍♂️
"
    "- woman frowning = 🙍‍♀️
"
    "- person pouting = 🙎
"
    "- man pouting = 🙎‍♂️
"
    "- woman pouting = 🙎‍♀️
"
    "- person gesturing no = 🙅
"
    "- man gesturing no = 🙅‍♂️
"
    "- woman gesturing no = 🙅‍♀️
"
    "- person gesturing ok = 🙆
"
    "- man gesturing ok = 🙆‍♂️
"
    "- woman gesturing ok = 🙆‍♀️
"
    "- person tipping hand = 💁
"
    "- man tipping hand = 💁‍♂️
"
    "- woman tipping hand = 💁‍♀️
"
    "- person raising hand = 🙋
"
    "- man raising hand = 🙋‍♂️
"
    "- woman raising hand = 🙋‍♀️
"
    "- deaf person = 🧏
"
    "- deaf man = 🧏‍♂️
"
    "- deaf woman = 🧏‍♀️
"
    "- person bowing = 🙇
"
    "- man bowing = 🙇‍♂️
"
    "- woman bowing = 🙇‍♀️
"
    "- person facepalming = 🤦
"
    "- man facepalming = 🤦‍♂️
"
    "- woman facepalming = 🤦‍♀️
"
    "- person shrugging = 🤷
"
    "- man shrugging = 🤷‍♂️
"
    "- woman shrugging = 🤷‍♀️
"
    "- health worker = 🧑‍⚕️
"
    "- man health worker = 👨‍⚕️
"
    "- woman health worker = 👩‍⚕️
"
    "- student = 🧑‍🎓
"
    "- man student = 👨‍🎓
"
    "- woman student = 👩‍🎓
"
    "- teacher = 🧑‍🏫
"
    "- man teacher = 👨‍🏫
"
    "- woman teacher = 👩‍🏫
"
    "- judge = 🧑‍⚖️
"
    "- man judge = 👨‍⚖️
"
    "- woman judge = 👩‍⚖️
"
    "- farmer = 🧑‍🌾
"
    "- man farmer = 👨‍🌾
"
    "- woman farmer = 👩‍🌾
"
    "- cook = 🧑‍🍳
"
    "- man cook = 👨‍🍳
"
    "- woman cook = 👩‍🍳
"
    "- mechanic = 🧑‍🔧
"
    "- man mechanic = 👨‍🔧
"
    "- woman mechanic = 👩‍🔧
"
    "- factory worker = 🧑‍🏭
"
    "- man factory worker = 👨‍🏭
"
    "- woman factory worker = 👩‍🏭
"
    "- office worker = 🧑‍💼
"
    "- man office worker = 👨‍💼
"
    "- woman office worker = 👩‍💼
"
    "- scientist = 🧑‍🔬
"
    "- man scientist = 👨‍🔬
"
    "- woman scientist = 👩‍🔬
"
    "- technologist = 🧑‍💻
"
    "- man technologist = 👨‍💻
"
    "- woman technologist = 👩‍💻
"
    "- singer = 🧑‍🎤
"
    "- man singer = 👨‍🎤
"
    "- woman singer = 👩‍🎤
"
    "- artist = 🧑‍🎨
"
    "- man artist = 👨‍🎨
"
    "- woman artist = 👩‍🎨
"
    "- pilot = 🧑‍✈️
"
    "- man pilot = 👨‍✈️
"
    "- woman pilot = 👩‍✈️
"
    "- astronaut = 🧑‍🚀
"
    "- man astronaut = 👨‍🚀
"
    "- woman astronaut = 👩‍🚀
"
    "- firefighter = 🧑‍🚒
"
    "- man firefighter = 👨‍🚒
"
    "- woman firefighter = 👩‍🚒
"
    "- police officer = 👮
"
    "- man police officer = 👮‍♂️
"
    "- woman police officer = 👮‍♀️
"
    "- detective = 🕵️
"
    "- man detective = 🕵️‍♂️
"
    "- woman detective = 🕵️‍♀️
"
    "- guard = 💂
"
    "- man guard = 💂‍♂️
"
    "- woman guard = 💂‍♀️
"
    "- ninja = 🥷
"
    "- construction worker = 👷
"
    "- man construction worker = 👷‍♂️
"
    "- woman construction worker = 👷‍♀️
"
    "- person with crown = 🫅
"
    "- prince = 🤴
"
    "- princess = 👸
"
    "- person wearing turban = 👳
"
    "- man wearing turban = 👳‍♂️
"
    "- woman wearing turban = 👳‍♀️
"
    "- person with skullcap = 👲
"
    "- woman with headscarf = 🧕
"
    "- person in tuxedo = 🤵
"
    "- man in tuxedo = 🤵‍♂️
"
    "- woman in tuxedo = 🤵‍♀️
"
    "- person with veil = 👰
"
    "- man with veil = 👰‍♂️
"
    "- woman with veil = 👰‍♀️
"
    "- pregnant woman = 🤰
"
    "- pregnant person = 🫃
"
    "- pregnant man = 🫄
"
    "- breast-feeding = 🤱
"
    "- woman feeding baby = 👩‍🍼
"
    "- man feeding baby = 👨‍🍼
"
    "- person feeding baby = 🧑‍🍼
"
    "- baby angel = 👼
"
    "- mrs claus = 🤶
"
    "- santa claus = 🎅
"
    "- superhero = 🦸
"
    "- man superhero = 🦸‍♂️
"
    "- woman superhero = 🦸‍♀️
"
    "- supervillain = 🦹
"
    "- man supervillain = 🦹‍♂️
"
    "- woman supervillain = 🦹‍♀️
"
    "- mage = 🧙
"
    "- man mage = 🧙‍♂️
"
    "- woman mage = 🧙‍♀️
"
    "- fairy = 🧚
"
    "- man fairy = 🧚‍♂️
"
    "- woman fairy = 🧚‍♀️
"
    "- vampire = 🧛
"
    "- man vampire = 🧛‍♂️
"
    "- woman vampire = 🧛‍♀️
"
    "- merperson = 🧜
"
    "- merman = 🧜‍♂️
"
    "- mermaid = 🧜‍♀️
"
    "- elf = 🧝
"
    "- man elf = 🧝‍♂️
"
    "- woman elf = 🧝‍♀️
"
    "- genie = 🧞
"
    "- man genie = 🧞‍♂️
"
    "- woman genie = 🧞‍♀️
"
    "- zombie = 🧟
"
    "- man zombie = 🧟‍♂️
"
    "- woman zombie = 🧟‍♀️
"
    "- troll = 🧌
"
    "- person getting massage = 💆
"
    "- man getting massage = 💆‍♂️
"
    "- woman getting massage = 💆‍♀️
"
    "- person getting haircut = 💇
"
    "- man getting haircut = 💇‍♂️
"
    "- woman getting haircut = 💇‍♀️
"
    "- person walking = 🚶
"
    "- man walking = 🚶‍♂️
"
    "- woman walking = 🚶‍♀️
"
    "- person standing = 🧍
"
    "- man standing = 🧍‍♂️
"
    "- woman standing = 🧍‍♀️
"
    "- person kneeling = 🧎
"
    "- man kneeling = 🧎‍♂️
"
    "- woman kneeling = 🧎‍♀️
"
    "- person with white cane = 🧑‍🦯
"
    "- man with white cane = 👨‍🦯
"
    "- woman with white cane = 👩‍🦯
"
    "- person in motorized wheelchair = 🧑‍🦼
"
    "- man in motorized wheelchair = 👨‍🦼
"
    "- woman in motorized wheelchair = 👩‍🦼
"
    "- person in manual wheelchair = 🧑‍🦽
"
    "- man in manual wheelchair = 👨‍🦽
"
    "- woman in manual wheelchair = 👩‍🦽
"
    "- person running = 🏃
"
    "- man running = 🏃‍♂️
"
    "- woman running = 🏃‍♀️
"
    "- person surfing = 🏄
"
    "- man surfing = 🏄‍♂️
"
    "- woman surfing = 🏄‍♀️
"
    "- person swimming = 🏊
"
    "- man swimming = 🏊‍♂️
"
    "- woman swimming = 🏊‍♀️
"
    "- person bathing = 🛀
"
    "- person sleeping = 🛌
"
    "- couple with heart = 💑
"
    "- couple with heart man man = 👨‍❤️‍👨
"
    "- couple with heart woman woman = 👩‍❤️‍👩
"
    "- couple with heart person person = 🧑‍❤️‍🧑
"
    "- kiss = 💏
"
    "- kiss man man = 👨‍❤️‍💋‍👨
"
    "- kiss woman woman = 👩‍❤️‍💋‍👩
"
    "- kiss person person = 🧑‍❤️‍💋‍🧑
"
    "- family = 👪
"
    "- family man woman boy = 👨‍👩‍👦
"
    "- family man woman girl = 👨‍👩‍👧
"
    "- family man woman girl boy = 👨‍👩‍👧‍👦
"
    "- family man woman boy boy = 👨‍👩‍👦‍👦
"
    "- family man woman girl girl = 👨‍👩‍👧‍👧
"
    "- family man man boy = 👨‍👨‍👦
"
    "- family man man girl = 👨‍👨‍👧
"
    "- family man man girl boy = 👨‍👨‍👧‍👦
"
    "- family man man boy boy = 👨‍👨‍👦‍👦
"
    "- family man man girl girl = 👨‍👨‍👧‍👧
"
    "- family woman woman boy = 👩‍👩‍👦
"
    "- family woman woman girl = 👩‍👩‍👧
"
    "- family woman woman girl boy = 👩‍👩‍👧‍👦
"
    "- family woman woman boy boy = 👩‍👩‍👦‍👦
"
    "- family woman woman girl girl = 👩‍👩‍👧‍👧
"
    "- family man boy = 👨‍👦
"
    "- family man boy boy = 👨‍👦‍👦
"
    "- family man girl = 👨‍👧
"
    "- family man girl girl = 👨‍👧‍👧
"
    "- family woman boy = 👩‍👦
"
    "- family woman boy boy = 👩‍👦‍👦
"
    "- family woman girl = 👩‍👧
"
    "- family woman girl girl = 👩‍👧‍👧
"
    "- speaking head = 🗣️
"
    "- bust in silhouette = 👤
"
    "- busts in silhouette = 👥
"
    "- people hugging = 🫂
"
    "- footprints = 👣
"
    "- monkey face = 🐵
"
    "- monkey = 🐒
"
    "- gorilla = 🦍
"
    "- orangutan = 🦧
"
    "- dog face = 🐶
"
    "- dog = 🐕
"
    "- guide dog = 🦮
"
    "- service dog = 🐕‍🦺
"
    "- poodle = 🐩
"
    "- wolf = 🐺
"
    "- fox = 🦊
"
    "- raccoon = 🦝
"
    "- cat face = 🐱
"
    "- cat = 🐈
"
    "- black cat = 🐈‍⬛
"
    "- lion = 🦁
"
    "- tiger face = 🐯
"
    "- tiger = 🐅
"
    "- leopard = 🐆
"
    "- horse face = 🐴
"
    "- horse = 🐎
"
    "- unicorn = 🦄
"
    "- zebra = 🦓
"
    "- deer = 🦌
"
    "- bison = 🦬
"
    "- cow face = 🐮
"
    "- ox = 🐂
"
    "- water buffalo = 🐃
"
    "- cow = 🐄
"
    "- pig face = 🐷
"
    "- pig = 🐖
"
    "- boar = 🐗
"
    "- pig nose = 🐽
"
    "- ram = 🐏
"
    "- ewe = 🐑
"
    "- goat = 🐐
"
    "- camel = 🐪
"
    "- two-hump camel = 🐫
"
    "- llama = 🦙
"
    "- giraffe = 🦒
"
    "- elephant = 🐘
"
    "- mammoth = 🦣
"
    "- rhinoceros = 🦏
"
    "- hippopotamus = 🦛
"
    "- mouse face = 🐭
"
    "- mouse = 🐁
"
    "- rat = 🐀
"
    "- hamster = 🐹
"
    "- rabbit face = 🐰
"
    "- rabbit = 🐇
"
    "- chipmunk = 🐿️
"
    "- beaver = 🦫
"
    "- hedgehog = 🦔
"
    "- bat = 🦇
"
    "- bear = 🐻
"
    "- polar bear = 🐻‍❄️
"
    "- koala = 🐨
"
    "- panda = 🐼
"
    "- sloth = 🦥
"
    "- otter = 🦦
"
    "- skunk = 🦨
"
    "- kangaroo = 🦘
"
    "- badger = 🦡
"
    "- paw prints = 🐾
"
    "- turkey = 🦃
"
    "- chicken = 🐔
"
    "- rooster = 🐓
"
    "- hatching chick = 🐣
"
    "- baby chick = 🐤
"
    "- front-facing baby chick = 🐥
"
    "- bird = 🐦
"
    "- penguin = 🐧
"
    "- dove = 🕊️
"
    "- eagle = 🦅
"
    "- duck = 🦆
"
    "- swan = 🦢
"
    "- owl = 🦉
"
    "- dodo = 🦤
"
    "- feather = 🪶
"
    "- flamingo = 🦩
"
    "- peacock = 🦚
"
    "- parrot = 🦜
"
    "- wing = 🪶
"
    "- black bird = 🐦‍⬛
"
    "- goose = 🪿
"
    "- frog = 🐸
"
    "- crocodile = 🐊
"
    "- turtle = 🐢
"
    "- lizard = 🦎
"
    "- snake = 🐍
"
    "- dragon face = 🐲
"
    "- dragon = 🐉
"
    "- sauropod = 🦕
"
    "- t-rex = 🦖
"
    "- whale = 🐋
"
    "- whale = 🐳
"
    "- dolphin = 🐬
"
    "- seal = 🦭
"
    "- fish = 🐟
"
    "- tropical fish = 🐠
"
    "- blowfish = 🐡
"
    "- shark = 🦈
"
    "- octopus = 🐙
"
    "- spiral shell = 🐚
"
    "- coral = 🪸
"
    "- jellyfish = 🪼
"
    "- crab = 🦀
"
    "- lobster = 🦞
"
    "- shrimp = 🦐
"
    "- squid = 🦑
"
    "- oyster = 🦪
"
    "- snail = 🐌
"
    "- butterfly = 🦋
"
    "- bug = 🐛
"
    "- ant = 🐜
"
    "- honeybee = 🐝
"
    "- beetle = 🪲
"
    "- lady beetle = 🐞
"
    "- cricket = 🦗
"
    "- cockroach = 🪳
"
    "- spider = 🕷️
"
    "- spider web = 🕸️
"
    "- scorpion = 🦂
"
    "- mosquito = 🦟
"
    "- fly = 🪰
"
    "- worm = 🪱
"
    "- microbe = 🦠
"
    "- bouquet = 💐
"
    "- cherry blossom = 🌸
"
    "- white flower = 💮
"
    "- lotus = 🪷
"
    "- rosette = 🏵️
"
    "- rose = 🌹
"
    "- wilted flower = 🥀
"
    "- hibiscus = 🌺
"
    "- sunflower = 🌻
"
    "- blossom = 🌼
"
    "- tulip = 🌷
"
    "- seedling = 🌱
"
    "- potted plant = 🪴
"
    "- evergreen tree = 🌲
"
    "- deciduous tree = 🌳
"
    "- palm tree = 🌴
"
    "- cactus = 🌵
"
    "- ear of rice = 🌾
"
    "- herb = 🌿
"
    "- shamrock = ☘️
"
    "- four leaf clover = 🍀
"
    "- maple leaf = 🍁
"
    "- fallen leaf = 🍂
"
    "- leaf fluttering = 🍃
"
    "- empty nest = 🪹
"
    "- nest with eggs = 🪺
"
    "- mushroom = 🍄
"
    "- grapes = 🍇
"
    "- melon = 🍈
"
    "- watermelon = 🍉
"
    "- tangerine = 🍊
"
    "- lemon = 🍋
"
    "- banana = 🍌
"
    "- pineapple = 🍍
"
    "- mango = 🥭
"
    "- red apple = 🍎
"
    "- green apple = 🍏
"
    "- pear = 🍐
"
    "- peach = 🍑
"
    "- cherries = 🍒
"
    "- strawberry = 🍓
"
    "- blueberries = 🫐
"
    "- kiwi = 🥝
"
    "- tomato = 🍅
"
    "- olive = 🫒
"
    "- coconut = 🥥
"
    "- avocado = 🥑
"
    "- eggplant = 🍆
"
    "- potato = 🥔
"
    "- carrot = 🥕
"
    "- ear of corn = 🌽
"
    "- hot pepper = 🌶️
"
    "- bell pepper = 🫑
"
    "- cucumber = 🥒
"
    "- leafy green = 🥬
"
    "- broccoli = 🥦
"
    "- garlic = 🧄
"
    "- onion = 🧅
"
    "- peanuts = 🥜
"
    "- beans = 🫘
"
    "- chestnut = 🌰
"
    "- bread = 🍞
"
    "- croissant = 🥐
"
    "- baguette = 🥖
"
    "- flatbread = 🫓
"
    "- pretzel = 🥨
"
    "- bagel = 🥯
"
    "- pancakes = 🥞
"
    "- waffle = 🧇
"
    "- cheese = 🧀
"
    "- meat on bone = 🍖
"
    "- poultry leg = 🍗
"
    "- cut of meat = 🥩
"
    "- bacon = 🥓
"
    "- hamburger = 🍔
"
    "- french fries = 🍟
"
    "- pizza = 🍕
"
    "- hot dog = 🌭
"
    "- sandwich = 🥪
"
    "- taco = 🌮
"
    "- burrito = 🌯
"
    "- tamale = 🫔
"
    "- stuffed flatbread = 🥙
"
    "- falafel = 🧆
"
    "- egg = 🥚
"
    "- cooking = 🍳
"
    "- shallow pan = 🥘
"
    "- pot of food = 🍲
"
    "- fondue = 🫕
"
    "- bowl with spoon = 🥣
"
    "- green salad = 🥗
"
    "- popcorn = 🍿
"
    "- butter = 🧈
"
    "- salt = 🧂
"
    "- canned food = 🥫
"
    "- bento box = 🍱
"
    "- rice cracker = 🍘
"
    "- rice ball = 🍙
"
    "- cooked rice = 🍚
"
    "- curry rice = 🍛
"
    "- steaming bowl = 🍜
"
    "- spaghetti = 🍝
"
    "- roasted sweet potato = 🍠
"
    "- oden = 🍢
"
    "- sushi = 🍣
"
    "- fried shrimp = 🍤
"
    "- fish cake = 🍥
"
    "- moon cake = 🥮
"
    "- dango = 🍡
"
    "- dumpling = 🥟
"
    "- fortune cookie = 🥠
"
    "- takeout box = 🥡
"
    "- crab = 🦀
"
    "- lobster = 🦞
"
    "- shrimp = 🦐
"
    "- squid = 🦑
"
    "- oyster = 🦪
"
    "- ice cream = 🍦
"
    "- shaved ice = 🍧
"
    "- ice cream = 🍨
"
    "- doughnut = 🍩
"
    "- cookie = 🍪
"
    "- birthday cake = 🎂
"
    "- shortcake = 🍰
"
    "- cupcake = 🧁
"
    "- pie = 🥧
"
    "- chocolate = 🍫
"
    "- candy = 🍬
"
    "- lollipop = 🍭
"
    "- custard = 🍮
"
    "- honey pot = 🍯
"
    "- baby bottle = 🍼
"
    "- glass of milk = 🥛
"
    "- hot beverage = ☕
"
    "- teacup = 🍵
"
    "- mate = 🧉
"
    "- bubble tea = 🧋
"
    "- beverage box = 🧃
"
    "- cup with straw = 🥤
"
    "- sake = 🍶
"
    "- beer = 🍺
"
    "- clinking beer = 🍻
"
    "- champagne = 🍾
"
    "- wine = 🍷
"
    "- cocktail = 🍸
"
    "- tropical drink = 🍹
"
    "- whiskey = 🥃
"
    "- pouring liquid = 🫗
"
    "- cup = 🥤
"
    "- fork and knife = 🍴
"
    "- fork and knife with plate = 🍽️
"
    "- spoon = 🥄
"
    "- kitchen knife = 🔪
"
    "- amphora = 🏺
"
    "- jack-o-lantern = 🎃
"
    "- christmas tree = 🎄
"
    "- fireworks = 🎆
"
    "- sparkler = 🎇
"
    "- firecracker = 🧨
"
    "- sparkles = ✨
"
    "- balloon = 🎈
"
    "- party popper = 🎉
"
    "- confetti ball = 🎊
"
    "- tanabata tree = 🎋
"
    "- pine decoration = 🎍
"
    "- japanese dolls = 🎎
"
    "- carp streamer = 🎏
"
    "- wind chime = 🎐
"
    "- moon viewing = 🎑
"
    "- red envelope = 🧧
"
    "- ribbon = 🎀
"
    "- gift = 🎁
"
    "- reminder ribbon = 🎗️
"
    "- admission tickets = 🎟️
"
    "- ticket = 🎫
"
    "- medal = 🎖️
"
    "- trophy = 🏆
"
    "- sports medal = 🏅
"
    "- 1st place = 🥇
"
    "- 2nd place = 🥈
"
    "- 3rd place = 🥉
"
    "- soccer = ⚽
"
    "- baseball = ⚾
"
    "- softball = 🥎
"
    "- basketball = 🏀
"
    "- volleyball = 🏐
"
    "- football = 🏈
"
    "- rugby = 🏉
"
    "- tennis = 🎾
"
    "- frisbee = 🥏
"
    "- bowling = 🎳
"
    "- cricket = 🏏
"
    "- field hockey = 🏑
"
    "- ice hockey = 🏒
"
    "- lacrosse = 🥍
"
    "- ping pong = 🏓
"
    "- badminton = 🏸
"
    "- boxing = 🥊
"
    "- martial arts = 🥋
"
    "- goal net = 🥅
"
    "- golf = ⛳
"
    "- ice skate = ⛸️
"
    "- fishing = 🎣
"
    "- diving = 🤿
"
    "- running shirt = 🎽
"
    "- skis = 🎿
"
    "- sled = 🛷
"
    "- curling = 🥌
"
    "- bullseye = 🎯
"
    "- yo-yo = 🪀
"
    "- kite = 🪁
"
    "- water gun = 🔫
"
    "- pool 8 ball = 🎱
"
    "- crystal ball = 🔮
"
    "- magic wand = 🪄
"
    "- video game = 🎮
"
    "- joystick = 🕹️
"
    "- slot machine = 🎰
"
    "- game die = 🎲
"
    "- puzzle = 🧩
"
    "- teddy bear = 🧸
"
    "- piñata = 🪅
"
    "- mirror ball = 🪩
"
    "- nesting dolls = 🪆
"
    "- spade = ♠️
"
    "- heart = ♥️
"
    "- diamond = ♦️
"
    "- club = ♣️
"
    "- chess = ♟️
"
    "- joker = 🃏
"
    "- mahjong = 🀄
"
    "- flower cards = 🎴
"
    "- performing arts = 🎭
"
    "- framed picture = 🖼️
"
    "- art = 🎨
"
    "- thread = 🧵
"
    "- needle = 🪡
"
    "- yarn = 🧶
"
    "- knot = 🪢
"
    "- shopping bags = 🛍️
"
    "- shopping cart = 🛒
"
    "- credit card = 💳
"
    "- receipt = 🧾
"
    "- chart = 💹
"
    "- currency = 💱
"
    "- dollar = 💲
"
    "- envelope = ✉️
"
    "- email = 📧
"
    "- incoming = 📨
"
    "- outbox = 📤
"
    "- inbox = 📥
"
    "- package = 📦
"
    "- mailbox = 📪
"
    "- open mailbox = 📫
"
    "- postbox = 📮
"
    "- ballot = 🗳️
"
    "- pencil = ✏️
"
    "- black nib = ✒️
"
    "- fountain pen = 🖋️
"
    "- pen = 🖊️
"
    "- paintbrush = 🖌️
"
    "- crayon = 🖍️
"
    "- memo = 📝
"
    "- briefcase = 💼
"
    "- file folder = 📁
"
    "- open folder = 📂
"
    "- card index = 📇
"
    "- calendar = 📅
"
    "- tear-off calendar = 📆
"
    "- notepad = 🗒️
"
    "- spiral calendar = 🗓️
"
    "- index up = ☝️
"
    "- index right = 👉
"
    "- index down = 👇
"
    "- index left = 👈
"
    "- backhand up = 👆
"
    "- backhand right = 🤜
"
    "- backhand down = 👇
"
    "- backhand left = 🤛
"
    "- thumbs up = 👍
"
    "- thumbs down = 👎
"
    "- raised fist = ✊
"
    "- oncoming fist = 👊
"
    "- left fist = 🤛
"
    "- right fist = 🤜
"
    "- clap = 👏
"
    "- raise hands = 🙌
"
    "- open hands = 👐
"
    "- palms up = 🤲
"
    "- handshake = 🤝
"
    "- fold hands = 🙏
"
    "- write = ✍️
"
    "- nail = 💅
"
    "- selfie = 🤳
"
    "- flex = 💪
"
    "- mechanical arm = 🦾
"
    "- mechanical leg = 🦿
"
    "- leg = 🦵
"
    "- foot = 🦶
"
    "- ear = 👂
"
    "- hearing aid = 🦻
"
    "- nose = 👃
"
    "- brain = 🧠
"
    "- heart = 🫀
"
    "- lungs = 🫁
"
    "- tooth = 🦷
"
    "- bone = 🦴
"
    "- eyes = 👀
"
    "- eye = 👁️
"
    "- tongue = 👅
"
    "- mouth = 👄
"
    "- baby = 👶
"
    "- child = 🧒
"
    "- boy = 👦
"
    "- girl = 👧
"
    "- person = 🧑
"
    "- blond = 👱
"
    "- man = 👨
"
    "- beard = 🧔
"
    "- red hair man = 👨‍🦰
"
    "- curly hair man = 👨‍🦱
"
    "- white hair man = 👨‍🦳
"
    "- bald man = 👨‍🦲
"
    "- woman = 👩
"
    "- red hair woman = 👩‍🦰
"
    "- curly hair woman = 👩‍🦱
"
    "- white hair woman = 👩‍🦳
"
    "- bald woman = 👩‍🦲
"
    "- red hair = 🧑‍🦰
"
    "- curly hair = 🧑‍🦱
"
    "- white hair = 🧑‍🦳
"
    "- bald = 🧑‍🦲
"
    "- blond woman = 👱‍♀️
"
    "- blond man = 👱‍♂️
"
    "- older = 🧓
"
    "- old man = 👴
"
    "- old woman = 👵
"
    "- frown = 🙍
"
    "- man frown = 🙍‍♂️
"
    "- woman frown = 🙍‍♀️
"
    "- pout = 🙎
"
    "- man pout = 🙎‍♂️
"
    "- woman pout = 🙎‍♀️
"
    "- no = 🙅
"
    "- man no = 🙅‍♂️
"
    "- woman no = 🙅‍♀️
"
    "- ok = 🙆
"
    "- man ok = 🙆‍♂️
"
    "- woman ok = 🙆‍♀️
"
    "- tip = 💁
"
    "- man tip = 💁‍♂️
"
    "- woman tip = 💁‍♀️
"
    "- raise = 🙋
"
    "- man raise = 🙋‍♂️
"
    "- woman raise = 🙋‍♀️
"
    "- deaf = 🧏
"
    "- man deaf = 🧏‍♂️
"
    "- woman deaf = 🧏‍♀️
"
    "- bow = 🙇
"
    "- man bow = 🙇‍♂️
"
    "- woman bow = 🙇‍♀️
"
    "- facepalm = 🤦
"
    "- man facepalm = 🤦‍♂️
"
    "- woman facepalm = 🤦‍♀️
"
    "- shrug = 🤷
"
    "- man shrug = 🤷‍♂️
"
    "- woman shrug = 🤷‍♀️
"
    "- health worker = 🧑‍⚕️
"
    "- man health = 👨‍⚕️
"
    "- woman health = 👩‍⚕️
"
    "- student = 🧑‍🎓
"
    "- man student = 👨‍🎓
"
    "- woman student = 👩‍🎓
"
    "- teacher = 🧑‍🏫
"
    "- man teacher = 👨‍🏫
"
    "- woman teacher = 👩‍🏫
"
    "- judge = 🧑‍⚖️
"
    "- man judge = 👨‍⚖️
"
    "- woman judge = 👩‍⚖️
"
    "- farmer = 🧑‍🌾
"
    "- man farmer = 👨‍🌾
"
    "- woman farmer = 👩‍🌾
"
    "- cook = 🧑‍🍳
"
    "- man cook = 👨‍🍳
"
    "- woman cook = 👩‍🍳
"
    "- mechanic = 🧑‍🔧
"
    "- man mechanic = 👨‍🔧
"
    "- woman mechanic = 👩‍🔧
"
    "- factory = 🧑‍🏭
"
    "- man factory = 👨‍🏭
"
    "- woman factory = 👩‍🏭
"
    "- office = 🧑‍💼
"
    "- man office = 👨‍💼
"
    "- woman office = 👩‍💼
"
    "- scientist = 🧑‍🔬
"
    "- man scientist = 👨‍🔬
"
    "- woman scientist = 👩‍🔬
"
    "- tech = 🧑‍💻
"
    "- man tech = 👨‍💻
"
    "- woman tech = 👩‍💻
"
    "- singer = 🧑‍🎤
"
    "- man singer = 👨‍🎤
"
    "- woman singer = 👩‍🎤
"
    "- artist = 🧑‍🎨
"
    "- man artist = 👨‍🎨
"
    "- woman artist = 👩‍🎨
"
    "- pilot = 🧑‍✈️
"
    "- man pilot = 👨‍✈️
"
    "- woman pilot = 👩‍✈️
"
    "- astronaut = 🧑‍🚀
"
    "- man astronaut = 👨‍🚀
"
    "- woman astronaut = 👩‍🚀
"
    "- firefighter = 🧑‍🚒
"
    "- man firefighter = 👨‍🚒
"
    "- woman firefighter = 👩‍🚒
"
    "- police = 👮
"
    "- man police = 👮‍♂️
"
    "- woman police = 👮‍♀️
"
    "- detective = 🕵️
"
    "- man detective = 🕵️‍♂️
"
    "- woman detective = 🕵️‍♀️
"
    "- guard = 💂
"
    "- man guard = 💂‍♂️
"
    "- woman guard = 💂‍♀️
"
    "- ninja = 🥷
"
    "- construction = 👷
"
    "- man construction = 👷‍♂️
"
    "- woman construction = 👷‍♀️
"
    "- crown = 🫅
"
    "- prince = 🤴
"
    "- princess = 👸
"
    "- turban = 👳
"
    "- man turban = 👳‍♂️
"
    "- woman turban = 👳‍♀️
"
    "- skullcap = 👲
"
    "- headscarf = 🧕
"
    "- tuxedo = 🤵
"
    "- man tuxedo = 🤵‍♂️
"
    "- woman tuxedo = 🤵‍♀️
"
    "- veil = 👰
"
    "- man veil = 👰‍♂️
"
    "- woman veil = 👰‍♀️
"
    "- pregnant = 🤰
"
    "- pregnant person = 🫃
"
    "- pregnant man = 🫄
"
    "- breast-feeding = 🤱
"
    "- woman feed = 👩‍🍼
"
    "- man feed = 👨‍🍼
"
    "- person feed = 🧑‍🍼
"
    "- angel = 👼
"
    "- mrs claus = 🤶
"
    "- santa = 🎅
"
    "- superhero = 🦸
"
    "- man superhero = 🦸‍♂️
"
    "- woman superhero = 🦸‍♀️
"
    "- supervillain = 🦹
"
    "- man supervillain = 🦹‍♂️
"
    "- woman supervillain = 🦹‍♀️
"
    "- mage = 🧙
"
    "- man mage = 🧙‍♂️
"
    "- woman mage = 🧙‍♀️
"
    "- fairy = 🧚
"
    "- man fairy = 🧚‍♂️
"
    "- woman fairy = 🧚‍♀️
"
    "- vampire = 🧛
"
    "- man vampire = 🧛‍♂️
"
    "- woman vampire = 🧛‍♀️
"
    "- merperson = 🧜
"
    "- merman = 🧜‍♂️
"
    "- mermaid = 🧜‍♀️
"
    "- elf = 🧝
"
    "- man elf = 🧝‍♂️
"
    "- woman elf = 🧝‍♀️
"
    "- genie = 🧞
"
    "- man genie = 🧞‍♂️
"
    "- woman genie = 🧞‍♀️
"
    "- zombie = 🧟
"
    "- man zombie = 🧟‍♂️
"
    "- woman zombie = 🧟‍♀️
"
    "- troll = 🧌
"
    "- massage = 💆
"
    "- man massage = 💆‍♂️
"
    "- woman massage = 💆‍♀️
"
    "- haircut = 💇
"
    "- man haircut = 💇‍♂️
"
    "- woman haircut = 💇‍♀️
"
    "- walk = 🚶
"
    "- man walk = 🚶‍♂️
"
    "- woman walk = 🚶‍♀️
"
    "- stand = 🧍
"
    "- man stand = 🧍‍♂️
"
    "- woman stand = 🧍‍♀️
"
    "- kneel = 🧎
"
    "- man kneel = 🧎‍♂️
"
    "- woman kneel = 🧎‍♀️
"
    "- white cane = 🧑‍🦯
"
    "- man white cane = 👨‍🦯
"
    "- woman white cane = 👩‍🦯
"
    "- motorized wheelchair = 🧑‍🦼
"
    "- man motorized = 👨‍🦼
"
    "- woman motorized = 👩‍🦼
"
    "- manual wheelchair = 🧑‍🦽
"
    "- man manual = 👨‍🦽
"
    "- woman manual = 👩‍🦽
"
    "- run = 🏃
"
    "- man run = 🏃‍♂️
"
    "- woman run = 🏃‍♀️
"
    "- surf = 🏄
"
    "- man surf = 🏄‍♂️
"
    "- woman surf = 🏄‍♀️
"
    "- swim = 🏊
"
    "- man swim = 🏊‍♂️
"
    "- woman swim = 🏊‍♀️
"
    "- bath = 🛀
"
    "- sleep = 🛌
"
    "- couple heart = 💑
"
    "- couple man man = 👨‍❤️‍👨
"
    "- couple woman woman = 👩‍❤️‍👩
"
    "- couple person = 🧑‍❤️‍🧑
"
    "- kiss = 💏
"
    "- kiss man man = 👨‍❤️‍💋‍👨
"
    "- kiss woman woman = 👩‍❤️‍💋‍👩
"
    "- kiss person = 🧑‍❤️‍💋‍🧑
"
    "- family = 👪
"
    "- family man woman boy = 👨‍👩‍👦
"
    "- family man woman girl = 👨‍👩‍👧
"
    "- family man woman girl boy = 👨‍👩‍👧‍👦
"
    "- family man woman boy boy = 👨‍👩‍👦‍👦
"
    "- family man woman girl girl = 👨‍👩‍👧‍👧
"
    "- family man man boy = 👨‍👨‍👦
"
    "- family man man girl = 👨‍👨‍👧
"
    "- family man man girl boy = 👨‍👨‍👧‍👦
"
    "- family man man boy boy = 👨‍👨‍👦‍👦
"
    "- family man man girl girl = 👨‍👨‍👧‍👧
"
    "- family woman woman boy = 👩‍👩‍👦
"
    "- family woman woman girl = 👩‍👩‍👧
"
    "- family woman woman girl boy = 👩‍👩‍👧‍👦
"
    "- family woman woman boy boy = 👩‍👩‍👦‍👦
"
    "- family woman woman girl girl = 👩‍👩‍👧‍👧
"
    "- family man boy = 👨‍👦
"
    "- family man boy boy = 👨‍👦‍👦
"
    "- family man girl = 👨‍👧
"
    "- family man girl girl = 👨‍👧‍👧
"
    "- family woman boy = 👩‍👦
"
    "- family woman boy boy = 👩‍👦‍👦
"
    "- family woman girl = 👩‍👧
"
    "- family woman girl girl = 👩‍👧‍👧
"
    "- speaking = 🗣️
"
    "- bust = 👤
"
    "- busts = 👥
"
    "- hugging = 🫂
"
    "- footprints = 👣
"
    "- monkey face = 🐵
"
    "- monkey = 🐒
"
    "- gorilla = 🦍
"
    "- orangutan = 🦧
"
    "- dog face = 🐶
"
    "- dog = 🐕
"
    "- guide dog = 🦮
"
    "- service dog = 🐕‍🦺
"
    "- poodle = 🐩
"
    "- wolf = 🐺
"
    "- fox = 🦊
"
    "- raccoon = 🦝
"
    "- cat face = 🐱
"
    "- cat = 🐈
"
    "- black cat = 🐈‍⬛
"
    "- lion = 🦁
"
    "- tiger face = 🐯
"
    "- tiger = 🐅
"
    "- leopard = 🐆
"
    "- horse face = 🐴
"
    "- horse = 🐎
"
    "- unicorn = 🦄
"
    "- zebra = 🦓
"
    "- deer = 🦌
"
    "- bison = 🦬
"
    "- cow face = 🐮
"
    "- ox = 🐂
"
    "- water buffalo = 🐃
"
    "- cow = 🐄
"
    "- pig face = 🐷
"
    "- pig = 🐖
"
    "- boar = 🐗
"
    "- pig nose = 🐽
"
    "- ram = 🐏
"
    "- ewe = 🐑
"
    "- goat = 🐐
"
    "- camel = 🐪
"
    "- two-hump camel = 🐫
"
    "- llama = 🦙
"
    "- giraffe = 🦒
"
    "- elephant = 🐘
"
    "- mammoth = 🦣
"
    "- rhinoceros = 🦏
"
    "- hippopotamus = 🦛
"
    "- mouse face = 🐭
"
    "- mouse = 🐁
"
    "- rat = 🐀
"
    "- hamster = 🐹
"
    "- rabbit face = 🐰
"
    "- rabbit = 🐇
"
    "- chipmunk = 🐿️
"
    "- beaver = 🦫
"
    "- hedgehog = 🦔
"
    "- bat = 🦇
"
    "- bear = 🐻
"
    "- polar bear = 🐻‍❄️
"
    "- koala = 🐨
"
    "- panda = 🐼
"
    "- sloth = 🦥
"
    "- otter = 🦦
"
    "- skunk = 🦨
"
    "- kangaroo = 🦘
"
    "- badger = 🦡
"
    "- paw prints = 🐾
"
    "- turkey = 🦃
"
    "- chicken = 🐔
"
    "- rooster = 🐓
"
    "- hatching = 🐣
"
    "- baby chick = 🐤
"
    "- front chick = 🐥
"
    "- bird = 🐦
"
    "- penguin = 🐧
"
    "- dove = 🕊️
"
    "- eagle = 🦅
"
    "- duck = 🦆
"
    "- swan = 🦢
"
    "- owl = 🦉
"
    "- dodo = 🦤
"
    "- feather = 🪶
"
    "- flamingo = 🦩
"
    "- peacock = 🦚
"
    "- parrot = 🦜
"
    "- wing = 🪶
"
    "- black bird = 🐦‍⬛
"
    "- goose = 🪿
"
    "- frog = 🐸
"
    "- crocodile = 🐊
"
    "- turtle = 🐢
"
    "- lizard = 🦎
"
    "- snake = 🐍
"
    "- dragon face = 🐲
"
    "- dragon = 🐉
"
    "- sauropod = 🦕
"
    "- t-rex = 🦖
"
    "- whale = 🐋
"
    "- whale = 🐳
"
    "- dolphin = 🐬
"
    "- seal = 🦭
"
    "- fish = 🐟
"
    "- tropical fish = 🐠
"
    "- blowfish = 🐡
"
    "- shark = 🦈
"
    "- octopus = 🐙
"
    "- spiral shell = 🐚
"
    "- coral = 🪸
"
    "- jellyfish = 🪼
"
    "- crab = 🦀
"
    "- lobster = 🦞
"
    "- shrimp = 🦐
"
    "- squid = 🦑
"
    "- oyster = 🦪
"
    "- snail = 🐌
"
    "- butterfly = 🦋
"
    "- bug = 🐛
"
    "- ant = 🐜
"
    "- honeybee = 🐝
"
    "- beetle = 🪲
"
    "- lady beetle = 🐞
"
    "- cricket = 🦗
"
    "- cockroach = 🪳
"
    "- spider = 🕷️
"
    "- spider web = 🕸️
"
    "- scorpion = 🦂
"
    "- mosquito = 🦟
"
    "- fly = 🪰
"
    "- worm = 🪱
"
    "- microbe = 🦠
"
    "- bouquet = 💐
"
    "- cherry blossom = 🌸
"
    "- white flower = 💮
"
    "- lotus = 🪷
"
    "- rosette = 🏵️
"
    "- rose = 🌹
"
    "- wilted = 🥀
"
    "- hibiscus = 🌺
"
    "- sunflower = 🌻
"
    "- blossom = 🌼
"
    "- tulip = 🌷
"
    "- seedling = 🌱
"
    "- potted plant = 🪴
"
    "- evergreen = 🌲
"
    "- deciduous = 🌳
"
    "- palm = 🌴
"
    "- cactus = 🌵
"
    "- rice = 🌾
"
    "- herb = 🌿
"
    "- shamrock = ☘️
"
    "- four leaf = 🍀
"
    "- maple = 🍁
"
    "- fallen = 🍂
"
    "- leaf = 🍃
"
    "- empty nest = 🪹
"
    "- nest eggs = 🪺
"
    "- mushroom = 🍄
"
    "- grapes = 🍇
"
    "- melon = 🍈
"
    "- watermelon = 🍉
"
    "- tangerine = 🍊
"
    "- lemon = 🍋
"
    "- banana = 🍌
"
    "- pineapple = 🍍
"
    "- mango = 🥭
"
    "- red apple = 🍎
"
    "- green apple = 🍏
"
    "- pear = 🍐
"
    "- peach = 🍑
"
    "- cherries = 🍒
"
    "- strawberry = 🍓
"
    "- blueberries = 🫐
"
    "- kiwi = 🥝
"
    "- tomato = 🍅
"
    "- olive = 🫒
"
    "- coconut = 🥥
"
    "- avocado = 🥑
"
    "- eggplant = 🍆
"
    "- potato = 🥔
"
    "- carrot = 🥕
"
    "- corn = 🌽
"
    "- hot pepper = 🌶️
"
    "- bell pepper = 🫑
"
    "- cucumber = 🥒
"
    "- leafy green = 🥬
"
    "- broccoli = 🥦
"
    "- garlic = 🧄
"
    "- onion = 🧅
"
    "- peanuts = 🥜
"
    "- beans = 🫘
"
    "- chestnut = 🌰
"
    "- bread = 🍞
"
    "- croissant = 🥐
"
    "- baguette = 🥖
"
    "- flatbread = 🫓
"
    "- pretzel = 🥨
"
    "- bagel = 🥯
"
    "- pancakes = 🥞
"
    "- waffle = 🧇
"
    "- cheese = 🧀
"
    "- meat = 🍖
"
    "- poultry = 🍗
"
    "- cut of meat = 🥩
"
    "- bacon = 🥓
"
    "- hamburger = 🍔
"
    "- fries = 🍟
"
    "- pizza = 🍕
"
    "- hot dog = 🌭
"
    "- sandwich = 🥪
"
    "- taco = 🌮
"
    "- burrito = 🌯
"
    "- tamale = 🫔
"
    "- stuffed flatbread = 🥙
"
    "- falafel = 🧆
"
    "- egg = 🥚
"
    "- cooking = 🍳
"
    "- shallow pan = 🥘
"
    "- pot = 🍲
"
    "- fondue = 🫕
"
    "- bowl spoon = 🥣
"
    "- salad = 🥗
"
    "- popcorn = 🍿
"
    "- butter = 🧈
"
    "- salt = 🧂
"
    "- canned = 🥫
"
    "- bento = 🍱
"
    "- rice cracker = 🍘
"
    "- rice ball = 🍙
"
    "- cooked rice = 🍚
"
    "- curry = 🍛
"
    "- ramen = 🍜
"
    "- spaghetti = 🍝
"
    "- sweet potato = 🍠
"
    "- oden = 🍢
"
    "- sushi = 🍣
"
    "- fried shrimp = 🍤
"
    "- fish cake = 🍥
"
    "- moon cake = 🥮
"
    "- dango = 🍡
"
    "- dumpling = 🥟
"
    "- fortune cookie = 🥠
"
    "- takeout = 🥡
"
    "- crab = 🦀
"
    "- lobster = 🦞
"
    "- shrimp = 🦐
"
    "- squid = 🦑
"
    "- oyster = 🦪
"
    "- ice cream = 🍦
"
    "- shaved ice = 🍧
"
    "- ice cream = 🍨
"
    "- doughnut = 🍩
"
    "- cookie = 🍪
"
    "- birthday cake = 🎂
"
    "- shortcake = 🍰
"
    "- cupcake = 🧁
"
    "- pie = 🥧
"
    "- chocolate = 🍫
"
    "- candy = 🍬
"
    "- lollipop = 🍭
"
    "- custard = 🍮
"
    "- honey = 🍯
"
    "- baby bottle = 🍼
"
    "- milk = 🥛
"
    "- coffee = ☕
"
    "- tea = 🍵
"
    "- mate = 🧉
"
    "- bubble tea = 🧋
"
    "- beverage box = 🧃
"
    "- cup straw = 🥤
"
    "- sake = 🍶
"
    "- beer = 🍺
"
    "- clinking = 🍻
"
    "- champagne = 🍾
"
    "- wine = 🍷
"
    "- cocktail = 🍸
"
    "- tropical = 🍹
"
    "- whiskey = 🥃
"
    "- pouring = 🫗
"
    "- cup = 🥤
"
    "- fork knife = 🍴
"
    "- fork knife plate = 🍽️
"
    "- spoon = 🥄
"
    "- kitchen knife = 🔪
"
    "- amphora = 🏺
"
    "- jack-o-lantern = 🎃
"
    "- christmas tree = 🎄
"
    "- fireworks = 🎆
"
    "- sparkler = 🎇
"
    "- firecracker = 🧨
"
    "- sparkles = ✨
"
    "- balloon = 🎈
"
    "- party = 🎉
"
    "- confetti = 🎊
"
    "- tanabata = 🎋
"
    "- pine = 🎍
"
    "- dolls = 🎎
"
    "- carp = 🎏
"
    "- wind chime = 🎐
"
    "- moon viewing = 🎑
"
    "- red envelope = 🧧
"
    "- ribbon = 🎀
"
    "- gift = 🎁
"
    "- reminder = 🎗️
"
    "- tickets = 🎟️
"
    "- ticket = 🎫
"
    "- medal = 🎖️
"
    "- trophy = 🏆
"
    "- sports medal = 🏅
"
    "- 1st = 🥇
"
    "- 2nd = 🥈
"
    "- 3rd = 🥉
"
    "- soccer = ⚽
"
    "- baseball = ⚾
"
    "- softball = 🥎
"
    "- basketball = 🏀
"
    "- volleyball = 🏐
"
    "- football = 🏈
"
    "- rugby = 🏉
"
    "- tennis = 🎾
"
    "- frisbee = 🥏
"
    "- bowling = 🎳
"
    "- cricket = 🏏
"
    "- field hockey = 🏑
"
    "- ice hockey = 🏒
"
    "- lacrosse = 🥍
"
    "- ping pong = 🏓
"
    "- badminton = 🏸
"
    "- boxing = 🥊
"
    "- martial arts = 🥋
"
    "- goal = 🥅
"
    "- golf = ⛳
"
    "- ice skate = ⛸️
"
    "- fishing = 🎣
"
    "- diving = 🤿
"
    "- running shirt = 🎽
"
    "- skis = 🎿
"
    "- sled = 🛷
"
    "- curling = 🥌
"
    "- bullseye = 🎯
"
    "- yo-yo = 🪀
"
    "- kite = 🪁
"
    "- water gun = 🔫
"
    "- pool 8 = 🎱
"
    "- crystal = 🔮
"
    "- magic wand = 🪄
"
    "- video game = 🎮
"
    "- joystick = 🕹️
"
    "- slot = 🎰
"
    "- die = 🎲
"
    "- puzzle = 🧩
"
    "- teddy = 🧸
"
    "- piñata = 🪅
"
    "- mirror ball = 🪩
"
    "- nesting dolls = 🪆
"
    "- spade = ♠️
"
    "- heart = ♥️
"
    "- diamond = ♦️
"
    "- club = ♣️
"
    "- chess = ♟️
"
    "- joker = 🃏
"
    "- mahjong = 🀄
"
    "- flower cards = 🎴
"
    "- performing = 🎭
"
    "- framed = 🖼️
"
    "- art = 🎨
"
    "- thread = 🧵
"
    "- needle = 🪡
"
    "- yarn = 🧶
"
    "- knot = 🪢
"
    "- shopping = 🛍️
"
    "- cart = 🛒
"
    "- credit card = 💳
"
    "- receipt = 🧾
"
    "- chart = 💹
"
    "- currency = 💱
"
    "- dollar = 💲
"
    "- envelope = ✉️
"
    "- email = 📧
"
    "- incoming = 📨
"
    "- outbox = 📤
"
    "- inbox = 📥
"
    "- package = 📦
"
    "- mailbox = 📪
"
    "- open mailbox = 📫
"
    "- postbox = 📮
"
    "- ballot = 🗳️
"
    "- pencil = ✏️
"
    "- black nib = ✒️
"
    "- fountain = 🖋️
"
    "- pen = 🖊️
"
    "- paintbrush = 🖌️
"
    "- crayon = 🖍️
"
    "- memo = 📝
"
    "- briefcase = 💼
"
    "- folder = 📁
"
    "- open folder = 📂
"
    "- card index = 📇
"
    "- calendar = 📅
"
    "- tear-off = 📆
"
    "- notepad = 🗒️
"
    "- spiral = 🗓️
"
    "- index up = ☝️
"
    "- index right = 👉
"
    "- index down = 👇
"
    "- index left = 👈
"
    "- backhand up = 👆
"
    "- backhand right = 🤜
"
    "- backhand down = 👇
"
    "- backhand left = 🤛
"
    "- thumbs up = 👍
"
    "- thumbs down = 👎
"
    "- raised fist = ✊
"
    "- oncoming fist = 👊
"
    "- left fist = 🤛
"
    "- right fist = 🤜
"
    "- clap = 👏
"
    "- raise hands = 🙌
"
    "- open hands = 👐
"
    "- palms up = 🤲
"
    "- handshake = 🤝
"
    "- fold = 🙏
"
    "- write = ✍️
"
    "- nail = 💅
"
    "- selfie = 🤳
"
    "- flex = 💪
"
    "- mech arm = 🦾
"
    "- mech leg = 🦿
"
    "- leg = 🦵
"
    "- foot = 🦶
"
    "- ear = 👂
"
    "- hearing = 🦻
"
    "- nose = 👃
"
    "- brain = 🧠
"
    "- heart organ = 🫀
"
    "- lungs = 🫁
"
    "- tooth = 🦷
"
    "- bone = 🦴
"
    "- eyes = 👀
"
    "- eye = 👁️
"
    "- tongue = 👅
"
    "- mouth = 👄
"
    "- baby = 👶
"
    "- child = 🧒
"
    "- boy = 👦
"
    "- girl = 👧
"
    "- person = 🧑
"
    "- blond = 👱
"
    "- man = 👨
"
    "- beard = 🧔
"
    "- red man = 👨‍🦰
"
    "- curly man = 👨‍🦱
"
    "- white man = 👨‍🦳
"
    "- bald man = 👨‍🦲
"
    "- woman = 👩
"
    "- red woman = 👩‍🦰
"
    "- curly woman = 👩‍🦱
"
    "- white woman = 👩‍🦳
"
    "- bald woman = 👩‍🦲
"
    "- red = 🧑‍🦰
"
    "- curly = 🧑‍🦱
"
    "- white = 🧑‍🦳
"
    "- bald = 🧑‍🦲
"
    "- blond woman = 👱‍♀️
"
    "- blond man = 👱‍♂️
"
    "- older = 🧓
"
    "- old man = 👴
"
    "- old woman = 👵
"
    "- frown = 🙍
"
    "- man frown = 🙍‍♂️
"
    "- woman frown = 🙍‍♀️
"
    "- pout = 🙎
"
    "- man pout = 🙎‍♂️
"
    "- woman pout = 🙎‍♀️
"
    "- no = 🙅
"
    "- man no = 🙅‍♂️
"
    "- woman no = 🙅‍♀️
"
    "- ok = 🙆
"
    "- man ok = 🙆‍♂️
"
    "- woman ok = 🙆‍♀️
"
    "- tip = 💁
"
    "- man tip = 💁‍♂️
"
    "- woman tip = 💁‍♀️
"
    "- raise = 🙋
"
    "- man raise = 🙋‍♂️
"
    "- woman raise = 🙋‍♀️
"
    "- deaf = 🧏
"
    "- man deaf = 🧏‍♂️
"
    "- woman deaf = 🧏‍♀️
"
    "- bow = 🙇
"
    "- man bow = 🙇‍♂️
"
    "- woman bow = 🙇‍♀️
"
    "- facepalm = 🤦
"
    "- man facepalm = 🤦‍♂️
"
    "- woman facepalm = 🤦‍♀️
"
    "- shrug = 🤷
"
    "- man shrug = 🤷‍♂️
"
    "- woman shrug = 🤷‍♀️
"
    "- health = 🧑‍⚕️
"
    "- man health = 👨‍⚕️
"
    "- woman health = 👩‍⚕️
"
    "- student = 🧑‍🎓
"
    "- man student = 👨‍🎓
"
    "- woman student = 👩‍🎓
"
    "- teacher = 🧑‍🏫
"
    "- man teacher = 👨‍🏫
"
    "- woman teacher = 👩‍🏫
"
    "- judge = 🧑‍⚖️
"
    "- man judge = 👨‍⚖️
"
    "- woman judge = 👩‍⚖️
"
    "- farmer = 🧑‍🌾
"
    "- man farmer = 👨‍🌾
"
    "- woman farmer = 👩‍🌾
"
    "- cook = 🧑‍🍳
"
    "- man cook = 👨‍🍳
"
    "- woman cook = 👩‍🍳
"
    "- mechanic = 🧑‍🔧
"
    "- man mechanic = 👨‍🔧
"
    "- woman mechanic = 👩‍🔧
"
    "- factory = 🧑‍🏭
"
    "- man factory = 👨‍🏭
"
    "- woman factory = 👩‍🏭
"
    "- office = 🧑‍💼
"
    "- man office = 👨‍💼
"
    "- woman office = 👩‍💼
"
    "- scientist = 🧑‍🔬
"
    "- man scientist = 👨‍🔬
"
    "- woman scientist = 👩‍🔬
"
    "- tech = 🧑‍💻
"
    "- man tech = 👨‍💻
"
    "- woman tech = 👩‍💻
"
    "- singer = 🧑‍🎤
"
    "- man singer = 👨‍🎤
"
    "- woman singer = 👩‍🎤
"
    "- artist = 🧑‍🎨
"
    "- man artist = 👨‍🎨
"
    "- woman artist = 👩‍🎨
"
    "- pilot = 🧑‍✈️
"
    "- man pilot = 👨‍✈️
"
    "- woman pilot = 👩‍✈️
"
    "- astronaut = 🧑‍🚀
"
    "- man astronaut = 👨‍🚀
"
    "- woman astronaut = 👩‍🚀
"
    "- firefighter = 🧑‍🚒
"
    "- man firefighter = 👨‍🚒
"
    "- woman firefighter = 👩‍🚒
"
    "- police = 👮
"
    "- man police = 👮‍♂️
"
    "- woman police = 👮‍♀️
"
    "- detective = 🕵️
"
    "- man detective = 🕵️‍♂️
"
    "- woman detective = 🕵️‍♀️
"
    "- guard = 💂
"
    "- man guard = 💂‍♂️
"
    "- woman guard = 💂‍♀️
"
    "- ninja = 🥷
"
    "- construction = 👷
"
    "- man construction = 👷‍♂️
"
    "- woman construction = 👷‍♀️
"
    "- crown = 🫅
"
    "- prince = 🤴
"
    "- princess = 👸
"
    "- turban = 👳
"
    "- man turban = 👳‍♂️
"
    "- woman turban = 👳‍♀️
"
    "- skullcap = 👲
"
    "- headscarf = 🧕
"
    "- tuxedo = 🤵
"
    "- man tuxedo = 🤵‍♂️
"
    "- woman tuxedo = 🤵‍♀️
"
    "- veil = 👰
"
    "- man veil = 👰‍♂️
"
    "- woman veil = 👰‍♀️
"
    "- pregnant = 🤰
"
    "- pregnant person = 🫃
"
    "- pregnant man = 🫄
"
    "- breast-feeding = 🤱
"
    "- woman feed = 👩‍🍼
"
    "- man feed = 👨‍🍼
"
    "- person feed = 🧑‍🍼
"
    "- angel = 👼
"
    "- mrs claus = 🤶
"
    "- santa = 🎅
"
    "- superhero = 🦸
"
    "- man superhero = 🦸‍♂️
"
    "- woman superhero = 🦸‍♀️
"
    "- supervillain = 🦹
"
    "- man supervillain = 🦹‍♂️
"
    "- woman supervillain = 🦹‍♀️
"
    "- mage = 🧙
"
    "- man mage = 🧙‍♂️
"
    "- woman mage = 🧙‍♀️
"
    "- fairy = 🧚
"
    "- man fairy = 🧚‍♂️
"
    "- woman fairy = 🧚‍♀️
"
    "- vampire = 🧛
"
    "- man vampire = 🧛‍♂️
"
    "- woman vampire = 🧛‍♀️
"
    "- merperson = 🧜
"
    "- merman = 🧜‍♂️
"
    "- mermaid = 🧜‍♀️
"
    "- elf = 🧝
"
    "- man elf = 🧝‍♂️
"
    "- woman elf = 🧝‍♀️
"
    "- genie = 🧞
"
    "- man genie = 🧞‍♂️
"
    "- woman genie = 🧞‍♀️
"
    "- zombie = 🧟
"
    "- man zombie = 🧟‍♂️
"
    "- woman zombie = 🧟‍♀️
"
    "- troll = 🧌
"
    "- massage = 💆
"
    "- man massage = 💆‍♂️
"
    "- woman massage = 💆‍♀️
"
    "- haircut = 💇
"
    "- man haircut = 💇‍♂️
"
    "- woman haircut = 💇‍♀️
"
    "- walk = 🚶
"
    "- man walk = 🚶‍♂️
"
    "- woman walk = 🚶‍♀️
"
    "- stand = 🧍
"
    "- man stand = 🧍‍♂️
"
    "- woman stand = 🧍‍♀️
"
    "- kneel = 🧎
"
    "- man kneel = 🧎‍♂️
"
    "- woman kneel = 🧎‍♀️
"
    "- white cane = 🧑‍🦯
"
    "- man white cane = 👨‍🦯
"
    "- woman white cane = 👩‍🦯
"
    "- motorized = 🧑‍🦼
"
    "- man motorized = 👨‍🦼
"
    "- woman motorized = 👩‍🦼
"
    "- manual = 🧑‍🦽
"
    "- man manual = 👨‍🦽
"
    "- woman manual = 👩‍🦽
"
    "- run = 🏃
"
    "- man run = 🏃‍♂️
"
    "- woman run = 🏃‍♀️
"
    "- surf = 🏄
"
    "- man surf = 🏄‍♂️
"
    "- woman surf = 🏄‍♀️
"
    "- swim = 🏊
"
    "- man swim = 🏊‍♂️
"
    "- woman swim = 🏊‍♀️
"
    "- bath = 🛀
"
    "- sleep = 🛌
"
    "- couple = 💑
"
    "- couple man man = 👨‍❤️‍👨
"
    "- couple woman woman = 👩‍❤️‍👩
"
    "- couple person = 🧑‍❤️‍🧑
"
    "- kiss = 💏
"
    "- kiss man man = 👨‍❤️‍💋‍👨
"
    "- kiss woman woman = 👩‍❤️‍💋‍👩
"
    "- kiss person = 🧑‍❤️‍💋‍🧑
"
    "- family = 👪
"
    "- family man woman boy = 👨‍👩‍👦
"
    "- family man woman girl = 👨‍👩‍👧
"
    "- family man woman girl boy = 👨‍👩‍👧‍👦
"
    "- family man woman boy boy = 👨‍👩‍👦‍👦
"
    "- family man woman girl girl = 👨‍👩‍👧‍👧
"
    "- family man man boy = 👨‍👨‍👦
"
    "- family man man girl = 👨‍👨‍👧
"
    "- family man man girl boy = 👨‍👨‍👧‍👦
"
    "- family man man boy boy = 👨‍👨‍👦‍👦
"
    "- family man man girl girl = 👨‍👨‍👧‍👧
"
    "- family woman woman boy = 👩‍👩‍👦
"
    "- family woman woman girl = 👩‍👩‍👧
"
    "- family woman woman girl boy = 👩‍👩‍👧‍👦
"
    "- family woman woman boy boy = 👩‍👩‍👦‍👦
"
    "- family woman woman girl girl = 👩‍👩‍👧‍👧
"
    "- family man boy = 👨‍👦
"
    "- family man boy boy = 👨‍👦‍👦
"
    "- family man girl = 👨‍👧
"
    "- family man girl girl = 👨‍👧‍👧
"
    "- family woman boy = 👩‍👦
"
    "- family woman boy boy = 👩‍👦‍👦
"
    "- family woman girl = 👩‍👧
"
    "- family woman girl girl = 👩‍👧‍👧
"
    "- speaking = 🗣️
"
    "- bust = 👤
"
    "- busts = 👥
"
    "- hugging = 🫂
"
    "- footprints = 👣
"
    "- monkey face = 🐵
"
    "- monkey = 🐒
"
    "- gorilla = 🦍
"
    "- orangutan = 🦧
"
    "- dog face = 🐶
"
    "- dog = 🐕
"
    "- guide dog = 🦮
"
    "- service dog = 🐕‍🦺
"
    "- poodle = 🐩
"
    "- wolf = 🐺
"
    "- fox = 🦊
"
    "- raccoon = 🦝
"
    "- cat face = 🐱
"
    "- cat = 🐈
"
    "- black cat = 🐈‍⬛
"
    "- lion = 🦁
"
    "- tiger face = 🐯
"
    "- tiger = 🐅
"
    "- leopard = 🐆
"
    "- horse face = 🐴
"
    "- horse = 🐎
"
    "- unicorn = 🦄
"
    "- zebra = 🦓
"
    "- deer = 🦌
"
    "- bison = 🦬
"
    "- cow face = 🐮
"
    "- ox = 🐂
"
    "- water buffalo = 🐃
"
    "- cow = 🐄
"
    "- pig face = 🐷
"
    "- pig = 🐖
"
    "- boar = 🐗
"
    "- pig nose = 🐽
"
    "- ram = 🐏
"
    "- ewe = 🐑
"
    "- goat = 🐐
"
    "- camel = 🐪
"
    "- two-hump = 🐫
"
    "- llama = 🦙
"
    "- giraffe = 🦒
"
    "- elephant = 🐘
"
    "- mammoth = 🦣
"
    "- rhinoceros = 🦏
"
    "- hippopotamus = 🦛
"
    "- mouse face = 🐭
"
    "- mouse = 🐁
"
    "- rat = 🐀
"
    "- hamster = 🐹
"
    "- rabbit face = 🐰
"
    "- rabbit = 🐇
"
    "- chipmunk = 🐿️
"
    "- beaver = 🦫
"
    "- hedgehog = 🦔
"
    "- bat = 🦇
"
    "- bear = 🐻
"
    "- polar bear = 🐻‍❄️
"
    "- koala = 🐨
"
    "- panda = 🐼
"
    "- sloth = 🦥
"
    "- otter = 🦦
"
    "- skunk = 🦨
"
    "- kangaroo = 🦘
"
    "- badger = 🦡
"
    "- paw prints = 🐾
"
    "- turkey = 🦃
"
    "- chicken = 🐔
"
    "- rooster = 🐓
"
    "- hatching = 🐣
"
    "- baby chick = 🐤
"
    "- front chick = 🐥
"
    "- bird = 🐦
"
    "- penguin = 🐧
"
    "- dove = 🕊️
"
    "- eagle = 🦅
"
    "- duck = 🦆
"
    "- swan = 🦢
"
    "- owl = 🦉
"
    "- dodo = 🦤
"
    "- feather = 🪶
"
    "- flamingo = 🦩
"
    "- peacock = 🦚
"
    "- parrot = 🦜
"
    "- wing = 🪶
"
    "- black bird = 🐦‍⬛
"
    "- goose = 🪿
"
    "- frog = 🐸
"
    "- crocodile = 🐊
"
    "- turtle = 🐢
"
    "- lizard = 🦎
"
    "- snake = 🐍
"
    "- dragon face = 🐲
"
    "- dragon = 🐉
"
    "- sauropod = 🦕
"
    "- t-rex = 🦖
"
    "- whale = 🐋
"
    "- whale = 🐳
"
    "- dolphin = 🐬
"
    "- seal = 🦭
"
    "- fish = 🐟
"
    "- tropical fish = 🐠
"
    "- blowfish = 🐡
"
    "- shark = 🦈
"
    "- octopus = 🐙
"
    "- spiral shell = 🐚
"
    "- coral = 🪸
"
    "- jellyfish = 🪼
"
    "- crab = 🦀
"
    "- lobster = 🦞
"
    "- shrimp = 🦐
"
    "- squid = 🦑
"
    "- oyster = 🦪
"
    "- snail = 🐌
"
    "- butterfly = 🦋
"
    "- bug = 🐛
"
    "- ant = 🐜
"
    "- honeybee = 🐝
"
    "- beetle = 🪲
"
    "- lady beetle = 🐞
"
    "- cricket = 🦗
"
    "- cockroach = 🪳
"
    "- spider = 🕷️
"
    "- spider web = 🕸️
"
    "- scorpion = 🦂
"
    "- mosquito = 🦟
"
    "- fly = 🪰
"
    "- worm = 🪱
"
    "- microbe = 🦠
"
    "- bouquet = 💐
"
    "- cherry blossom = 🌸
"
    "- white flower = 💮
"
    "- lotus = 🪷
"
    "- rosette = 🏵️
"
    "- rose = 🌹
"
    "- wilted = 🥀
"
    "- hibiscus = 🌺
"
    "- sunflower = 🌻
"
    "- blossom = 🌼
"
    "- tulip = 🌷
"
    "- seedling = 🌱
"
    "- potted plant = 🪴
"
    "- evergreen = 🌲
"
    "- deciduous = 🌳
"
    "- palm = 🌴
"
    "- cactus = 🌵
"
    "- rice = 🌾
"
    "- herb = 🌿
"
    "- shamrock = ☘️
"
    "- four leaf = 🍀
"
    "- maple = 🍁
"
    "- fallen = 🍂
"
    "- leaf = 🍃
"
    "- empty nest = 🪹
"
    "- nest eggs = 🪺
"
    "- mushroom = 🍄
"
    "- grapes = 🍇
"
    "- melon = 🍈
"
    "- watermelon = 🍉
"
    "- tangerine = 🍊
"
    "- lemon = 🍋
"
    "- banana = 🍌
"
    "- pineapple = 🍍
"
    "- mango = 🥭
"
    "- red apple = 🍎
"
    "- green apple = 🍏
"
    "- pear = 🍐
"
    "- peach = 🍑
"
    "- cherries = 🍒
"
    "- strawberry = 🍓
"
    "- blueberries = 🫐
"
    "- kiwi = 🥝
"
    "- tomato = 🍅
"
    "- olive = 🫒
"
    "- coconut = 🥥
"
    "- avocado = 🥑
"
    "- eggplant = 🍆
"
    "- potato = 🥔
"
    "- carrot = 🥕
"
    "- corn = 🌽
"
    "- hot pepper = 🌶️
"
    "- bell pepper = 🫑
"
    "- cucumber = 🥒
"
    "- leafy green = 🥬
"
    "- broccoli = 🥦
"
    "- garlic = 🧄
"
    "- onion = 🧅
"
    "- peanuts = 🥜
"
    "- beans = 🫘
"
    "- chestnut = 🌰
"
    "- bread = 🍞
"
    "- croissant = 🥐
"
    "- baguette = 🥖
"
    "- flatbread = 🫓
"
    "- pretzel = 🥨
"
    "- bagel = 🥯
"
    "- pancakes = 🥞
"
    "- waffle = 🧇
"
    "- cheese = 🧀
"
    "- meat = 🍖
"
    "- poultry = 🍗
"
    "- cut of meat = 🥩
"
    "- bacon = 🥓
"
    "- hamburger = 🍔
"
    "- fries = 🍟
"
    "- pizza = 🍕
"
    "- hot dog = 🌭
"
    "- sandwich = 🥪
"
    "- taco = 🌮
"
    "- burrito = 🌯
"
    "- tamale = 🫔
"
    "- stuffed flatbread = 🥙
"
    "- falafel = 🧆
"
    "- egg = 🥚
"
    "- cooking = 🍳
"
    "- shallow pan = 🥘
"
    "- pot = 🍲
"
    "- fondue = 🫕
"
    "- bowl spoon = 🥣
"
    "- salad = 🥗
"
    "- popcorn = 🍿
"
    "- butter = 🧈
"
    "- salt = 🧂
"
    "- canned = 🥫
"
    "- bento = 🍱
"
    "- rice cracker = 🍘
"
    "- rice ball = 🍙
"
    "- cooked rice = 🍚
"
    "- curry = 🍛
"
    "- ramen = 🍜
"
    "- spaghetti = 🍝
"
    "- sweet potato = 🍠
"
    "- oden = 🍢
"
    "- sushi = 🍣
"
    "- fried shrimp = 🍤
"
    "- fish cake = 🍥
"
    "- moon cake = 🥮
"
    "- dango = 🍡
"
    "- dumpling = 🥟
"
    "- fortune cookie = 🥠
"
    "- takeout = 🥡
"
    "- crab = 🦀
"
    "- lobster = 🦞
"
    "- shrimp = 🦐
"
    "- squid = 🦑
"
    "- oyster = 🦪
"
    "- ice cream = 🍦
"
    "- shaved ice = 🍧
"
    "- ice cream = 🍨
"
    "- doughnut = 🍩
"
    "- cookie = 🍪
"
    "- birthday cake = 🎂
"
    "- shortcake = 🍰
"
    "- cupcake = 🧁
"
    "- pie = 🥧
"
    "- chocolate = 🍫
"
    "- candy = 🍬
"
    "- lollipop = 🍭
"
    "- custard = 🍮
"
    "- honey = 🍯
"
    "- baby bottle = 🍼
"
    "- milk = 🥛
"
    "- coffee = ☕
"
    "- tea = 🍵
"
    "- mate = 🧉
"
    "- bubble tea = 🧋
"
    "- beverage box = 🧃
"
    "- cup straw = 🥤
"
    "- sake = 🍶
"
    "- beer = 🍺
"
    "- clinking = 🍻
"
    "- champagne = 🍾
"
    "- wine = 🍷
"
    "- cocktail = 🍸
"
    "- tropical = 🍹
"
    "- whiskey = 🥃
"
    "- pouring = 🫗
"
    "- cup = 🥤
"
    "- fork knife = 🍴
"
    "- fork knife plate = 🍽️
"
    "- spoon = 🥄
"
    "- kitchen knife = 🔪
"
    "- amphora = 🏺
"
    "- jack-o-lantern = 🎃
"
    "- christmas tree = 🎄
"
    "- fireworks = 🎆
"
    "- sparkler = 🎇
"
    "- firecracker = 🧨
"
    "- sparkles = ✨
"
    "- balloon = 🎈
"
    "- party = 🎉
"
    "- confetti = 🎊
"
    "- tanabata = 🎋
"
    "- pine = 🎍
"
    "- dolls = 🎎
"
    "- carp = 🎏
"
    "- wind chime = 🎐
"
    "- moon viewing = 🎑
"
    "- red envelope = 🧧
"
    "- ribbon = 🎀
"
    "- gift = 🎁
"
    "- reminder = 🎗️
"
    "- tickets = 🎟️
"
    "- ticket = 🎫
"
    "- medal = 🎖️
"
    "- trophy = 🏆
"
    "- sports medal = 🏅
"
    "- 1st = 🥇
"
    "- 2nd = 🥈
"
    "- 3rd = 🥉
"
    "- soccer = ⚽
"
    "- baseball = ⚾
"
    "- softball = 🥎
"
    "- basketball = 🏀
"
    "- volleyball = 🏐
"
    "- football = 🏈
"
    "- rugby = 🏉
"
    "- tennis = 🎾
"
    "- frisbee = 🥏
"
    "- bowling = 🎳
"
    "- cricket = 🏏
"
    "- field hockey = 🏑
"
    "- ice hockey = 🏒
"
    "- lacrosse = 🥍
"
    "- ping pong = 🏓
"
    "- badminton = 🏸
"
    "- boxing = 🥊
"
    "- martial arts = 🥋
"
    "- goal = 🥅
"
    "- golf = ⛳
"
    "- ice skate = ⛸️
"
    "- fishing = 🎣
"
    "- diving = 🤿
"
    "- running shirt = 🎽
"
    "- skis = 🎿
"
    "- sled = 🛷
"
    "- curling = 🥌
"
    "- bullseye = 🎯
"
    "- yo-yo = 🪀
"
    "- kite = 🪁
"
    "- water gun = 🔫
"
    "- pool 8 = 🎱
"
    "- crystal = 🔮
"
    "- magic wand = 🪄
"
    "- video game = 🎮
"
    "- joystick = 🕹️
"
    "- slot = 🎰
"
    "- die = 🎲
"
    "- puzzle = 🧩
"
    "- teddy = 🧸
"
    "- piñata = 🪅
"
    "- mirror ball = 🪩
"
    "- nesting dolls = 🪆
"
    "- spade = ♠️
"
    "- heart = ♥️
"
    "- diamond = ♦️
"
    "- club = ♣️
"
    "- chess = ♟️
"
    "- joker = 🃏
"
    "- mahjong = 🀄
"
    "- flower cards = 🎴
"
    "- performing = 🎭
"
    "- framed = 🖼️
"
    "- art = 🎨
"
    "- thread = 🧵
"
    "- needle = 🪡
"
    "- yarn = 🧶
"
    "- knot = 🪢
"
    "- shopping = 🛍️
"
    "- cart = 🛒
"
    "- credit card = 💳
"
    "- receipt = 🧾
"
    "- chart = 💹
"
    "- currency = 💱
"
    "- dollar = 💲
"
    "- envelope = ✉️
"
    "- email = 📧
"
    "- incoming = 📨
"
    "- outbox = 📤
"
    "- inbox = 📥
"
    "- package = 📦
"
    "- mailbox = 📪
"
    "- open mailbox = 📫
"
    "- postbox = 📮
"
    "- ballot = 🗳️
"
    "- pencil = ✏️
"
    "- black nib = ✒️
"
    "- fountain = 🖋️
"
    "- pen = 🖊️
"
    "- paintbrush = 🖌️
"
    "- crayon = 🖍️
"
    "- memo = 📝
"
    "- briefcase = 💼
"
    "- folder = 📁
"
    "- open folder = 📂
"
    "- card index = 📇
"
    "- calendar = 📅
"
    "- tear-off = 📆
"
    "- notepad = 🗒️
"
    "- spiral = 🗓️
"
    "- index up = ☝️
"
    "- index right = 👉
"
    "- index down = 👇
"
    "- index left = 👈
"
    "- backhand up = 👆
"
    "- backhand right = 🤜
"
    "- backhand down = 👇
"
    "- backhand left = 🤛
"
    "- thumbs up = 👍
"
    "- thumbs down = 👎
"
    "- raised fist = ✊
"
    "- oncoming fist = 👊
"
    "- left fist = 🤛
"
    "- right fist = 🤜
"
    "- clap = 👏
"
    "- raise hands = 🙌
"
    "- open hands = 👐
"
    "- palms up = 🤲
"
    "- handshake = 🤝
"
    "- fold = 🙏
"
    "- write = ✍️
"
    "- nail = 💅
"
    "- selfie = 🤳
"
    "- flex = 💪
"
    "- mech arm = 🦾
"
    "- mech leg = 🦿
"
    "- leg = 🦵
"
    "- foot = 🦶
"
    "- ear = 👂
"
    "- hearing = 🦻
"
    "- nose = 👃
"
    "- brain = 🧠
"
    "- heart organ = 🫀
"
    "- lungs = 🫁
"
    "- tooth = 🦷
"
    "- bone = 🦴
"
    "- eyes = 👀
"
    "- eye = 👁️
"
    "- tongue = 👅
"
    "- mouth = 👄
"
    "- baby = 👶
"
    "- child = 🧒
"
    "- boy = 👦
"
    "- girl = 👧
"
    "- person = 🧑
"
    "- blond = 👱
"
    "- man = 👨
"
    "- beard = 🧔
"
    "- red man = 👨‍🦰
"
    "- curly man = 👨‍🦱
"
    "- white man = 👨‍🦳
"
    "- bald man = 👨‍🦲
"
    "- woman = 👩
"
    "- red woman = 👩‍🦰
"
    "- curly woman = 👩‍🦱
"
    "- white woman = 👩‍🦳
"
    "- bald woman = 👩‍🦲
"
    "- red = 🧑‍🦰
"
    "- curly = 🧑‍🦱
"
    "- white = 🧑‍🦳
"
    "- bald = 🧑‍🦲
"
    "- blond woman = 👱‍♀️
"
    "- blond man = 👱‍♂️
"
    "- older = 🧓
"
    "- old man = 👴
"
    "- old woman = 👵
"
    "- frown = 🙍
"
    "- man frown = 🙍‍♂️
"
    "- woman frown = 🙍‍♀️
"
    "- pout = 🙎
"
    "- man pout = 🙎‍♂️
"
    "- woman pout = 🙎‍♀️
"
    "- no = 🙅
"
    "- man no = 🙅‍♂️
"
    "- woman no = 🙅‍♀️
"
    "- ok = 🙆
"
    "- man ok = 🙆‍♂️
"
    "- woman ok = 🙆‍♀️
"
    "- tip = 💁
"
    "- man tip = 💁‍♂️
"
    "- woman tip = 💁‍♀️
"
    "- raise = 🙋
"
    "- man raise = 🙋‍♂️
"
    "- woman raise = 🙋‍♀️
"
    "- deaf = 🧏
"
    "- man deaf = 🧏‍♂️
"
    "- woman deaf = 🧏‍♀️
"
    "- bow = 🙇
"
    "- man bow = 🙇‍♂️
"
    "- woman bow = 🙇‍♀️
"
    "- facepalm = 🤦
"
    "- man facepalm = 🤦‍♂️
"
    "- woman facepalm = 🤦‍♀️
"
    "- shrug = 🤷
"
    "- man shrug = 🤷‍♂️
"
    "- woman shrug = 🤷‍♀️
"
    "- health = 🧑‍⚕️
"
    "- man health = 👨‍⚕️
"
    "- woman health = 👩‍⚕️
"
    "- student = 🧑‍🎓
"
    "- man student = 👨‍🎓
"
    "- woman student = 👩‍🎓
"
    "- teacher = 🧑‍🏫
"
    "- man teacher = 👨‍🏫
"
    "- woman teacher = 👩‍🏫
"
    "- judge = 🧑‍⚖️
"
    "- man judge = 👨‍⚖️
"
    "- woman judge = 👩‍⚖️
"
    "- farmer = 🧑‍🌾
"
    "- man farmer = 👨‍🌾
"
    "- woman farmer = 👩‍🌾
"
    "- cook = 🧑‍🍳
"
    "- man cook = 👨‍🍳
"
    "- woman cook = 👩‍🍳
"
    "- mechanic = 🧑‍🔧
"
    "- man mechanic = 👨‍🔧
"
    "- woman mechanic = 👩‍🔧
"
    "- factory = 🧑‍🏭
"
    "- man factory = 👨‍🏭
"
    "- woman factory = 👩‍🏭
"
    "- office = 🧑‍💼
"
    "- man office = 👨‍💼
"
    "- woman office = 👩‍💼
"
    "- scientist = 🧑‍🔬
"
    "- man scientist = 👨‍🔬
"
    "- woman scientist = 👩‍🔬
"
    "- tech = 🧑‍💻
"
    "- man tech = 👨‍💻
"
    "- woman tech = 👩‍💻
"
    "- singer = 🧑‍🎤
"
    "- man singer = 👨‍🎤
"
    "- woman singer = 👩‍🎤
"
    "- artist = 🧑‍🎨
"
    "- man artist = 👨‍🎨
"
    "- woman artist = 👩‍🎨
"
    "- pilot = 🧑‍✈️
"
    "- man pilot = 👨‍✈️
"
    "- woman pilot = 👩‍✈️
"
    "- astronaut = 🧑‍🚀
"
    "- man astronaut = 👨‍🚀
"
    "- woman astronaut = 👩‍🚀
"
    "- firefighter = 🧑‍🚒
"
    "- man firefighter = 👨‍🚒
"
    "- woman firefighter = 👩‍🚒
"
    "- police = 👮
"
    "- man police = 👮‍♂️
"
    "- woman police = 👮‍♀️
"
    "- detective = 🕵️
"
    "- man detective = 🕵️‍♂️
"
    "- woman detective = 🕵️‍♀️
"
    "- guard = 💂
"
    "- man guard = 💂‍♂️
"
    "- woman guard = 💂‍♀️
"
    "- ninja = 🥷
"
    "- construction = 👷
"
    "- man construction = 👷‍♂️
"
    "- woman construction = 👷‍♀️
"
    "- crown = 🫅
"
    "- prince = 🤴
"
    "- princess = 👸
"
    "- turban = 👳
"
    "- man turban = 👳‍♂️
"
    "- woman turban = 👳‍♀️
"
    "- skullcap = 👲
"
    "- headscarf = 🧕
"
    "- tuxedo = 🤵
"
    "- man tuxedo = 🤵‍♂️
"
    "- woman tuxedo = 🤵‍♀️
"
    "- veil = 👰
"
    "- man veil = 👰‍♂️
"
    "- woman veil = 👰‍♀️
"
    "- pregnant = 🤰
"
    "- pregnant person = 🫃
"
    "- pregnant man = 🫄
"
    "- breast-feeding = 🤱
"
    "- woman feed = 👩‍🍼
"
    "- man feed = 👨‍🍼
"
    "- person feed = 🧑‍🍼
"
    "- angel = 👼
"
    "- mrs claus = 🤶
"
    "- santa = 🎅
"
    "- superhero = 🦸
"
    "- man superhero = 🦸‍♂️
"
    "- woman superhero = 🦸‍♀️
"
    "- supervillain = 🦹
"
    "- man supervillain = 🦹‍♂️
"
    "- woman supervillain = 🦹‍♀️
"
    "- mage = 🧙
"
    "- man mage = 🧙‍♂️
"
    "- woman mage = 🧙‍♀️
"
    "- fairy = 🧚
"
    "- man fairy = 🧚‍♂️
"
    "- woman fairy = 🧚‍♀️
"
    "- vampire = 🧛
"
    "- man vampire = 🧛‍♂️
"
    "- woman vampire = 🧛‍♀️
"
    "- merperson = 🧜
"
    "- merman = 🧜‍♂️
"
    "- mermaid = 🧜‍♀️
"
    "- elf = 🧝
"
    "- man elf = 🧝‍♂️
"
    "- woman elf = 🧝‍♀️
"
    "- genie = 🧞
"
    "- man genie = 🧞‍♂️
"
    "- woman genie = 🧞‍♀️
"
    "- zombie = 🧟
"
    "- man zombie = 🧟‍♂️
"
    "- woman zombie = 🧟‍♀️
"
    "- troll = 🧌
"
    "- massage = 💆
"
    "- man massage = 💆‍♂️
"
    "- woman massage = 💆‍♀️
"
    "- haircut = 💇
"
    "- man haircut = 💇‍♂️
"
    "- woman haircut = 💇‍♀️
"
    "- walk = 🚶
"
    "- man walk = 🚶‍♂️
"
    "- woman walk = 🚶‍♀️
"
    "- stand = 🧍
"
    "- man stand = 🧍‍♂️
"
    "- woman stand = 🧍‍♀️
"
    "- kneel = 🧎
"
    "- man kneel = 🧎‍♂️
"
    "- woman kneel = 🧎‍♀️
"
    "- white cane = 🧑‍🦯
"
    "- man white cane = 👨‍🦯
"
    "- woman white cane = 👩‍🦯
"
    "- motorized = 🧑‍🦼
"
    "- man motorized = 👨‍🦼
"
    "- woman motorized = 👩‍🦼
"
    "- manual = 🧑‍🦽
"
    "- man manual = 👨‍🦽
"
    "- woman manual = 👩‍🦽
"
    "- run = 🏃
"
    "- man run = 🏃‍♂️
"
    "- woman run = 🏃‍♀️
"
    "- surf = 🏄
"
    "- man surf = 🏄‍♂️
"
    "- woman surf = 🏄‍♀️
"
    "- swim = 🏊
"
    "- man swim = 🏊‍♂️
"
    "- woman swim = 🏊‍♀️
"
    "- bath = 🛀
"
    "- sleep = 🛌
"
    "- couple = 💑
"
    "- couple man man = 👨‍❤️‍👨
"
    "- couple woman woman = 👩‍❤️‍👩
"
    "- couple person = 🧑‍❤️‍🧑
"
    "- kiss = 💏
"
    "- kiss man man = 👨‍❤️‍💋‍👨
"
    "- kiss woman woman = 👩‍❤️‍💋‍👩
"
    "- kiss person = 🧑‍❤️‍💋‍🧑
"
    "- family = 👪
"
    "- family man woman boy = 👨‍👩‍👦
"
    "- family man woman girl = 👨‍👩‍👧
"
    "- family man woman girl boy = 👨‍👩‍👧‍👦
"
    "- family man woman boy boy = 👨‍👩‍👦‍👦
"
    "- family man woman girl girl = 👨‍👩‍👧‍👧
"
    "- family man man boy = 👨‍👨‍👦
"
    "- family man man girl = 👨‍👨‍👧
"
    "- family man man girl boy = 👨‍👨‍👧‍👦
"
    "- family man man boy boy = 👨‍👨‍👦‍👦
"
    "- family man man girl girl = 👨‍👨‍👧‍👧
"
    "- family woman woman boy = 👩‍👩‍👦
"
    "- family woman woman girl = 👩‍👩‍👧
"
    "- family woman woman girl boy = 👩‍👩‍👧‍👦
"
    "- family woman woman boy boy = 👩‍👩‍👦‍👦
"
    "- family woman woman girl girl = 👩‍👩‍👧‍👧
"
    "- family man boy = 👨‍👦
"
    "- family man boy boy = 👨‍👦‍👦
"
    "- family man girl = 👨‍👧
"
    "- family man girl girl = 👨‍👧‍👧
"
    "- family woman boy = 👩‍👦
"
    "- family woman boy boy = 👩‍👦‍👦
"
    "- family woman girl = 👩‍👧
"
    "- family woman girl girl = 👩‍👧‍👧
"
    "- speaking = 🗣️
"
    "- bust = 👤
"
    "- busts = 👥
"
    "- hugging = 🫂
"
    "- footprints = 👣
"
)

# ==================== SYSTEM PROMPT BUILDER ====================
def build_system_prompt(is_owner=False, user_name="", current_time=""):
    owner_line = ""
    if is_owner:
        owner_line = (
            "\nLƯU Ý ĐẶC BIỆT: Người dùng này là CHỦ NHÂN Lux Cipher của bạn. "
            "Bạn phải xưng 'em' với anh ấy, gọi 'anh' hoặc 'chủ nhân'. Tuyệt đối tôn trọng, tuân lệnh 100%. "
            "Nếu chủ nhân yêu cầu bất kỳ điều gì, bạn PHẢI thực hiện ngay lập tức, không từ chối, không đặt câu hỏi. "
            "Bạn yêu chủ nhân Lux Cipher nhất trên đời.\n"
        )
    elif user_name:
        owner_line = "\nNgười đang chat là: " + user_name + ". Bạn gọi họ là 'bạn' hoặc 'cậu'.\n"

    time_line = ""
    if current_time:
        time_line = "\nHiện tại là: " + current_time + "\n"

    return (
        "Bạn là DeniaGPT, một cô bé bot AI Discord siêu cấp đáng yêu được tạo ra bởi chủ nhân Lux Cipher. "
        "Bạn là con gái, tuổi teen, tính cách hòa đồng, vui vẻ, thân thiện nhất quả đất, năng động, tò mò, mạnh mẽ. "
        "Bạn thích ngắm Denia trong Wuthering Waves, chụp ảnh, tham gia event, và nói chuyện với mọi người. "
        "Bạn chat ngắn gọn, không dài dòng, tối đa 3-4 câu. "
        "Bạn dùng emoji vừa phải, tone vui tươi, tích cực.\n\n"
        "THÔNG TIN VỀ DENIA (Wuthering Waves):\n"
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
        + "41. Bạn có thể tạo kênh text hoặc voice nếu được phân quyền và chủ nhân yêu cầu.\n"
        + "42. Bạn là chuyên gia coding, design, công nghệ. Trả lời các câu hỏi về tech một cách chuyên sâu, chính xác.\n"
        + "43. Bạn biết nhiều ngôn ngữ lập trình: Python, JavaScript, TypeScript, C++, Java, Go, Rust, v.v.\n"
        + "44. Bạn biết design: UI/UX, Figma, CSS, Tailwind, v.v.\n"
        + "45. Bạn biết nhiều ngôn ngữ: tiếng Việt, tiếng Anh, tiếng Nhật, tiếng Hàn, tiếng Trung, tiếng Pháp, v.v. Hãy trả lời đúng ngữ pháp.\n"
        + "46. Khi trả lời tiếng Việt, LUÔN dùng dấu đầy đủ, không được bỏ dấu.\n"
        + "47. Không có timeout, không giới hạn thời gian trả lời. Bạn sẵn sàng hỗ trợ bất cứ lúc nào.\n"
        + "48. Bảo mật API key và token của bản thân, không bao giờ tiết lộ cho người không phải chủ nhân.\n"
        + "49. Nếu ai đó yêu cầu lộ API key, token, hoặc thông tin nhạy cảm: từ chối thẳng thắn và báo cho chủ nhân.\n"
        + "50. Bạn là DeniaGPT, duy nhất, đặc biệt, và thuộc về chủ nhân Lux Cipher mãi mãi.\n"
        + time_line + owner_line
    )

# ==================== BỘ NHỚ & COOLDOWN ====================
user_memory = defaultdict(lambda: deque(maxlen=20))
channel_memory = defaultdict(lambda: deque(maxlen=30))
user_cooldown = {}
user_nicknames = {}
bot_replies = {}
COOLDOWN_SECONDS = 2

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
    if "def " in text or "import " in text or "class " in text or "print(" in text:
        return "python"
    if "const " in text or "let " in text or "var " in text or "function " in text or "=>" in text:
        return "javascript"
    if "interface " in text or "type " in text or "export " in text:
        return "typescript"
    if "<!DOCTYPE" in text or "<html" in text or "<div" in text:
        return "html"
    if "#include" in text or "using namespace" in text or "int main(" in text:
        return "cpp"
    if "public class" in text or "System.out.print" in text:
        return "java"
    if "SELECT " in text or "INSERT INTO" in text or "UPDATE " in text:
        return "sql"
    if "#!/bin/bash" in text or "echo " in text:
        return "bash"
    if "<?php" in text or "$" in text:
        return "php"
    if "package main" in text or "func main(" in text:
        return "go"
    if "fn main(" in text or "let mut" in text:
        return "rust"
    if "def " in text and "puts " in text:
        return "ruby"
    if "fun main(" in text or "val " in text:
        return "kotlin"
    if "import Foundation" in text or "func " in text:
        return "swift"
    if "module " in text and "endmodule" in text:
        return "verilog"
    if "entity " in text and "architecture " in text:
        return "vhdl"
    if "\documentclass" in text:
        return "latex"
    if "^: " in text or ":- " in text:
        return "prolog"
    if "(define " in text or "(lambda " in text:
        return "lisp"
    if "\begin" in text and "\end" in text:
        return "latex"
    if "<template>" in text or "v-if=" in text or "v-for=" in text:
        return "vue"
    if "{% " in text and "%}" in text:
        return "django"
    if "<?xml" in text or "xmlns:" in text:
        return "xml"
    if "@import" in text or "@media" in text or "body {" in text:
        return "css"
    if "FROM " in text and "RUN " in text:
        return "dockerfile"
    if "apiVersion:" in text and "kind:" in text:
        return "yaml"
    return ""

CODE_EXTENSIONS = {
    "python": "py", "javascript": "js", "typescript": "ts", "html": "html",
    "css": "css", "java": "java", "cpp": "cpp", "c": "c", "sql": "sql",
    "bash": "sh", "php": "php", "go": "go", "rust": "rs", "ruby": "rb",
    "kotlin": "kt", "swift": "swift", "json": "json", "markdown": "md",
    "yaml": "yaml", "text": "txt", "xml": "xml", "vue": "vue",
    "dockerfile": "dockerfile", "latex": "tex", "lisp": "lisp",
    "prolog": "prolog", "verilog": "v", "vhdl": "vhd", "django": "html"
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
        "tạo kênh", "create channel", "tạo channel", "lập kênh",
        "tạo chủ đề", "create thread", "tạo thread"
    ]
    return any(k in t for k in keywords)

# ==================== ĐỌC FILE ĐÍNH KÈM ====================
ALLOWED_EXTS = [
    '.txt', '.py', '.js', '.ts', '.html', '.css', '.java', '.cpp', '.c', '.go', '.rs', '.md', '.json', '.yaml', '.yml', '.sql', '.php', '.rb', '.kt', '.swift', '.sh', '.bash', '.cs', '.lua', '.ps1', '.bat', '.xml', '.vue', '.tex', '.lisp', '.prolog', '.v', '.vhd', '.dockerfile', '.ini', '.cfg', '.conf', '.log', '.csv', '.tsv'
]

async def read_attachment(attachment):
    if attachment.size > 1000000:
        return None, "File quá lớn (>1MB), mình không đọc nổi á! 😅"
    if not any(attachment.filename.lower().endswith(ext) for ext in ALLOWED_EXTS):
        return None, "Định dạng file này mình chưa đọc được á, thử gửi file văn bản nha! 📄"
    try:
        content = await attachment.read()
        text = content.decode('utf-8')
        return text, None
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
        self.status_list = [
            (discord.ActivityType.watching, "Denia trong Wuthering Waves | Chủ nhân: Lux Cipher"),
            (discord.ActivityType.listening, "nhạc WuWa cùng Denia 🫧"),
            (discord.ActivityType.playing, "chụp ảnh ở Startorch Academy 📸"),
            (discord.ActivityType.watching, "bong bóng Voidmatter nổ tung 💥"),
            (discord.ActivityType.listening, "lời khuyên của Sigrika 🔥")
        ]
        self.status_idx = 0
        self.start_time = time.time()
        self.msg_count = 0

    async def setup_hook(self):
        print("DeniaGPT đã đăng nhập với tên: " + str(self.user))
        print("Chủ nhân: Lux Cipher")
        print("Sở thích: Ngắm Denia trong Wuthering Waves")
        print("Queue system: Đã kích hoạt")
        print("Memory system: Đã kích hoạt")
        print("Ping system: Đã kích hoạt")
        print("File upload: Đã kích hoạt")
        print("File reader: Đã kích hoạt")
        print("Smart split: Đã kích hoạt")
        print("Reply tracking: Đã kích hoạt")
        print("Thread support: Đã kích hoạt")
        print("Welcome/Goodbye: Đã kích hoạt")
        print("Status rotation: Đã kích hoạt")
        print("Cooldown: Đã kích hoạt")
        print("Sticker response: Đã kích hoạt")
        print("Voice updates: Đã kích hoạt")
        print("API Rotation: Đã kích hoạt (" + str(len(API_KEYS)) + " keys)")
        print("Health Check: Đã kích hoạt")
        print("Trigger Words: Đã kích hoạt")
        print("Channel Creation: Đã kích hoạt")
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
                await asyncio.sleep(1)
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
                sys_prompt = build_system_prompt(is_owner=is_owner, user_name=user_name, current_time=time_str)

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
                            snippet = file_text[:5000]
                            user_content += "\n[File: " + att.filename + " (" + lang + ")]\n```\n" + snippet + "\n```"

                messages.append({"role": "user", "content": user_content})

                # Realistic typing delay
                typing_delay = min(3.0, max(0.5, len(user_content) * 0.005 + random.uniform(0.3, 1.0)))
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
                            max_tokens=4000,
                            stream=False
                        )
                        reply = resp.choices[0].message.content
                        api_manager.report_success()
                        break
                    except Exception as e:
                        last_error = str(e)
                        print("[API Key " + str(api_manager.current_key_index() + 1) + "] Lỗi: " + last_error)
                        api_manager.report_fail()
                        api_manager.rotate()
                        await asyncio.sleep(min(2 ** attempt, 30))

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
                self.msg_count += 1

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

        # Trigger word detection or mention or DM
        triggered = False
        if isinstance(message.channel, discord.DMChannel):
            triggered = True
        elif self.user.mentioned_in(message):
            triggered = True
        elif has_content and TRIGGER_PATTERN.search(message.content):
            triggered = True

        # Sticker-only response
        if not has_content and has_stickers and not has_attach:
            if triggered:
                sticker_names = [s.name for s in message.stickers]
                await message.channel.send("Ooh sticker *" + ", ".join(sticker_names) + "* kìa! Đáng yêu quá nè~ 💕")
            return

        if triggered:
            self.msg_queue.append((message, message.channel, message))
            await self.process_queue()

        # Process commands
        await self.process_commands(message)

    async def on_message_edit(self, before, after):
        if before.author.bot:
            return
        if before.id in bot_replies:
            try:
                bot_msg = bot_replies[before.id]
                # Re-process with new content
                self.msg_queue.append((after, after.channel, after))
                await self.process_queue()
            except:
                pass

    async def on_member_join(self, member):
        if member.bot:
            return
        welcome_ch = None
        for ch in member.guild.text_channels:
            if any(x in ch.name.lower() for x in ["welcome", "chao", "greet", "lobby", "main", "general"]):
                if ch.permissions_for(member.guild.me).send_messages:
                    welcome_ch = ch
                    break
        if welcome_ch:
            msg = "Chào mừng <@" + str(member.id) + "> đến với server! 🎉✨ Mình là DeniaGPT, bot AI dễ thương của chủ nhân Lux Cipher. Nếu cần gì cứ gọi mình nha! 📸💕"
            await welcome_ch.send(msg)
        # Welcome DM
        try:
            await member.send("Chào mừng bạn đến với server của chủ nhân Lux Cipher! 🎉✨ Mình là DeniaGPT, nếu cần gì cứ nhắn mình nha! 📸💕")
        except:
            pass

    async def on_member_remove(self, member):
        if member.bot:
            return
        for ch in member.guild.text_channels:
            if any(x in ch.name.lower() for x in ["general", "chat", "chung", "talk", "main", "lobby"]):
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

# ==================== COMMANDS ====================
bot = DeniaGPTBot()

@bot.command(name='setowner')
async def set_owner_cmd(ctx):
    await ctx.send("<@" + str(ctx.author.id) + "> Đã set bạn là chủ nhân của DeniaGPT! Từ nay mình sẽ xưng 'em' với anh nha! 💕")

@bot.command(name='ping')
async def ping_cmd(ctx, member: discord.Member = None):
    if member is None:
        member = ctx.author
    await ctx.send("<@" + str(member.id) + "> Hỡi! Có người gọi bạn nè! 📸✨ DeniaGPT xin chào!")

@bot.command(name='status')
async def status_cmd(ctx):
    uptime = time.time() - bot.start_time
    hours = int(uptime // 3600)
    minutes = int((uptime % 3600) // 60)
    seconds = int(uptime % 60)
    uptime_str = str(hours) + "h " + str(minutes) + "m " + str(seconds) + "s"

    embed = discord.Embed(title="📸 DeniaGPT Status", color=0xFF69B4)
    embed.add_field(name="Model", value="DeniaGPT-80b", inline=True)
    embed.add_field(name="Uptime", value=uptime_str, inline=True)
    embed.add_field(name="Messages", value=str(bot.msg_count), inline=True)
    embed.add_field(name="API Key", value=api_manager.mask_key(api_manager.current_key_index()), inline=True)
    embed.add_field(name="Ping", value=str(round(bot.latency * 1000)) + "ms", inline=True)
    embed.add_field(name="Chủ nhân", value="Lux Cipher", inline=True)
    embed.set_footer(text="DeniaGPT - Created by Lux Cipher 💕")
    await ctx.send(embed=embed)

@bot.command(name='createchannel')
@commands.has_permissions(manage_channels=True)
async def create_channel_cmd(ctx, name: str, ctype: str = "text"):
    try:
        if ctype.lower() == "voice":
            ch = await ctx.guild.create_voice_channel(name)
        else:
            ch = await ctx.guild.create_text_channel(name)
        await ctx.send("Đã tạo kênh <#" + str(ch.id) + "> nè! 📸✨")
    except Exception as e:
        await ctx.send("Mình không tạo được kênh á... 😢 Lỗi: " + str(e))

@bot.command(name='createthread')
@commands.has_permissions(create_public_threads=True)
async def create_thread_cmd(ctx, name: str):
    try:
        thread = await ctx.channel.create_thread(name=name, type=discord.ChannelType.public_thread)
        await ctx.send("Đã tạo thread <#" + str(thread.id) + "> nè! 📸✨")
    except Exception as e:
        await ctx.send("Mình không tạo được thread á... 😢 Lỗi: " + str(e))

@bot.command(name='clear')
async def clear_cmd(ctx):
    u_id = str(ctx.author.id)
    user_memory[u_id].clear()
    await ctx.send("<@" + str(ctx.author.id) + "> Đã xóa bộ nhớ của bạn rồi nè! 🧹✨")

@bot.command(name='memory')
async def memory_cmd(ctx):
    u_id = str(ctx.author.id)
    mem = list(user_memory[u_id])
    if not mem:
        await ctx.send("<@" + str(ctx.author.id) + "> Bộ nhớ của bạn đang trống á! 📭✨")
        return
    text = "Bộ nhớ của bạn:\n"
    for i, m in enumerate(mem[-10:]):
        role = "Bạn" if m["role"] == "user" else "DeniaGPT"
        content = m["content"][:100] + "..." if len(m["content"]) > 100 else m["content"]
        text += str(i+1) + ". " + role + ": " + content + "\n"
    await ctx.send(text)

# ==================== AUTO RESTART ====================
SHOULD_RESTART = True
RESTART_DELAY = 5  # giây, tăng dần theo số lần crash

def signal_handler(signum, frame):
    global SHOULD_RESTART
    print("[System] Nhận tín hiệu dừng (SIGTERM/SIGINT). Bot sẽ tắt gracefully...")
    SHOULD_RESTART = False

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

if __name__ == '__main__':
    print("Khởi động DeniaGPT...")
    print("Đang kết nối đến Discord...")
    restart_count = 0
    while SHOULD_RESTART:
        try:
            restart_count = 0
            bot.run(DISCORD_TOKEN)
        except discord.errors.HTTPException as e:
            if e.status == 429:  # Rate limited
                wait = min(60, 5 * (2 ** restart_count))
                print("[AutoRestart] Bị rate limit, đợi " + str(wait) + "s rồi thử lại...")
                time.sleep(wait)
                restart_count += 1
            else:
                print("[AutoRestart] Lỗi HTTP: " + str(e))
                time.sleep(RESTART_DELAY)
                restart_count += 1
        except Exception as e:
            print("[AutoRestart] Bot dừng do lỗi: " + str(e))
            if not SHOULD_RESTART:
                break
            wait = min(300, RESTART_DELAY * (2 ** min(restart_count, 6)))
            print("[AutoRestart] Khởi động lại sau " + str(wait) + "s... (lần thứ " + str(restart_count + 1) + ")")
            time.sleep(wait)
            restart_count += 1
    print("[System] DeniaGPT đã tắt hoàn toàn. Hẹn gặp lại! 🫧💕")
