import os
import discord
from discord.ext import commands

TOKEN = os.environ["TOKEN"]
GUILD_ID = 1585365937274753125       # ← замени: ПКМ по названию сервера → «Копировать ID»
STAFF_ROLE_ID = 1585373883282890824  # ← замени: Настройки сервера → Роли → ПКМ по роли → «Копировать ID»

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f"Бот запущен: {bot.user}")

# --- Информация о сообществе ---
@bot.command(name="инфо")
async def info(ctx):
    embed = discord.Embed(
        title="УФСБ — Официальное сообщество",
        description="Всё самое важное в одном месте:",
        color=0x1e3a5f
    )
    embed.add_field(name="🌐 Сайт", value="[сайт сообщества](https://пример-сайта.ru)", inline=False)
    embed.add_field(name="🎮 Игра", value="[ссылка на игру](https://пример-игры.ru)", inline=False)
    embed.add_field(name="📋 Форум", value="[форум сообщества](https://пример-форума.ru)", inline=False)
    embed.set_footer(text="Вопросы — обращайтесь к сотрудникам")
    await ctx.send(embed=embed)

# --- Справка по командам ---
@bot.command(name="помощь", aliases=["команды", "хелп"])
async def help_cmd(ctx):
    embed = discord.Embed(
        title="📖 Команды бота УФСБ",
        description="Что я умею:",
        color=0x1e3a5f
    )
    embed.add_field(name="!инфо", value="Ссылки на сайт, игру и форум сообщества", inline=False)
    embed.add_field(name="!вызов <причина>", value="Срочный вызов сотрудников (не чаще 1 раза в 5 минут)", inline=False)
    embed.add_field(name="!помощь", value="Показать этот список", inline=False)
    embed.set_footer(text="По вопросам обращайтесь к сотрудникам УФСБ")
    await ctx.send(embed=embed)

# --- Срочный вызов: бот пишет в ЛС сотрудникам ---
@bot.command(name="вызов")
@commands.cooldown(1, 300, commands.BucketType.user)
async def call_staff(ctx, *, reason: str = "Причина не указана"):
    guild = bot.get_guild(GUILD_ID)
    role = guild.get_role(STAFF_ROLE_ID) if guild else None
    if not role:
        return await ctx.send("Роль сотрудников не найдена, сообщите администрации.")

    staff_online = [m for m in role.members if m.status != discord.Status.offline]
    targets = staff_online or role.members

    await ctx.send(f"✅ Вызов отправлен {len(targets)} сотрудникам. Ожидайте ответа.")

    for staff in targets:
        try:
            embed = discord.Embed(
                title="🚨 Срочный вызов",
                description=f"**От:** {ctx.author.mention}\n**Канал:** {ctx.channel.mention}\n**Причина:** {reason}",
                color=0xff4d4d
            )
            await staff.send(embed=embed)
        except discord.Forbidden:
            pass  # у сотрудника закрыты ЛС — пропускаем

# --- Надзор: удаление запрещённых слов ---
BANNED_WORDS = {"спам-слово1", "спам-слово2"}  # ← дополни своими

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    content = message.content.lower()
    if any(w in content for w in BANNED_WORDS):
        await message.delete()
        await message.channel.send(f"{message.author.mention}, следи за речью.", delete_after=5)
        return
    await bot.process_commands(message)

bot.run(TOKEN)
