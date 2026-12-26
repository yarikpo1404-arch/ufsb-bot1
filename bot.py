# ═══════════════════════════════════════════════════════
#   UFSB-Bot · УФСБ Sandow Russia · версия 3.2
# ═══════════════════════════════════════════════════════
VERSION = "3.2"

import os
import json
import asyncio
from datetime import datetime, timedelta
import discord
from discord.ext import commands

TOKEN = os.environ["TOKEN"]

# ═══════════════ НАСТРОЙКИ ═══════════════
GUILD_ID = 1585735473236811789          # ← сервер УФСБ Sandow Russia

STAFF_ROLE_IDS = [
    1585737639351550056,  # Полковник
    1586112528587554837,  # Лидер Организации
    1585369704854200431,  # Подполковник
    1585373883282890824,  # Бот
]

# Панель лидера: доступ по этим ролям
LEADER_ROLE_IDS = [
    1585737639351550056,  # Полковник
    1586112528587554837,  # Лидер Организации
]

EVENTS_CHANNEL_ID = 1585748783268888717   # ← канал событий в «Сообществе»

# ── ЗАПОЛНИ РЕАЛЬНЫМИ ID КАНАЛОВ ──
CALL_CHANNEL_ID = 1585750128768196650        # ← канал для постов о вызовах
LOG_MSG_CHANNEL_ID = 1586179754187427890     # ← ЛОГ 1: все сообщения сообщества
LOG_ACT_CHANNEL_ID = 1586179822437015562     # ← ЛОГ 2: вход/выход, удаления, правки, роли
WELCOME_CHANNEL_ID = 1586187921629646971     # ← канал приветствия новичков

# Служебные роли состава (Курсант, Стажёры и вся линейка)
ROSTER_ROLE_IDS = [
    1585737787112431626, 1585737961784344709, 1585738068680376401,
    1585738235726925874, 1585738353519894528, 1585738498898530314,
    1585738621661487226, 1585739087912902768, 1585738807100313650,
    1585739247090933972, 1585739441631268985, 1585739599169458216,
    1585739727481610350, 1585739839008149657, 1585739962039533760,
    1585740283340001350, 1585740404001603624, 1585740508888703058,
    1585740626232746057, 1585740745221083250, 1585740858186014902,
    1585742376952004769, 1585742609144348783, 1585742798949195908,
    1585742924027662449, 1585743036946845746, 1585745121922523246,
    1585745858446762155, 1585745953787219998, 1585746110008528946,
    1585746211426668746, 1585746333355089930, 1585746757466193993,
    1585746870662209576, 1585747237563011103,
]

APPLICATIONS_CHANNEL_ID = 1585376728900182148  # ← ID канала #заявки
ACCEPTED_ROLE_ID = 1585371832645718137         # ← ID роли принятого участника

ACCENT = 0x1e3a5f   # фирменный тёмно-синий УФСБ
GOLD   = 0xd4883c   # выговор
RED    = 0x8b1a1a   # блокировка

FOOTER = "УФСБ Sandow Russia"
LDF = "leader_data.json"
ARCF = os.path.join("data", "events_archive.json")


def _ld_load():
    try:
        with open(LDF, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"vypovory": {}, "blocked": []}


leader_data = _ld_load()


def _ld_save():
    with open(LDF, "w", encoding="utf-8") as f:
        json.dump(leader_data, f, ensure_ascii=False, indent=2)


def _arc_load():
    try:
        with open(ARCF, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _arc_save(events):
    os.makedirs("data", exist_ok=True)
    with open(ARCF, "w", encoding="utf-8") as f:
        json.dump(events[-200:], f, ensure_ascii=False, indent=2)


def _cut(text, limit=1000):
    text = (text or "").strip()
    return text[:limit] if text else "—"


async def send_log(channel_id, embed):
    """Запись в лог-канал. Тихо пропускает, если канал не задан."""
    if not channel_id:
        return
    ch = bot.get_channel(channel_id)
    if not ch:
        return
    try:
        await ch.send(embed=embed)
    except (discord.Forbidden, discord.HTTPException):
        pass


intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Бот запущен: {bot.user}")
    try:
        await bot.tree.sync()
        print("Слэш-команды синхронизированы")
    except Exception as e:
        print("Ошибка синхронизации:", e)


# ═══════════════ ПРОСТЫЕ КОМАНДЫ ═══════════════
@bot.command(name="версия")
async def version_cmd(ctx):
    await ctx.send(f"Версия кода: {VERSION} ✅")


@bot.command(name="инфо")
async def info(ctx):
    embed = discord.Embed(
        title="УФСБ — Официальное сообщество",
        description="Всё самое важное в одном месте:",
        color=ACCENT)
    embed.add_field(name="🌐 Сайт", value="[сайт сообщества](https://пример-сайта.ru)", inline=False)
    embed.add_field(name="🎮 Игра", value="[ссылка на игру](https://пример-игры.ru)", inline=False)
    embed.add_field(name="📋 Форум", value="[форум сообщества](https://пример-форума.ru)", inline=False)
    embed.set_footer(text="Вопросы — обращайтесь к сотрудникам")
    await ctx.send(embed=embed)


@bot.command(name="помощь", aliases=["команды", "хелп"])
async def help_cmd(ctx):
    embed = discord.Embed(
        title="📖 Команды бота УФСБ",
        description="Что я умею:",
        color=ACCENT)
    embed.add_field(name="!инфо", value="Ссылки на сайт, игру и форум сообщества", inline=False)
    embed.add_field(name="!вызов <причина>", value="Срочный вызов сотрудников (не чаще 1 раза в 5 минут)", inline=False)
    embed.add_field(name="!заявка", value="Подать заявку на вступление в УФСБ", inline=False)
    embed.add_field(name="/lmenu · !меню", value="Панель руководства (списки работают на сервере)", inline=False)
    embed.add_field(name="!помощь", value="Показать этот список", inline=False)
    embed.set_footer(text="По вопросам обращайтесь к сотрудникам УФСБ")
    await ctx.send(embed=embed)


# ═══════════════ СРОЧНЫЙ ВЫЗОВ ═══════════════
_call_cooldowns = {}


def _call_targets(guild):
    staff = []
    for rid in STAFF_ROLE_IDS:
        role = guild.get_role(rid)
        if role:
            staff.extend(m for m in role.members if m not in staff)
    online = [m for m in staff if m.status != discord.Status.offline]
    return online or staff


async def _do_call(author, reason, source_channel=None):
    guild = bot.get_guild(GUILD_ID)
    if not guild:
        return "❌ Сервер не найден, сообщите администрации."
    targets = _call_targets(guild)
    if not targets:
        return "❌ Роли сотрудников не найдены, сообщите администрации."
    where = source_channel.mention if source_channel else "личные сообщения"
    emb = discord.Embed(
        title="🚨 Срочный вызов",
        description=(
            f"**От:** {author.mention}\n"
            f"**Канал:** {where}\n"
            f"**Причина:** {_cut(reason, 500)}"),
        color=0xff4d4c)
    emb.set_footer(text=FOOTER)
    sent = 0
    for staff_member in targets:
        try:
            await staff_member.send(embed=emb)
            sent += 1
        except (discord.Forbidden, discord.HTTPException):
            pass  # у сотрудника закрыты ЛС — пропускаем
    posted = False
    ch = bot.get_channel(CALL_CHANNEL_ID)
    if ch:
        try:
            await ch.send(content="@everyone", embed=emb)
            posted = True
        except (discord.Forbidden, discord.HTTPException):
            pass
    result = f"✅ Вызов отправлен в ЛС: {sent} сотрудникам"
    result += " · пост в канале ✅" if posted else " · канал вызовов не задан"
    return result


@bot.command(name="вызов")
@commands.cooldown(1, 300, commands.BucketType.user)
async def call_staff(ctx, *, reason: str = "Причина не указана"):
    msg = await _do_call(ctx.author, reason, ctx.channel)
    await ctx.send(msg)


# ═══════════════ НАДЗОР + ЛОГ СООБЩЕНИЙ ═══════════════
BANNED_WORDS = {"спам-слово1", "спам-слово2"}  # ← дополни своими


@bot.event
async def on_message(message):
    if message.author.bot:
        return
    # ЛОГ 1: кто, где и в какой группе (категории) пишет
    category = message.channel.category.name if getattr(message.channel, "category", None) else "—"
    emb = discord.Embed(
        title="💬 Сообщение",
        color=ACCENT,
        timestamp=discord.utils.utcnow())
    emb.add_field(name="Автор", value=f"{message.author.mention} (`{message.author}`)", inline=True)
    emb.add_field(name="Группа", value=category, inline=True)
    emb.add_field(name="Канал", value=message.channel.mention, inline=True)
    emb.add_field(name="Текст", value=_cut(message.content), inline=False)
    if message.attachments:
        emb.add_field(
            name="Вложения",
            value="\n".join(a.url for a in message.attachments[:5]),
            inline=False)
    emb.set_footer(text=f"ID: {message.author.id}")
    await send_log(LOG_MSG_CHANNEL_ID, emb)

    content = message.content.lower()
    if any(w in content for w in BANNED_WORDS):
        try:
            await message.delete()
        except (discord.Forbidden, discord.HTTPException):
            pass
        await message.channel.send(
            f"{message.author.mention}, следи за речью.", delete_after=5)
        return
    await bot.process_commands(message)


# ═══════════════ ЛОГ ДЕЙСТВИЙ + ПРИВЕТСТВИЕ ═══════════════
@bot.listen()
async def on_member_join(member):
    emb = discord.Embed(
        title="📥 Вход в сообщество",
        description=f"{member.mention} (`{member}`)\n"
                    f"Аккаунт создан: <t:{int(member.created_at.timestamp())}:R>",
        color=0x2ECC71,
        timestamp=discord.utils.utcnow())
    emb.set_footer(text=f"ID: {member.id}")
    await send_log(LOG_ACT_CHANNEL_ID, emb)

    ch = bot.get_channel(WELCOME_CHANNEL_ID)
    if ch:
        created = member.created_at.strftime("%d.%m.%Y %H:%M")
        now = discord.utils.utcnow().strftime("%d/%m/%Y %H:%M")
        w = discord.Embed(
            title="🎉 Добро пожаловать на сервер!",
            description=(
                f"Добро пожаловать {member.mention} на сервер! "
                f"Мы теперь **{member.guild.member_count}** участников."),
            color=0x5865F2)
        w.add_field(name="👤 Новый участник", value=member.mention, inline=False)
        w.add_field(name="📊 Всего участников",
                    value=f"{member.guild.member_count} members", inline=False)
        w.add_field(name="📅 Аккаунт создан", value=created, inline=False)
        w.set_thumbnail(url=member.display_avatar.url)
        w.set_footer(text=f"ID: {member.id} · {now}")
        try:
            await ch.send(embed=w)
        except (discord.Forbidden, discord.HTTPException):
            pass


@bot.listen()
async def on_member_remove(member):
    emb = discord.Embed(
        title="📤 Выход из сообщества",
        description=f"{member.mention} (`{member}`)",
        color=RED,
        timestamp=discord.utils.utcnow())
    emb.set_footer(text=f"ID: {member.id}")
    await send_log(LOG_ACT_CHANNEL_ID, emb)


@bot.listen()
async def on_message_delete(message):
    if message.author.bot:
        return
    emb = discord.Embed(
        title="🗑️ Сообщение удалено",
        color=RED,
        timestamp=discord.utils.utcnow())
    emb.add_field(name="Автор", value=f"{message.author.mention} (`{message.author}`)", inline=True)
    emb.add_field(name="Канал", value=message.channel.mention, inline=True)
    emb.add_field(name="Текст", value=_cut(message.content), inline=False)
    emb.set_footer(text=f"ID: {message.author.id}")
    await send_log(LOG_ACT_CHANNEL_ID, emb)


@bot.listen()
async def on_message_edit(before, after):
    if before.author.bot or before.content == after.content:
        return
    emb = discord.Embed(
        title="✏️ Сообщение отредактировано",
        color=GOLD,
        timestamp=discord.utils.utcnow())
    emb.add_field(name="Автор", value=f"{before.author.mention} (`{before.author}`)", inline=True)
    emb.add_field(name="Канал", value=before.channel.mention, inline=True)
    emb.add_field(name="Было", value=_cut(before.content), inline=False)
    emb.add_field(name="Стало", value=_cut(after.content), inline=False)
    if after.jump_url:
        emb.add_field(name="Ссылка", value=f"[перейти]({after.jump_url})", inline=False)
    emb.set_footer(text=f"ID: {before.author.id}")
    await send_log(LOG_ACT_CHANNEL_ID, emb)


@bot.listen()
async def on_member_update(before, after):
    added = [r for r in after.roles if r not in before.roles]
    removed = [r for r in before.roles if r not in after.roles]
    if not added and not removed:
        return
    parts = []
    if added:
        parts.append("Выданы: " + ", ".join(r.mention for r in added))
    if removed:
        parts.append("Сняты: " + ", ".join(r.mention for r in removed))
    emb = discord.Embed(
        title="🎭 Изменение ролей",
        description=f"{after.mention} (`{after}`)\n" + "\n".join(parts),
        color=GOLD,
        timestamp=discord.utils.utcnow())
    emb.set_footer(text=f"ID: {after.id}")
    await send_log(LOG_ACT_CHANNEL_ID, emb)


# ═══════════════ ЗАЯВКИ НА ВСТУПЛЕНИЕ ═══════════════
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
        ok = any(interaction.user.get_role(r) for r in STAFF_ROLE_IDS)
        if not ok:
            await interaction.response.send_message(
                "Обрабатывать заявки могут только сотрудники.", ephemeral=True)
        return ok

    @discord.ui.button(label="✅ Принять", style=discord.ButtonStyle.green)
    async def accept(self, interaction, button):
        member = interaction.guild.get_member(self.applicant_id)
        role = interaction.guild.get_role(ACCEPTED_ROLE_ID)
        if member and role:
            await member.add_roles(role)
            try:
                await member.send(
                    embed=discord.Embed(
                        title="✅ ЗАЯВКА ПРИНЯТА",
                        description="Твоя заявка в УФСБ **принята**! Добро пожаловать на службу.",
                        color=0x2e7d32)
                    .set_footer(text=FOOTER))
            except (discord.Forbidden, discord.HTTPException):
                pass
        await interaction.response.edit_message(
            content=f"Заявка от <@{self.applicant_id}> — **принята** {interaction.user.mention}",
            view=None)

    @discord.ui.button(label="❌ Отклонить", style=discord.ButtonStyle.red)
    async def reject(self, interaction, button):
        member = interaction.guild.get_member(self.applicant_id)
        if member:
            try:
                await member.send(
                    embed=discord.Embed(
                        title="❌ ЗАЯВКА ОТКЛОНЕНА",
                        description="К сожалению, твоя заявка в УФСБ **отклонена**. "
                                    "Ты можешь подать её повторно позже.",
                        color=RED)
                    .set_footer(text=FOOTER))
            except (discord.Forbidden, discord.HTTPException):
                pass
        await interaction.response.edit_message(
            content=f"Заявка от <@{self.applicant_id}> — **отклонена** {interaction.user.mention}",
            view=None)


@bot.command(name="заявка")
async def apply(ctx):
    if str(ctx.author.id) in leader_data["blocked"]:
        return await ctx.author.send(
            embed=discord.Embed(
                title="⛔ ДОСТУП ОГРАНИЧЕН",
                description="Вы заблокированы руководством. Подача заявок недоступна.",
                color=RED)
            .set_footer(text=FOOTER))

    try:
        await ctx.author.send(
            "📝 Заполни заявку на вступление в УФСБ. Я задам несколько вопросов — "
            "отвечай на каждое сообщение.")
    except discord.Forbidden:
        return await ctx.send(
            f"{ctx.author.mention}, открой мне ЛС "
            "(Настройки сервера → права ЛС от участников), чтобы подать заявку.",
            delete_after=15)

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

    embed = discord.Embed(title="📄 Новая заявка на вступление", color=ACCENT)
    embed.add_field(name="Участник", value=f"{ctx.author.mention} (`{ctx.author}`)", inline=False)
    for question, answer in zip(QUESTIONS, answers):
        embed.add_field(name=question.split(" ", 1)[1], value=_cut(answer, 1024), inline=False)
    embed.set_footer(text=f"{FOOTER} · Заявка принята в обработку")

    channel = bot.get_channel(APPLICATIONS_CHANNEL_ID)
    if channel:
        await channel.send(embed=embed, view=ApplicationView(ctx.author.id))
        await ctx.author.send(
            embed=discord.Embed(
                description="✅ Заявка отправлена! Ожидай решения сотрудников.",
                color=ACCENT))
    else:
        await ctx.author.send("Канал заявок не найден — сообщите администрации.")


# ═══════════════════════════════════════════════════════
# ═══════════════ ПАНЕЛЬ ЛИДЕРА УФСБ ═════════════════════
# ═══════════════════════════════════════════════════════
def get_member(user_id):
    guild = bot.get_guild(GUILD_ID)
    return guild.get_member(user_id) if guild else None


def is_leader_user(user_id):
    m = get_member(user_id)
    return bool(m) and any(r.id in LEADER_ROLE_IDS for r in m.roles)


def panel_embed():
    blocked = len(leader_data["blocked"])
    vyp = len(leader_data["vypovory"])
    e = discord.Embed(
        title="🎖️ ПАНЕЛЬ ЛИДЕРА",
        description=(
            "**УФСБ Sandow Russia** · командный терминал руководства\n"
            "Выберите раздел в меню ниже — действия выполняются мгновенно.\n"
            "Совет: для полных списков открывайте панель через /lmenu на сервере."),
        color=ACCENT)
    e.add_field(name="📋 Состав", value="Выговоры · блокировки · удаление из состава", inline=False)
    e.add_field(name="📢 События", value="Публикация мероприятий и архив", inline=True)
    e.add_field(name="🎭 Роли", value="Выдача и снятие любых ролей", inline=True)
    e.add_field(
        name="📊 Статистика",
        value=f"Выговоров: **{vyp}** · Заблокировано: **{blocked}**",
        inline=False)
    e.set_footer(text=f"{FOOTER} · Доступ: руководство")
    return e


# ---------- Модальное окно: причина ----------
class ReasonModal(discord.ui.Modal):
    def __init__(self, action, target):
        titles = {"vypovor": "Выдать выговор", "unvyg": "Снять выговоры",
                  "block": "Заблокировать", "unblock": "Разблокировать"}
        self.action, self.target = action, target
        optional = action in ("unvyg", "unblock")
        super().__init__(title=titles[action])
        self.reason = discord.ui.TextInput(
            label="Комментарий" if optional else "Причина",
            style=discord.TextStyle.paragraph, max_length=300,
            required=not optional)
        self.add_item(self.reason)

    async def on_submit(self, interaction):
        uid = str(self.target.id)
        if self.action == "vypovor":
            n = leader_data["vypovory"].get(uid, 0) + 1
            leader_data["vypovory"][uid] = n
            _ld_save()
            try:
                await self.target.send(
                    embed=discord.Embed(
                        title="⚠️ ВЫГОВОР",
                        description=f"Вам выдан выговор **№{n}**.\nПричина: {self.reason}",
                        color=GOLD)
                    .set_footer(text=FOOTER))
            except (discord.Forbidden, discord.HTTPException):
                pass
            msg = f"✅ Выговор №{n} выдан **{self.target.display_name}**"
        elif self.action == "unvyg":
            leader_data["vypovory"].pop(uid, None)
            _ld_save()
            msg = f"🧹 Выговоры **{self.target.display_name}** сняты"
        elif self.action == "block":
            if uid not in leader_data["blocked"]:
                leader_data["blocked"].append(uid)
            _ld_save()
            try:
                await self.target.send(
                    embed=discord.Embed(
                        title="⛔ БЛОКИРОВКА",
                        description=f"Вы заблокированы руководством.\nПричина: {self.reason}",
                        color=RED)
                    .set_footer(text=FOOTER))
            except (discord.Forbidden, discord.HTTPException):
                pass
            msg = f"🔒 **{self.target.display_name}** заблокирован"
        else:
            if uid in leader_data["blocked"]:
                leader_data["blocked"].remove(uid)
            _ld_save()
            msg = f"🔓 **{self.target.display_name}** разблокирован"
        await interaction.response.send_message(
            embed=discord.Embed(description=msg, color=ACCENT), ephemeral=True)


# ---------- Выбор участника ----------
class TargetSelectView(discord.ui.View):
    def __init__(self, action):
        super().__init__(timeout=180)
        self.action = action
        select = discord.ui.UserSelect(placeholder="Выберите участника")

        async def pick(interaction):
            await interaction.response.send_modal(
                ReasonModal(self.action, select.values[0]))
        select.callback = pick
        self.add_item(select)


# ---------- Создание события ----------
class EventModal(discord.ui.Modal, title="Создание события"):
    name = discord.ui.TextInput(label="Название события", max_length=80,
                                placeholder="Например: Строевой смотр")
    date = discord.ui.TextInput(label="Дата и время (ДД.ММ.ГГГГ ЧЧ:ММ)",
                                max_length=60, placeholder="28.12.2026 19:00")
    desc = discord.ui.TextInput(label="Описание события",
                                style=discord.TextStyle.paragraph,
                                max_length=800, required=False)

    async def on_submit(self, interaction):
        guild = interaction.guild or bot.get_guild(GUILD_ID)
        if not guild:
            return await interaction.response.send_message(
                "❌ Бот не видит сервер — проверьте GUILD_ID", ephemeral=True)
        emb = discord.Embed(
            title=f"📢 {self.name}",
            description=_cut(self.desc, 800) if str(self.desc).strip() else "Подробности уточняются",
            color=ACCENT)
        emb.add_field(name="🗓 Дата и время", value=f"```{self.date}```")
        emb.set_footer(text=f"{FOOTER} · Событие ведомства")

        note = "✅ Анонс опубликован"
        raw = str(self.date).strip().replace("\u00a0", " ").replace("\u202f", " ")
        try:
            start = datetime.strptime(raw, "%d.%m.%Y %H:%M").astimezone()
            end = start + timedelta(hours=2)
            try:
                await guild.create_scheduled_event(
                    name=str(self.name),
                    description=_cut(self.desc, 1000),
                    scheduled_start_time=start,
                    scheduled_end_time=end,
                    entity_type=discord.EntityType.external,
                    location=str(EVENTS_CHANNEL_ID))
                note += " + создано событие сервера"
            except discord.Forbidden:
                note = "⚠️ Анонс опубликован, но событие не создано: нет права «Управлять событиями»"
            except discord.HTTPException as err:
                note = f"⚠️ Анонс опубликован, событие не создано ({err})"
        except ValueError:
            note = "⚠️ Дата не распознана (нужен формат ДД.ММ.ГГГГ ЧЧ:ММ)"

        # Архив событий
        events = _arc_load()
        events.append({
            "name": str(self.name),
            "date": raw,
            "desc": str(self.desc).strip(),
            "author": str(interaction.user),
            "created": datetime.now().strftime("%d.%m.%Y %H:%M"),
        })
        _arc_save(events)

        ch = bot.get_channel(EVENTS_CHANNEL_ID)
        if ch:
            try:
                await ch.send(content="@everyone", embed=emb)
            except discord.Forbidden:
                emb2 = discord.Embed(
                    title=f"📢 {self.name}",
                    description=(_cut(self.desc, 800) if str(self.desc).strip()
                                 else "Подробности уточняются")
                                + "\n\n**🗓 Дата:** " + raw,
                    color=ACCENT)
                emb2.set_footer(text=f"{FOOTER} · Событие ведомства")
                await ch.send(embed=emb2)
            await interaction.response.send_message(
                embed=discord.Embed(description=note, color=ACCENT), ephemeral=True)
        else:
            await interaction.response.send_message(
                "❌ Канал событий не найден — проверьте EVENTS_CHANNEL_ID",
                ephemeral=True)


# ---------- Выдача и снятие ролей ----------
class RoleManageView(discord.ui.View):
    def __init__(self, mode):
        super().__init__(timeout=180)
        self.mode = mode
        self.member = None
        self.role = None

        user_sel = discord.ui.UserSelect(placeholder="1. Выберите сотрудника")
        role_sel = discord.ui.RoleSelect(placeholder="2. Выберите роль")

        async def pick_user(interaction):
            self.member = user_sel.values[0]
            await self._apply(interaction)

        async def pick_role(interaction):
            self.role = role_sel.values[0]
            await self._apply(interaction)

        user_sel.callback = pick_user
        role_sel.callback = pick_role
        self.add_item(user_sel)
        self.add_item(role_sel)

    async def _apply(self, interaction):
        if not self.member or not self.role:
            return await interaction.response.defer()
        me = interaction.guild.me
        if me.top_role <= self.role:
            return await interaction.response.send_message(
                "❌ Роль выше роли бота — поднимите её в иерархии", ephemeral=True)
        try:
            if self.mode == "give":
                await self.member.add_roles(self.role, reason="Панель лидера")
                msg = f"➕ Роль {self.role.mention} выдана **{self.member.display_name}**"
            else:
                await self.member.remove_roles(self.role, reason="Панель лидера")
                msg = f"➖ Роль {self.role.mention} снята с **{self.member.display_name}**"
            await interaction.response.send_message(
                embed=discord.Embed(description=msg, color=ACCENT), ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ У бота нет права «Управлять ролями»", ephemeral=True)


# ---------- Удаление из состава ----------
class RemoveView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)
        select = discord.ui.UserSelect(placeholder="Выберите сотрудника")

        async def pick(interaction):
            member = select.values[0]
            roles = [r for r in member.roles if r.id in ROSTER_ROLE_IDS]
            if not roles:
                return await interaction.response.send_message(
                    "У него нет служебных ролей", ephemeral=True)
            await member.remove_roles(*roles, reason="Панель лидера")
            await interaction.response.send_message(
                embed=discord.Embed(
                    description=f"🗑️ **{member.display_name}** удалён из состава "
                                f"(снято ролей: {len(roles)})", color=ACCENT),
                ephemeral=True)
        select.callback = pick
        self.add_item(select)


# ---------- Модалка вызова (кнопка в панели) ----------
class CallModal(discord.ui.Modal, title="🚨 Срочный вызов"):
    reason = discord.ui.TextInput(
        label="Причина вызова",
        style=discord.TextStyle.paragraph,
        placeholder="Опишите, зачем требуется руководство",
        max_length=500,
        required=True)

    async def on_submit(self, interaction):
        now = datetime.now().timestamp()
        last = _call_cooldowns.get(interaction.user.id, 0)
        if now - last < 300:
            return await interaction.response.send_message(
                f"⏳ Вызов будет доступен через {int(300 - (now - last))} с.",
                ephemeral=True)
        _call_cooldowns[interaction.user.id] = now
        source = interaction.channel if interaction.guild else None
        msg = await _do_call(interaction.user, str(self.reason), source)
        await interaction.response.send_message(
            embed=discord.Embed(description=msg, color=ACCENT), ephemeral=True)


# ---------- Главная панель ----------
class LeaderPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)

    @discord.ui.select(placeholder="📋 Управление составом", row=0, options=[
        discord.SelectOption(label="Состав ведомства", value="roster", emoji="📋",
                             description="Список сотрудников с выговорами"),
        discord.SelectOption(label="Выдать выговор", value="vypovor", emoji="⚠️"),
        discord.SelectOption(label="Снять выговоры", value="unvyg", emoji="🧹"),
        discord.SelectOption(label="Заблокировать", value="block", emoji="🔒"),
        discord.SelectOption(label="Разблокировать", value="unblock", emoji="🔓"),
        discord.SelectOption(label="Удалить из состава", value="remove", emoji="🗑️"),
    ])
    async def staff_menu(self, interaction, select):
        if not is_leader_user(interaction.user.id):
            return await interaction.response.send_message(
                "⛔ Доступ только для руководства", ephemeral=True)
        v = select.values[0]
        if v in ("vypovor", "unvyg", "block", "unblock"):
            await interaction.response.send_message(view=TargetSelectView(v), ephemeral=True)
        elif v == "remove":
            await interaction.response.send_message(view=RemoveView(), ephemeral=True)
        elif v == "roster":
            await self._show_roster(interaction)

    async def _show_roster(self, interaction):
        guild = bot.get_guild(GUILD_ID)
        members = [m for m in guild.members
                   if any(r.id in ROSTER_ROLE_IDS for r in m.roles)]
        if not members:
            return await interaction.response.send_message("Состав пуст", ephemeral=True)
        lines = []
        for m in members:
            v = leader_data["vypovory"].get(str(m.id), 0)
            b = " 🔒" if str(m.id) in leader_data["blocked"] else ""
            lines.append(f"• {m.display_name}{b} — выговоров: {v}")
        await interaction.response.send_message(
            embed=discord.Embed(
                title="📋 Состав ведомства",
                description="\n".join(lines)[:1990], color=ACCENT),
            ephemeral=True)

    @discord.ui.button(label="Создать событие", emoji="📢",
                       style=discord.ButtonStyle.primary, row=1)
    async def event_btn(self, interaction, button):
        if not is_leader_user(interaction.user.id):
            return await interaction.response.send_message(
                "⛔ Доступ только для руководства", ephemeral=True)
        await interaction.response.send_modal(EventModal())

    @discord.ui.button(label="Архив событий", emoji="📚",
                       style=discord.ButtonStyle.secondary, row=1)
    async def archive_btn(self, interaction, button):
        if not is_leader_user(interaction.user.id):
            return await interaction.response.send_message(
                "⛔ Доступ только для руководства", ephemeral=True)
        events = _arc_load()
        if not events:
            return await interaction.response.send_message(
                "Архив пуст — события ещё не создавались", ephemeral=True)
        lines = []
        for ev in list(reversed(events))[:10]:
            lines.append(
                f"• **{ev.get('name', '—')}** — {ev.get('date', '—')}\n"
                f"  создал: {ev.get('author', '—')} · {ev.get('created', '—')}")
        await interaction.response.send_message(
            embed=discord.Embed(
                title="📚 Архив событий (последние 10)",
                description="\n".join(lines)[:1990], color=ACCENT),
            ephemeral=True)

    @discord.ui.button(label="Выдать роль", emoji="➕",
                       style=discord.ButtonStyle.success, row=2)
    async def give_btn(self, interaction, button):
        if not is_leader_user(interaction.user.id):
            return await interaction.response.send_message(
                "⛔ Доступ только для руководства", ephemeral=True)
        await interaction.response.send_message(view=RoleManageView("give"), ephemeral=True)

    @discord.ui.button(label="Снять роль", emoji="➖",
                       style=discord.ButtonStyle.danger, row=2)
    async def take_btn(self, interaction, button):
        if not is_leader_user(interaction.user.id):
            return await interaction.response.send_message(
                "⛔ Доступ только для руководства", ephemeral=True)
        await interaction.response.send_message(view=RoleManageView("take"), ephemeral=True)

    @discord.ui.button(label="Вызов", emoji="🚨",
                       style=discord.ButtonStyle.danger, row=2)
    async def call_btn(self, interaction, button):
        if not is_leader_user(interaction.user.id):
            return await interaction.response.send_message(
                "⛔ Доступ только для руководства", ephemeral=True)
        await interaction.response.send_modal(CallModal())


# ---------- Открытие панели: /lmenu и !меню ----------
def setup_leader_panel(b):
    async def _open(interaction=None, ctx=None):
        user = interaction.user if interaction else ctx.author
        if not is_leader_user(user.id):
            msg = "⛔ Доступ только для руководства."
            if interaction:
                await interaction.response.send_message(msg, ephemeral=True)
            else:
                await ctx.send(msg, delete_after=8)
            return
        emb = panel_embed()
        if interaction:
            await interaction.response.send_message(
                embed=emb, view=LeaderPanel(), ephemeral=True)
        else:
            await ctx.author.send(embed=emb, view=LeaderPanel())

    @b.tree.command(name="lmenu", description="Панель лидера УФСБ (только для руководства)")
    async def lmenu(interaction):
        await _open(interaction=interaction)

    @b.command(name="меню")
    async def меню(ctx):
        await _open(ctx=ctx)


setup_leader_panel(bot)

# ═══════════════ ЗАПУСК ═══════════════
bot.run(TOKEN)
