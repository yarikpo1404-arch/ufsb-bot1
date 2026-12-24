import os
import discord
import asyncio
from discord.ext import commands

TOKEN = os.environ["TOKEN"]
GUILD_ID = 1585365937274753125       # ← замени: ПКМ по названию сервера → «Копировать ID»
STAFF_ROLE_IDS = [
    1585369704854200431,  # Полковник
    1585369880851513434,  # Подполковник
    1585373883282890824,  # Бот
]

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

APPLICATIONS_CHANNEL_ID = 1585376728900182148  # ← ID канала #заявки
ACCEPTED_ROLE_ID = 1585371832645718137         # ← ID роли принятого участника

# --- Заявки на вступление ---

QUESTIONS = [
    "1️⃣ Ник (IC):",
    "2️⃣ Nickname (OOC):",
    "3️⃣ Возраст (IC и реальный):",
    "4️⃣ Часовой пояс:",
    "5️⃣ Сколько часов в игре:",
    "6️⃣ Были ли вы в гос. структурах ранее? (где, какой ранг, причина ухода):",
    "7️⃣ Почему хотите вступить именно в УФСБ?",
    "8️⃣ Ваш опыт в RP (кратко):",
    "9️⃣ Кем видите себя через месяц службы?",
    "🔟 Готовы ли соблюдать устав и субординацию?",
    "1️⃣1️⃣ Как с вами связаться (Discord-тег):",
]

class ApplicationView(discord.ui.View):
    def __init__(self, applicant_id):
        super().__init__(timeout=86400)
        self.applicant_id = applicant_id

    async def interaction_check(self, interaction):
        if not interaction.user.get_role(STAFF_ROLE_ID):
            await interaction.response.send_message(
                "Обрабатывать заявки могут только сотрудники.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="✅ Принять", style=discord.ButtonStyle.green)
    async def accept(self, interaction, button):
        member = interaction.guild.get_member(self.applicant_id)
        role = interaction.guild.get_role(ACCEPTED_ROLE_ID)
        if member and role:
            await member.add_roles(role)
            try:
                await member.send("✅ Твоя заявка в УФСБ **принята**! Добро пожаловать.")
            except discord.Forbidden:
                pass
        await interaction.response.edit_message(
            content=f"Заявка от <@{self.applicant_id}> — **принята** {interaction.user.mention}",
            view=None)

    @discord.ui.button(label="❌ Отклонить", style=discord.ButtonStyle.red)
    async def reject(self, interaction, button):
        member = interaction.guild.get_member(self.applicant_id)
        if member:
            try:
                await member.send("❌ К сожалению, твоя заявка в УФСБ **отклонена**. Ты можешь подать её повторно позже.")
            except discord.Forbidden:
                pass
        await interaction.response.edit_message(
            content=f"Заявка от <@{self.applicant_id}> — **отклонена** {interaction.user.mention}",
            view=None)

@bot.command(name="заявка")
async def apply(ctx):
    try:
        await ctx.author.send("📝 Заполни заявку на вступление в УФСБ. Я задам несколько вопросов — отвечай на каждое сообщение.")
    except discord.Forbidden:
        return await ctx.send(f"{ctx.author.mention}, открой мне ЛС (Настройки сервера → права ЛС от участников), чтобы подать заявку.", delete_after=15)

    answers = []
    def check(m):
        return m.author.id == ctx.author.id and isinstance(m.channel, discord.DMChannel)

    for question in QUESTIONS:
        await ctx.author.send(question)
        try:
            msg = await bot.wait_for("message", check=check, timeout=300)
        except asyncio.TimeoutError:
            return await ctx.author.send("⏰ Время на заявку истекло. Напиши `!заявка` заново.")
        answers.append(msg.content)

    embed = discord.Embed(title="📄 Новая заявка на вступление", color=0x1e3a5f)
    embed.add_field(name="Участник", value=f"{ctx.author.mention} (`{ctx.author}`)", inline=False)
    for question, answer in zip(QUESTIONS, answers):
        embed.add_field(name=question.split(" ", 1)[1], value=answer[:1024] or "—", inline=False)

    channel = bot.get_channel(APPLICATIONS_CHANNEL_ID)
    if channel:
        await channel.send(embed=embed, view=ApplicationView(ctx.author.id))
        await ctx.author.send("✅ Заявка отправлена! Ожидай решения сотрудников.")
    else:
        await ctx.author.send("Канал заявок не найден — сообщите администрации.")


bot.run(TOKEN)
