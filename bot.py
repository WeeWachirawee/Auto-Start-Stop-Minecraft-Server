import discord
from discord.ext import commands
import subprocess
import os

# ================= ตั้งค่าตรงนี้ =================
TOKEN = "ใส่_TOKEN_ของบอทที่คุณคัดลอกมาตรงนี้"
SERVER_DIR = r"C:\MCServer"
START_BAT = "start.bat"
# ใส่ Discord User ID (ตัวเลข 18-19 หลัก) ของคุณและเพื่อนที่อนุญาตให้สั่งเปิด/ปิดเซิร์ฟได้
ALLOWED_USERS = [123456789012345678] 
# ===============================================

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

mc_process = None

def is_authorized(ctx):
    return ctx.author.id in ALLOWED_USERS

@bot.event
async def on_ready():
    print(f"บอทออนไลน์แล้วในชื่อ: {bot.user}")

@bot.command()
async def start(ctx):
    global mc_process
    if not is_authorized(ctx):
        await ctx.send("❌ คุณไม่มีสิทธิ์ใช้คำสั่งนี้")
        return

    if mc_process is not None and mc_process.poll() is None:
        await ctx.send("⚠️ เซิร์ฟเวอร์เปิดทำงานอยู่แล้ว!")
        return

    await ctx.send("⏳ กำลังสั่งเปิดเซิร์ฟเวอร์ Minecraft... รอประมาณ 15-30 วินาที")
    mc_process = subprocess.Popen(
        [os.path.join(SERVER_DIR, START_BAT)],
        cwd=SERVER_DIR,
        stdin=subprocess.PIPE,
        text=True,
        creationflags=subprocess.CREATE_NEW_CONSOLE
    )

@bot.command()
async def stop(ctx):
    global mc_process
    if not is_authorized(ctx):
        await ctx.send("❌ คุณไม่มีสิทธิ์ใช้คำสั่งนี้")
        return

    if mc_process is None or mc_process.poll() is not None:
        await ctx.send("⚠️ ตอนนี้เซิร์ฟเวอร์ไม่ได้เปิดอยู่")
        return

    await ctx.send("🛑 กำลังบันทึกโลกและปิดเซิร์ฟเวอร์อย่างปลอดภัย...")
    try:
        mc_process.stdin.write("stop\n")
        mc_process.stdin.flush()
        mc_process.wait(timeout=30)
        await ctx.send("✅ ปิดเซิร์ฟเวอร์เรียบร้อยแล้ว (ข้อมูลถูกบันทึกครบถ้วน)")
    except Exception as e:
        await ctx.send(f"❌ เกิดข้อผิดพลาดขณะปิดเซิร์ฟเวอร์: {e}")

@bot.command()
async def status(ctx):
    if mc_process is not None and mc_process.poll() is None:
        await ctx.send("🟢 สถานะเซิร์ฟเวอร์: **ออนไลน์** (เปิดอยู่)")
    else:
        await ctx.send("🔴 สถานะเซิร์ฟเวอร์: **ออฟไลน์** (ปิดอยู่)")

bot.run(TOKEN)