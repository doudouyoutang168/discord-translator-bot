import discord
from discord.ext import commands
from deep_translator import GoogleTranslator
import os
import re

TOKEN = os.getenv('DISCORD_TOKEN')

intents = discord.Intents.default()
intents.message_content = True 
bot = commands.Bot(command_prefix="!", intents=intents)

def get_translation(text, target):
    try:
        translated = GoogleTranslator(source='auto', target=target).translate(text)
        return translated
    except Exception as e:
        print(f"翻译错误: {e}")
        return None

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
        result = get_translation(content, target_lang)
        if result and result.strip().lower() != content.lower():
            embed = discord.Embed(description=result, color=0x3498db)
            embed.set_footer(text=f"自动翻译 ({label})")
            await message.reply(embed=embed)

    await bot.process_commands(message)

@bot.command()
async def tr(ctx, *, text):
    zh_count = len(re.findall(r'[\u4e00-\u9fa5]', text))
    target = 'en' if zh_count > 0 else 'zh-CN'
    res = get_translation(text, target)
    await ctx.reply(f"🔍 **翻译结果：**\n{res}")

if __name__ == "__main__":
    bot.run(TOKEN)
