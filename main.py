import discord
from discord.ext import commands
from deep_translator import GoogleTranslator, MyMemoryTranslator
import os
import re
import asyncio
import time

TOKEN = os.getenv('DISCORD_TOKEN')

# 简单限流：保证对 Google 的请求间隔，避免触发 429
_google_lock = asyncio.Lock()
_last_request_time = 0.0
_MIN_INTERVAL = 1.2  # 秒，低于每秒5个请求的限制

# 记录 Google 被限流的时间，期间直接走备用接口
_google_blocked_until = 0.0

def _try_google(text, target):
    return GoogleTranslator(source='auto', target=target).translate(text)

def _try_backup(text, target):
    # MyMemory 免费接口，需显式指定源语言
    if target == 'en':
        return MyMemoryTranslator(source='zh-CN', target='en-US').translate(text)
    else:
        return MyMemoryTranslator(source='en-US', target='zh-CN').translate(text)

def get_translation(text, target):
    global _google_blocked_until
    now = time.time()
    if now < _google_blocked_until:
        # Google 冷却中，直接用备用
        try:
            return _try_backup(text, target)
        except Exception as e:
            print(f"备用翻译错误: {e}")
            return None
    try:
        return _try_google(text, target)
    except Exception as e:
        print(f"翻译错误: {e}")
        err = str(e).lower()
        if '429' in err or '过多' in str(e) or 'too many' in err:
            # 限流了，冷却 60 秒，本次走备用
            _google_blocked_until = time.time() + 60
            try:
                return _try_backup(text, target)
            except Exception as e2:
                print(f"备用翻译错误: {e2}")
        return None

async def translate_limited(text, target):
    global _last_request_time
    async with _google_lock:
        wait = _MIN_INTERVAL - (time.time() - _last_request_time)
        if wait > 0:
            await asyncio.sleep(wait)
        _last_request_time = time.time()
        # 翻译是阻塞的 HTTP 调用，放到线程池避免卡住事件循环
        return await asyncio.get_event_loop().run_in_executor(
            None, get_translation, text, target
        )

intents = discord.Intents.default()
intents.message_content = True 
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f'✅ 智能翻译机器人 {bot.user.name} 已更新!')

@bot.event
async def on_message(message):
    if message.author == bot.user or message.content.startswith('!'):
        await bot.process_commands(message)
        return

    content = message.content.strip()
    if len(content) < 2:
        return

    # 统计中文字符和英文字母的数量
    zh_count = len(re.findall(r'[\u4e00-\u9fa5]', content))
    en_count = len(re.findall(r'[a-zA-Z]', content))

    target_lang = None
    label = ""

    # 逻辑优化：
    # 1. 如果中文明显多于英文 -> 翻译成英文
    if zh_count > 0 and zh_count >= en_count:
        target_lang = 'en'
        label = "英译"
    # 2. 如果英文明显多于中文 -> 翻译成中文
    elif en_count > 0 and en_count > zh_count:
        target_lang = 'zh-CN'
        label = "中译"

    if target_lang:
        result = await translate_limited(content, target_lang)
        if result and result.strip().lower() != content.lower():
            embed = discord.Embed(description=result, color=0x3498db)
            embed.set_footer(text=f"自动翻译 ({label})")
            await message.reply(embed=embed)

    await bot.process_commands(message)

@bot.command()
async def tr(ctx, *, text):
    zh_count = len(re.findall(r'[\u4e00-\u9fa5]', text))
    target = 'en' if zh_count > 0 else 'zh-CN'
    res = await translate_limited(text, target)
    await ctx.reply(f"🔍 **翻译结果：**\n{res}")

if __name__ == "__main__":
    bot.run(TOKEN)
