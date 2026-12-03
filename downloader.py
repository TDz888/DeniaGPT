import discord
from discord.ext import commands
from discord import app_commands
import yt_dlp
import asyncio
import os
import glob

if not os.path.exists("downloads"):
    os.makedirs("downloads")

ytdl_format_options = {
    'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
    'outtmpl': 'downloads/%(id)s.%(ext)s',
    'merge_output_format': 'mp4',
    'restrictfilenames': True,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0',
    'extractor_args': {
        'youtube': {
            'player_client': ['ios', 'android', 'tv', 'web_embedded'],
            'skip': ['hls', 'dash']
        },
        'youtubepot-bgutilhttp': {
            'base_url': 'http://pot-provider:4416'
        }
    }
}

ytdl = yt_dlp.YoutubeDL(ytdl_format_options)

class Downloader(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def cleanup_file(self, filepath):
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
        except Exception:
            pass

    @app_commands.command(name="download", description="Tải video MP4 từ YouTube gửi vào chat")
    @app_commands.describe(query="Link YouTube hoặc tên video cần tìm")
    async def download(self, interaction: discord.Interaction, query: str):
        await interaction.response.defer()
        loop = asyncio.get_event_loop()

        if "http://" in query or "https://" in query:
            try:
                data = await loop.run_in_executor(None, lambda: ytdl.extract_info(query, download=False))
                if 'entries' in data:
                    data = data['entries'][0]
                url = data['webpage_url']
                title = data['title']
            except Exception as e:
                await interaction.followup.send(f"❌ Không thể lấy thông tin video: `{str(e)[:100]}`")
                return
        else:
            try:
                data = await loop.run_in_executor(None, lambda: ytdl.extract_info(f"ytsearch5:{query}", download=False))
                if 'entries' not in data or len(data['entries']) == 0:
                    await interaction.followup.send("❌ Không tìm thấy video nào.")
                    return

                embed = discord.Embed(title=f"🔍 Kết quả tìm kiếm cho: {query}", color=0xFFB6C1)
                for i, entry in enumerate(data['entries']):
                    title = entry.get('title', 'Unknown')
                    duration = entry.get('duration', 0)
                    dur_str = f"{duration // 60}:{duration % 60:02d}" if duration else "N/A"
                    channel_name = entry.get('channel', 'Unknown')
                    embed.add_field(name=f"{i+1}. {title}", value=f"⏱ `{dur_str}` | 👤 {channel_name}", inline=False)

                embed.set_footer(text="Nhập số từ 1 đến 5 để chọn video (Hết hạn sau 30s)")
                await interaction.followup.send(embed=embed)

                def check(m):
                    return m.author == interaction.user and m.channel == interaction.channel and m.content.isdigit()

                try:
                    response = await self.bot.wait_for('message', check=check, timeout=30.0)
                    idx = int(response.content) - 1
                    if 0 <= idx < 5:
                        entry = data['entries'][idx]
                        url = entry['webpage_url']
                        title = entry['title']
                        await response.delete()
                    else:
                        await interaction.channel.send("❌ Số bạn nhập không hợp lệ.")
                        return
                except asyncio.TimeoutError:
                    await interaction.channel.send("⌛ Đã hết thời gian chọn video.")
                    return
            except Exception as e:
                await interaction.followup.send(f"❌ Lỗi tìm kiếm: `{str(e)[:100]}`")
                return

        status_msg = await interaction.channel.send(f"⏳ Đang tải video: **{title}**...")
        filepath = None

        try:
            def download_video():
                info = ytdl.extract_info(url, download=True)
                return ytdl.prepare_filename(info)

            filepath = await loop.run_in_executor(None, download_video)
            
            if not os.path.exists(filepath):
                files = glob.glob(f"downloads/*")
                if files:
                    filepath = files[0]
                else:
                    raise Exception("Không tìm thấy file video sau khi tải.")

            file_size_mb = os.path.getsize(filepath) / (1024 * 1024)
            
            if file_size_mb > 25.0:
                await status_msg.edit(content=f"❌ Video **{title}** quá lớn (`{file_size_mb:.1f}MB`), vượt quá giới hạn 25MB của Discord.")
                self.cleanup_file(filepath)
                return

            await status_msg.edit(content=f"📤 Đang upload video: **{title}** (`{file_size_mb:.1f}MB`)...")
            await interaction.channel.send(file=discord.File(filepath, filename=f"{title[:50]}.mp4"))
            await status_msg.delete()

        except Exception as e:
            await status_msg.edit(content=f"❌ Lỗi khi tải video: `{str(e)[:100]}`")
        finally:
            if filepath:
                self.cleanup_file(filepath)

async def setup(bot):
    await bot.add_cog(Downloader(bot))
