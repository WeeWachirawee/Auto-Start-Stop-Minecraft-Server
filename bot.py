import asyncio
import discord
from discord.ext import commands
import subprocess
import os
import signal

# ================= ตั้งค่าตรงนี้ =================
TOKEN = "ใส่_TOKEN_ของบอทที่คุณคัดลอกมาตรงนี้"
SERVER_DIR = r"C:\MCServer"
LOG_FILE = os.path.join(SERVER_DIR, "logs", "latest.log")

# ปรับให้ตรงกับไฟล์ start.bat ของคุณ
JAVA_CMD = "java"
JAVA_ARGS = ["-Xmx6G", "-Xms4G", "-XX:+UseG1GC", "-jar", "fabric-server-launch.jar", "nogui"]

# ใส่ Discord User ID (ตัวเลข 18-19 หลัก) ของคุณและเพื่อนที่อนุญาตให้สั่งเปิด/ปิดเซิร์ฟได้
ALLOWED_USERS = [123456789012345678,
                9876543211131313241] 

# ใส่ Channel ID (ตัวเลข 18-19 หลัก) ของห้องแชท Discord ที่ต้องการให้บอทแจ้งเตือน
CHANNEL_ID = 1234547797216542
# ===============================================

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

mc_process = None
shutdown_notified = False
online_players = set()


def is_authorized(ctx):
    return ctx.author.id in ALLOWED_USERS


def is_server_running() -> bool:
    return mc_process is not None and mc_process.poll() is None


def parse_log_line(line: str):
    global online_players
    if "Starting minecraft server" in line or "Stopping server" in line:
        online_players.clear()
        return

    if " joined the game" in line and "[Server thread/INFO]:" in line:
        try:
            after_info = line.split("[Server thread/INFO]:", 1)[1].strip()
            player_name = after_info.split(" joined the game", 1)[0].strip()
            if player_name:
                online_players.add(player_name)
        except Exception:
            pass

    elif " left the game" in line and "[Server thread/INFO]:" in line:
        try:
            after_info = line.split("[Server thread/INFO]:", 1)[1].strip()
            player_name = after_info.split(" left the game", 1)[0].strip()
            online_players.discard(player_name)
        except Exception:
            pass


async def stream_server_output(process: subprocess.Popen):
    """อ่าน output ของเซิร์ฟเวอร์ในเบื้องหลังเพื่อไม่ให้บัฟเฟอร์เต็ม"""
    loop = asyncio.get_running_loop()
    try:
        while process.poll() is None:
            line = await loop.run_in_executor(None, process.stdout.readline)
            if not line:
                await asyncio.sleep(0.2)
                continue
            print(f"[MC] {line.rstrip()}")
    except Exception as e:
        print(f"อ่าน Output เซิร์ฟเวอร์ผิดพลาด: {e}")


async def watch_server_log():
    await bot.wait_until_ready()
    last_size = 0

    while not bot.is_closed():
        try:
            if os.path.exists(LOG_FILE):
                current_size = os.path.getsize(LOG_FILE)
                if current_size < last_size:
                    last_size = 0
                    online_players.clear()

                if current_size > last_size:
                    with open(LOG_FILE, "r", encoding="utf-8", errors="ignore") as f:
                        f.seek(last_size)
                        new_lines = f.readlines()
                        last_size = f.tell()
                        for line in new_lines:
                            parse_log_line(line)
        except Exception as e:
            print(f"อ่านไฟล์ Log ผิดพลาด: {e}")

        await asyncio.sleep(2)


async def send_status_message(message: str):
    if not CHANNEL_ID:
        return
    channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
        try:
            channel = await bot.fetch_channel(CHANNEL_ID)
        except Exception as e:
            print(f"ไม่สามารถดึงข้อมูลห้องแชทสำหรับแจ้งเตือนได้: {e}")
            return
    try:
        await channel.send(message)
    except Exception as e:
        print(f"ส่งข้อความแจ้งเตือนไม่สำเร็จ: {e}")


@bot.event
async def on_ready():
    print(f"บอทออนไลน์แล้วในชื่อ: {bot.user}")
    if not hasattr(bot, "log_task_started"):
        bot.log_task_started = True
        bot.loop.create_task(watch_server_log())
    await send_status_message(f"🟢 บอท **{bot.user.name}** เริ่มทำงานและพร้อมรับคำสั่งแล้ว!")


@bot.command()
async def start(ctx):
    global mc_process
    if not is_authorized(ctx):
        await ctx.send("❌ คุณไม่มีสิทธิ์ใช้คำสั่งนี้")
        return

    if is_server_running():
        await ctx.send("⚠️ เซิร์ฟเวอร์เปิดทำงานอยู่แล้ว!")
        return

    online_players.clear()
    await ctx.send("⏳ กำลังสั่งเปิดเซิร์ฟเวอร์ Minecraft... รอประมาณ 15-30 วินาที")
    try:
        mc_process = subprocess.Popen(
            [JAVA_CMD, *JAVA_ARGS],
            cwd=SERVER_DIR,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        bot.loop.create_task(stream_server_output(mc_process))
    except Exception as e:
        mc_process = None
        await ctx.send(f"❌ ไม่สามารถเปิดเซิร์ฟเวอร์ได้: {e}")


@bot.command()
async def stop(ctx):
    global mc_process
    if not is_authorized(ctx):
        await ctx.send("❌ คุณไม่มีสิทธิ์ใช้คำสั่งนี้")
        return

    if not is_server_running():
        await ctx.send("⚠️ ตอนนี้เซิร์ฟเวอร์ไม่ได้เปิดอยู่")
        return

    await ctx.send("🛑 กำลังบันทึกโลกและปิดเซิร์ฟเวอร์อย่างปลอดภัย...")
    try:
        if mc_process.stdin:
            mc_process.stdin.write("stop\n")
            mc_process.stdin.flush()

        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, lambda: mc_process.wait(timeout=45))
        online_players.clear()
        mc_process = None
        await ctx.send("✅ ปิดเซิร์ฟเวอร์เรียบร้อยแล้ว (ข้อมูลถูกบันทึกครบถ้วน)")
    except subprocess.TimeoutExpired:
        await ctx.send("⚠️ เซิร์ฟเวอร์ใช้เวลาปิดนานเกินกำหนด กำลังบังคับปิด...")
        mc_process.kill()
        mc_process = None
        online_players.clear()
        await ctx.send("✅ บังคับปิดเซิร์ฟเวอร์เรียบร้อยแล้ว")
    except Exception as e:
        await ctx.send(f"❌ เกิดข้อผิดพลาดขณะปิดเซิร์ฟเวอร์: {e}")


@bot.command()
async def status(ctx):
    if is_server_running():
        players_text = ", ".join(sorted(online_players)) if online_players else "ไม่มีผู้เล่นออนไลน์"
        await ctx.send(
            f"🟢 สถานะเซิร์ฟเวอร์: **ออนไลน์** (เปิดอยู่)\n"
            f"👥 ผู้เล่นออนไลน์ ({len(online_players)}): {players_text}"
        )
    else:
        await ctx.send("🔴 สถานะเซิร์ฟเวอร์: **ออฟไลน์** (ปิดอยู่)")


@bot.command()
async def players(ctx):
    if not is_server_running():
        await ctx.send("🔴 ตอนนี้เซิร์ฟเวอร์ปิดอยู่ (ไม่มีผู้เล่นออนไลน์)")
        return

    if not online_players:
        await ctx.send("👥 ตอนนี้ยังไม่มีใครอยู่ในเซิร์ฟเวอร์เลยครับ")
    else:
        player_list = "\n".join(f"• {name}" for name in sorted(online_players))
        await ctx.send(f"👥 ผู้เล่นที่กำลังเล่นอยู่ ({len(online_players)} คน):\n{player_list}")


@bot.command()
async def shutdown(ctx):
    global shutdown_notified
    if not is_authorized(ctx):
        await ctx.send("❌ คุณไม่มีสิทธิ์ใช้คำสั่งนี้")
        return

    shutdown_notified = True
    await ctx.send("🔴 บอทกำลังจะปิดตัวลง...")
    await bot.close()


async def notify_shutdown_and_close():
    global shutdown_notified
    if shutdown_notified:
        return
    shutdown_notified = True
    try:
        if not bot.is_closed():
            await send_status_message("🔴 บอทปิดการทำงานแล้ว")
            await bot.close()
    except Exception:
        pass


def handle_sigterm(signum, frame):
    if bot.loop and bot.loop.is_running():
        bot.loop.create_task(notify_shutdown_and_close())


signal.signal(signal.SIGTERM, handle_sigterm)


async def main():
    try:
        async with bot:
            await bot.start(TOKEN)
    except KeyboardInterrupt:
        await notify_shutdown_and_close()
    finally:
        if not shutdown_notified:
            await notify_shutdown_and_close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass