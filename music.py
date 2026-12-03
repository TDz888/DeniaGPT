import discord
from discord.ext import commands
from discord import app_commands
import yt_dlp
import asyncio
import os
import traceback
import glob

if not os.path.exists("downloads"):
    os.makedirs("downloads")
else:
    for f in glob.glob("downloads/*"):
        try:
            os.remove(f)
        except Exception:
            pass

ytdl_format_options = {
    'format': 'bestaudio/best',
    'outtmpl': 'downloads/%(id)s.%(ext)s',
    'restrictfilenames': True,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0',
    'postprocessors': [{
        'key': 'FFmpegExtractAudio',
        'preferredcodec': 'mp3',
        'preferredquality': '192',
    }],
    'extractor_args': {
        'youtube': {
            'player_client': ['mweb', 'tv', 'web_safari', 'ios', 'android'],
            'skip': ['hls', 'dash']
        },
        'youtubepot-bgutilhttp': {
            'base_url': 'http://pot-provider:4416'
        }
    }
}

ffmpeg_options = {
    'options': '-vn'
}

ytdl = yt_dlp.YoutubeDL(ytdl_format_options)

class YTDLSource(discord.PCMVolumeTransformer):
    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get('title')
        self.duration = data.get('duration')
        self.thumbnail = data.get('thumbnail')
        self.webpage_url = data.get('webpage_url')

    @classmethod
    async def from_url(cls, url, *, loop=None, retries=2):
        loop = loop or asyncio.get_event_loop()
        last_exception = None
        
        for attempt in range(retries):
            try:
                data = await loop.run_in_executor(None, lambda: ytdl.extract_info(url, download=True))
                if 'entries' in data:
                    data = data['entries'][0]
                
                filename = None
                if 'requested_downloads' in data and data['requested_downloads']:
                    filename = data['requested_downloads'][0].get('filepath')
                
                if not filename or not os.path.exists(filename):
                    filename = ytdl.prepare_filename(data)
                    base = os.path.splitext(filename)[0]
                    for ext in ['.mp3', '.m4a', '.webm', '.opus', '.mp4', '.mkv', '.ogg']:
                        if os.path.exists(base + ext):
                            filename = base + ext
                            break
                            
                if not filename or not os.path.exists(filename):
                    files = glob.glob("downloads/*")
                    if files:
                        filename = max(files, key=os.path.getmtime)
                    else:
                        raise Exception("Không tìm thấy file sau khi tải")
                
                size = os.path.getsize(filename)
                print(f"[Music Debug] File đã tải: {filename} | Kích thước: {size} bytes")
                
                if size < 1024:
                    raise Exception(f"File quá nhỏ ({size} bytes), có thể bị lỗi tải.")
                
                return cls(discord.FFmpegPCMAudio(filename, **ffmpeg_options), data=data), filename
                
            except Exception as e:
                last_exception = e
                print(f"[Music Debug] Lần thử {attempt + 1} thất bại: {e}")
                if attempt < retries - 1:
                    await asyncio.sleep(2)
                else:
                    raise e
        raise last_exception

class Music(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.queues = {}
        self.is_247 = {}
        self.voice_clients = {}
        self.current_songs = {}
        self.loop_modes = {}
        self.volumes = {}
        self.leave_timers = {}

    def get_queue(self, guild_id):
        if guild_id not in self.queues:
            self.queues[guild_id] = []
        return self.queues[guild_id]

    def cleanup_file(self, filepath):
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
        except Exception:
            pass

    def check_leave_timer(self, guild_id):
        if guild_id in self.leave_timers:
            self.leave_timers[guild_id].cancel()
            del self.leave_timers[guild_id]

    async def auto_leave(self, guild_id):
        await asyncio.sleep(300)
        vc = self.voice_clients.get(guild_id)
        if vc and vc.is_connected() and not self.is_247.get(guild_id, False):
            if len(vc.channel.members) == 1:
                self.get_queue(guild_id).clear()
                await vc.disconnect()
                del self.voice_clients[guild_id]

    async def play_next(self, guild_id, channel):
        queue = self.get_queue(guild_id)
        vc = self.voice_clients.get(guild_id)

        if not vc or not vc.is_connected():
            return

        if len(queue) > 0:
            url, title = queue.pop(0)
            try:
                if vc.is_playing():
                    vc.stop()

                await channel.send(f"⏳ Đang tải bài hát: **{title}**...")
                source, filepath = await YTDLSource.from_url(url, loop=self.bot.loop)
                
                vol = self.volumes.get(guild_id, 0.5)
                if vol < 0.01:
                    vol = 0.5
                source.volume = vol
                self.current_songs[guild_id] = source

                def after_playing(error):
                    if error:
                        print(f"❌ [FFmpeg Error] {error}")
                    self.cleanup_file(filepath)
                    loop_mode = self.loop_modes.get(guild_id, "off")
                    if loop_mode == "one":
                        queue.insert(0, (url, title))
                    elif loop_mode == "all":
                        queue.append((url, title))
                    asyncio.run_coroutine_threadsafe(self.play_next(guild_id, channel), self.bot.loop)

                vc.play(source, after=after_playing)
                
                embed = discord.Embed(title="🎶 Đang phát", description=f"[{source.title}]({source.webpage_url})", color=0xFFB6C1)
                if source.thumbnail:
                    embed.set_thumbnail(url=source.thumbnail)
                loop_str = self.loop_modes.get(guild_id, "off").upper()
                embed.set_footer(text=f"Âm lượng: {int(vol*100)}% | Loop: {loop_str}")
                await channel.send(embed=embed)
            except Exception as e:
                traceback.print_exc()
                await channel.send(f"❌ Lỗi phát nhạc: `{str(e)[:150]}`")
                await self.play_next(guild_id, channel)
        else:
            self.current_songs[guild_id] = None
            if self.is_247.get(guild_id, False):
                try:
                    if vc.is_playing():
                        vc.stop()
                    silent_source = discord.FFmpegPCMAudio(
                        "anullsrc=channel_layout=stereo:sample_rate=48000",
                        before_options="-f lavfi",
                        options="-t 00:00:05"
                    )
                    vc.play(silent_source, after=lambda e: asyncio.run_coroutine_threadsafe(self.play_next(guild_id, channel), self.bot.loop))
                except Exception:
                    pass
            else:
                self.check_leave_timer(guild_id)
                self.leave_timers[guild_id] = self.bot.loop.create_task(self.auto_leave(guild_id))

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        if member.id == self.bot.user.id and after.channel is None:
            guild_id = member.guild.id
            if self.is_247.get(guild_id, False):
                self.is_247[guild_id] = False
            self.voice_clients.pop(guild_id, None)
            self.get_queue(guild_id).clear()
            self.current_songs.pop(guild_id, None)
            self.check_leave_timer(guild_id)
            for f in glob.glob("downloads/*"):
                self.cleanup_file(f)

    @app_commands.command(name="play", description="Phát nhạc từ link YouTube hoặc tên bài hát")
    @app_commands.describe(query="Link YouTube hoặc tên bài hát cần tìm")
    async def play(self, interaction: discord.Interaction, query: str):
        await interaction.response.defer()
        
        if not interaction.user.voice:
            await interaction.followup.send("❌ Bạn phải vào phòng voice trước!")
            return

        channel = interaction.user.voice.channel
        perms = channel.permissions_for(interaction.guild.me)
        if not perms.speak:
            await interaction.followup.send("❌ Bot bị thiếu quyền **Speak (Nói)** trong phòng voice này!")
            return

        guild_id = interaction.guild_id
        self.check_leave_timer(guild_id)
        vc = self.voice_clients.get(guild_id)

        if not vc or not vc.is_connected():
            vc = await channel.connect()
            self.voice_clients[guild_id] = vc

        queue = self.get_queue(guild_id)

        if "http://" in query or "https://" in query:
            try:
                loop = asyncio.get_event_loop()
                data = await loop.run_in_executor(None, lambda: ytdl.extract_info(query, download=False))
                if 'entries' in data:
                    data = data['entries'][0]
                url = data['webpage_url']
                title = data['title']
                queue.append((url, title))
                await interaction.followup.send(f"✅ Đã thêm vào hàng đợi: **{title}**")
                if not vc.is_playing():
                    await self.play_next(guild_id, interaction.channel)
            except Exception as e:
                await interaction.followup.send(f"❌ Không thể lấy thông tin bài hát: `{str(e)[:150]}`")
        else:
            try:
                loop = asyncio.get_event_loop()
                data = await loop.run_in_executor(None, lambda: ytdl.extract_info(f"ytsearch15:{query}", download=False))
                if 'entries' not in data or len(data['entries']) == 0:
                    await interaction.followup.send("❌ Không tìm thấy bài hát nào.")
                    return

                embed = discord.Embed(title=f"🔍 Kết quả tìm kiếm cho: {query}", color=0xFFB6C1)
                for i, entry in enumerate(data['entries']):
                    title = entry.get('title', 'Unknown')
                    duration = entry.get('duration', 0)
                    dur_str = f"{duration // 60}:{duration % 60:02d}" if duration else "N/A"
                    channel_name = entry.get('channel', 'Unknown')
                    embed.add_field(name=f"{i+1}. {title}", value=f"⏱ `{dur_str}` | 👤 {channel_name}", inline=False)

                embed.set_footer(text="Nhập số từ 1 đến 15 để chọn bài (Hết hạn sau 30s)")
                await interaction.followup.send(embed=embed)

                def check(m):
                    return m.author == interaction.user and m.channel == interaction.channel and m.content.isdigit()

                try:
                    response = await self.bot.wait_for('message', check=check, timeout=30.0)
                    idx = int(response.content) - 1
                    if 0 <= idx < 15:
                        entry = data['entries'][idx]
                        url = entry['webpage_url']
                        title = entry['title']
                        queue.append((url, title))
                        await response.delete()
                        await interaction.channel.send(f"✅ Đã thêm vào hàng đợi: **{title}**")
                        if not vc.is_playing():
                            await self.play_next(guild_id, interaction.channel)
                    else:
                        await interaction.channel.send("❌ Số bạn nhập không hợp lệ.")
                except asyncio.TimeoutError:
                    await interaction.channel.send("⌛ Đã hết thời gian chọn bài.")
            except Exception as e:
                await interaction.followup.send(f"❌ Lỗi tìm kiếm: `{str(e)[:150]}`")

    @app_commands.command(name="volume", description="Chỉnh âm lượng nhạc (từ 1 đến 100)")
    @app_commands.describe(level="Mức âm lượng (mặc định là 50)")
    async def volume(self, interaction: discord.Interaction, level: int):
        if level < 1 or level > 100:
            await interaction.response.send_message("❌ Âm lượng phải từ 1 đến 100!", ephemeral=True)
            return
        
        guild_id = interaction.guild_id
        vol_float = level / 100.0
        self.volumes[guild_id] = vol_float
        
        vc = self.voice_clients.get(guild_id)
        if vc and vc.source and isinstance(vc.source, discord.PCMVolumeTransformer):
            vc.source.volume = vol_float
            
        await interaction.response.send_message(f"🔊 Đã chỉnh âm lượng thành **{level}%**")

    @app_commands.command(name="loop", description="Bật/tắt chế độ phát lặp lại")
    @app_commands.choices(mode=[
        app_commands.Choice(name="Tắt", value="off"),
        app_commands.Choice(name="Lặp 1 bài", value="one"),
        app_commands.Choice(name="Lặp cả danh sách", value="all")
    ])
    async def loop(self, interaction: discord.Interaction, mode: str):
        self.loop_modes[interaction.guild_id] = mode
        if mode == "off":
            await interaction.response.send_message("➡️ Đã tắt chế độ phát lặp.")
        elif mode == "one":
            await interaction.response.send_message("🔂 Đã bật lặp lại 1 bài.")
        else:
            await interaction.response.send_message("🔁 Đã bật lặp lại toàn bộ danh sách.")

    @app_commands.command(name="queue", description="Xem danh sách nhạc đang chờ")
    async def queue(self, interaction: discord.Interaction):
        queue = self.get_queue(interaction.guild_id)
        current = self.current_songs.get(interaction.guild_id)

        embed = discord.Embed(title="📜 Danh sách phát", color=0xFFB6C1)

        if current:
            embed.add_field(name="🎶 Đang phát", value=f"[{current.title}]({current.webpage_url})", inline=False)

        if len(queue) == 0:
            embed.add_field(name="Tiếp theo", value="*Hàng đợi trống*", inline=False)
        else:
            q_text = ""
            for i, (url, title) in enumerate(queue[:10]):
                q_text += f"**{i+1}.** {title}\n"
            if len(queue) > 10:
                q_text += f"\n*...và {len(queue) - 10} bài khác*"
            embed.add_field(name="Tiếp theo", value=q_text, inline=False)

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="setup247", description="Bật/tắt chế độ 24/7 (Có thể nhập ID phòng voice hoặc tự vào phòng hiện tại)")
    @app_commands.describe(channel_id="(Tùy chọn) ID phòng voice muốn bot túc trực")
    async def setup247(self, interaction: discord.Interaction, channel_id: str = None):
        guild_id = interaction.guild_id
        vc = self.voice_clients.get(guild_id)
        target_channel = None

        if channel_id:
            try:
                target_channel = interaction.guild.get_channel(int(channel_id))
                if not target_channel or not isinstance(target_channel, discord.VoiceChannel):
                    await interaction.response.send_message("❌ ID phòng voice không hợp lệ!", ephemeral=True)
                    return
            except ValueError:
                await interaction.response.send_message("❌ ID phòng voice phải là một dãy số!", ephemeral=True)
                return
        else:
            if interaction.user.voice:
                target_channel = interaction.user.voice.channel
            else:
                await interaction.response.send_message("❌ Bạn phải vào phòng voice trước hoặc nhập ID phòng voice!", ephemeral=True)
                return

        if self.is_247.get(guild_id, False):
            self.is_247[guild_id] = False
            if vc:
                self.get_queue(guild_id).clear()
                await vc.disconnect()
                del self.voice_clients[guild_id]
            await interaction.response.send_message("🔕 Đã tắt chế độ 24/7 và rời phòng.")
        else:
            self.is_247[guild_id] = True
            self.check_leave_timer(guild_id)
            if not vc or not vc.is_connected():
                try:
                    vc = await target_channel.connect()
                    self.voice_clients[guild_id] = vc
                except Exception as e:
                    await interaction.response.send_message(f"❌ Không thể vào phòng voice: `{str(e)[:100]}`", ephemeral=True)
                    self.is_247[guild_id] = False
                    return
            
            if not vc.is_playing():
                await self.play_next(guild_id, interaction.channel)
            
            await interaction.response.send_message(f"🔔 Đã bật chế độ 24/7 tại phòng {target_channel.mention}. Em sẽ ở lại đây mãi mãi!")

    @app_commands.command(name="skip", description="Bỏ qua bài hát hiện tại")
    async def skip(self, interaction: discord.Interaction):
        vc = self.voice_clients.get(interaction.guild_id)
        if vc and vc.is_playing():
            vc.stop()
            await interaction.response.send_message("⏭ Đã bỏ qua bài hát.")
        else:
            await interaction.response.send_message("❌ Không có bài hát nào đang phát.", ephemeral=True)

    @app_commands.command(name="pause", description="Tạm dừng bài hát")
    async def pause(self, interaction: discord.Interaction):
        vc = self.voice_clients.get(interaction.guild_id)
        if vc and vc.is_playing():
            vc.pause()
            await interaction.response.send_message("⏸ Đã tạm dừng.")
        else:
            await interaction.response.send_message("❌ Không có bài hát nào đang phát.", ephemeral=True)

    @app_commands.command(name="resume", description="Tiếp tục phát bài hát")
    async def resume(self, interaction: discord.Interaction):
        vc = self.voice_clients.get(interaction.guild_id)
        if vc and vc.is_paused():
            vc.resume()
            await interaction.response.send_message("▶ Đã tiếp tục phát.")
        else:
            await interaction.response.send_message("❌ Không có bài hát nào đang tạm dừng.", ephemeral=True)

    @app_commands.command(name="stop", description="Dừng phát nhạc và xóa hàng đợi")
    async def stop(self, interaction: discord.Interaction):
        guild_id = interaction.guild_id
        vc = self.voice_clients.get(guild_id)
        if vc and vc.is_playing():
            vc.stop()
            self.get_queue(guild_id).clear()
            await interaction.response.send_message("⏹ Đã dừng phát và xóa hàng đợi.")
        else:
            await interaction.response.send_message("❌ Không có bài hát nào đang phát.", ephemeral=True)

    @app_commands.command(name="leave", description="Rời khỏi phòng voice và tắt 24/7")
    async def leave(self, interaction: discord.Interaction):
        guild_id = interaction.guild_id
        vc = self.voice_clients.get(guild_id)
        if vc:
            self.is_247[guild_id] = False
            self.get_queue(guild_id).clear()
            await vc.disconnect()
            del self.voice_clients[guild_id]
            await interaction.response.send_message("👋 Đã rời phòng voice.")
        else:
            await interaction.response.send_message("❌ Bot không ở trong phòng voice.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Music(bot))
