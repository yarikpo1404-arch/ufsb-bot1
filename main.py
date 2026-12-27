# -*- coding: utf-8 -*-
# ============================================================
#  UFSB BOT v2.0 — бот управления сообществом для Discord
#  Python 3.10+  |  pip install -U discord.py
#  Настройка — в файле config.json (рядом с этим файлом)
# ============================================================

import json
import re
import sqlite3
import asyncio
import datetime
from collections import defaultdict, deque

import discord
from discord import app_commands
from discord.ext import commands

VERSION = "2.0"
START_TIME = datetime.datetime.now()

# ---------------- КОНФИГ ----------------
with open("config.json", encoding="utf-8") as f:
    CONFIG = json.load(f)

# ---------------- БАЗА ДАННЫХ ----------------
db = sqlite3.connect("bot.db")
db.execute("""CREATE TABLE IF NOT EXISTS warns (
    user_id INTEGER PRIMARY KEY, count INTEGER DEFAULT 0, reasons TEXT DEFAULT '')""")
db.execute("""CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, description TEXT,
    author_id INTEGER, created_at TEXT, status TEXT DEFAULT 'активно', message_id INTEGER DEFAULT 0)""")
db.execute("""CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, user_id INTEGER,
    user_name TEXT, action TEXT, moderator TEXT, details TEXT)""")
db.execute("""CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, user_id INTEGER,
    user_name TEXT, channel TEXT, content TEXT)""")
db.execute("""CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, channel_id INTEGER,
    answers TEXT, status TEXT DEFAULT 'на рассмотрении', created_at TEXT, message_id INTEGER DEFAULT 0)""")
db.commit()

def fmt(dt):
    return dt.strftime("%d.%m.%Y %H:%M")

def add_log(user, action, moderator="Система", details=""):
    db.execute(
        "INSERT INTO logs (ts, user_id, user_name, action, moderator, details) VALUES (?,?,?,?,?,?)",
        (fmt(datetime.datetime.now()),
         user.id if hasattr(user, "id") else 0,
         str(user), action, moderator, details))
    db.commit()

def get_warns(uid):
    row = db.execute("SELECT count FROM warns WHERE user_id=?", (uid,)).fetchone()
    return row[0] if row else 0

def set_warns(uid, count, reason=""):
    row = db.execute("SELECT reasons FROM warns WHERE user_id=?", (uid,)).fetchone()
    reasons = (row[0] if row else "")
    if reason:
        reasons = (reasons + " | " + reason).strip(" |")
    db.execute("INSERT OR REPLACE INTO warns VALUES (?,?,?)", (uid, count, reasons))
    db.commit()

def is_leader(member):
    role = member.guild.get_role(CONFIG["leader_role_id"])
    return role is not None and role in member.roles

# ---------------- БОТ ----------------
intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.reactions = True

bot = commands.Bot(command_prefix="!", intents=intents,
                   help_command=None, case_insensitive=True)
tree = bot.tree

APP_STATE = {}      # пользователь -> текущая заявка (ЛС-опрос)
SPAM_LIMIT = 6
SPAM_WINDOW = 6.0
msg_times = defaultdict(lambda: deque(maxlen=SPAM_LIMIT))
INVITE_RE = re.compile(r"(discord\.(gg|io|me)|discordapp\.com/invite)", re.I)
ID_RE = re.compile(r"\d{15,20}")

def parse_id(text):
    m = ID_RE.search(text or "")
    return int(m.group(1)) if m else None

def parse_member(text, guild):
    uid = parse_id(text)
    return guild.get_member(uid) if uid else None

def parse_role(text, guild):
    rid = parse_id(text)
    return guild.get_role(rid) if rid else None

async def send_log(guild, title, desc, color=0xED4245):
    ch = guild.get_channel(CONFIG.get("log_channel_id", 0))
    if ch:
        e = discord.Embed(title=title, description=desc, color=color, timestamp=discord.utils.utcnow())
        try:
            await ch.send(embed=e)
        except discord.Forbidden:
            pass

# ================= АНТИ-НАРУШЕНИЯ =================
async def automod(message):
    guild = message.guild
    author = message.author
    if is_leader(author):
        return False
    content = message.content or ""

    #invite-ссылки
    if INVITE_RE.search(content) and not is_leader(author):
        await message.delete()
        await message.channel.send(f"🚫 {author.mention}, реклама чужих серверов запрещена!", delete_after=8)
        add_log(author, "Антиреклама", details=content[:200])
        await send_log(guild, "🚫 Антиреклама", f"{author.mention} — удалено сообщение с инвайт-ссылкой.")
        return True

    #запрещённые слова
    low = content.lower()
    for w in CONFIG.get("bad_words", []):
        if w and w in low:
            await message.delete()
            await message.channel.send(f"🧼 {author.mention}, следите за культурой речи!", delete_after=8)
            add_log(author, "Запрещённое слово", details=content[:200])
            await send_log(guild, "🧼 Запрещённое слово", f"{author.mention} в {message.channel.mention}: `{content[:100]}`")
            return True

    #спам
    now = datetime.datetime.now().timestamp()
    dq = msg_times[author.id]
    dq.append(now)
    if len(dq) >= SPAM_LIMIT and now - dq[0] <= SPAM_WINDOW:
        msg_times[author.id].clear()
        try:
            await author.timeout(datetime.timedelta(minutes=2), reason="Спам")
        except discord.Forbidden:
            pass
        add_log(author, "Спам (мут 2 мин)")
        await send_log(guild, "⏱ Спам", f"{author.mention} замучен на 2 минуты.")
        return True

    #массовые упоминания
    if len(message.mentions) >= 5 and not author.guild_permissions.mention_everyone:
        try:
            await author.timeout(datetime.timedelta(minutes=5), reason="Массовые упоминания")
        except discord.Forbidden:
            pass
        add_log(author, "Массовые упоминания (мут 5 мин)")
        await send_log(guild, "📣 Масс-упоминания", f"{author.mention} замучен на 5 минут.")
        return True
    return False

# ================= ПРИВЕТСТВИЕ =================
@bot.event
async def on_member_join(member):
    ch = member.guild.get_channel(CONFIG.get("welcome_channel_id", 0))
    if not ch:
        return
    e = discord.Embed(
        title="🎉 Welcome to the server!",
        description=f"Welcome {member.mention} to the server! We are now **{member.guild.member_count}** members.",
        color=0x5865F2)
    e.add_field(name="👤 New Member", value=member.mention, inline=False)
    e.add_field(name="📊 Total Count", value=f"{member.guild.member_count} members", inline=True)
    e.add_field(name="📅 Account Created", value=fmt(member.created_at), inline=True)
    footer = f"ID: {member.id} • {fmt(datetime.datetime.now())}"
    if CONFIG.get("welcome_footer"):
        footer = CONFIG["welcome_footer"] + "\n" + footer
    e.set_footer(text=footer)
    e.set_thumbnail(url=member.display_avatar.url)
    try:
        await ch.send(embed=e)
    except discord.Forbidden:
        pass
    add_log(member, "Присоединился к серверу")

@bot.event
async def on_member_remove(member):
    add_log(member, "Покинул сервер")
    await send_log(member.guild, "👋 Участник вышел", f"{member.mention} ({member}) покинул сервер.", 0x99AAB5)

@bot.event
async def on_message_delete(message):
    if message.author.bot or not message.guild:
        return
    add_log(message.author, "Удалённое сообщение", details=f"#{message.channel}: {message.content[:150]}")
    await send_log(message.guild, "🗑 Удалено сообщение",
                   f"Автор: {message.author.mention}\nКанал: {message.channel.mention}\n```{message.content[:300]}```",
                   0x99AAB5)

# ================= ЗАЯВКИ (!заявка) =================
QUESTIONS = CONFIG.get("questions", [
    "1️⃣ Ваше имя и возраст?",
    "2️⃣ Почему вы хотите вступить в наш состав?",
    "3️⃣ Есть ли у вас опыт в RP?",
    "4️⃣ Сколько времени вы готовы уделять проекту?",
])

async def handle_dm(message):
    uid = message.author.id
    if uid not in APP_STATE:
        return True
    st = APP_STATE[uid]
    st["answers"].append(message.content)
    st["step"] += 1
    if st["step"] < len(QUESTIONS):
        try:
            await message.author.send(f"📝 **Вопрос {st['step']+1}/{len(QUESTIONS)}**\n{QUESTIONS[st['step']]}")
        except discord.Forbidden:
            del APP_STATE[uid]
    else:
        guild = bot.get_guild(CONFIG["guild_id"])
        del APP_STATE[uid]
        if guild is None:
            return True
        channel = guild.get_channel(st["channel_id"])
        if channel is None:
            return True
        e = discord.Embed(title="📨 Новая заявка", color=0x57F287)
        e.set_author(name=str(message.author), icon_url=message.author.display_avatar.url)
        for i, q in enumerate(QUESTIONS):
            a = st["answers"][i] if i < len(st["answers"]) else "—"
            e.add_field(name=q.split(" ", 1)[1] if " " in q else q, value=a[:1000] or "—", inline=False)
        e.add_field(name="Канал подачи", value=channel.mention, inline=True)
        db.execute("INSERT INTO applications (user_id, channel_id, answers, status, created_at) VALUES (?,?,?,?,?)",
                   (uid, st["channel_id"], " || ".join(st["answers"]), "на рассмотрении", fmt(datetime.datetime.now())))
        db.commit()
        await channel.send(content=f"Заявка от {message.author.mention}", embed=e,
                           view=AppReviewView())
    return True

@bot.command(name="заявка")
async def zayavka(ctx):
    if str(ctx.channel.id) not in CONFIG["application_channels"]:
        return
    if ctx.author.id in APP_STATE:
        await ctx.send("⏳ У вас уже идёт заполнение заявки — проверьте личные сообщения.", delete_after=8)
        return
    APP_STATE[ctx.author.id] = {"channel_id": ctx.channel.id, "step": 0, "answers": []}
    try:
        await ctx.author.send(f"📝 **Заявка начата!**\n{QUESTIONS[0]}\n\n*Отвечайте сообщениями в личных сообщениях.*")
        await ctx.message.add_reaction("✅")
        await ctx.send(f"📨 {ctx.author.mention}, заявка отправлена вам в личные сообщения!", delete_after=10)
    except discord.Forbidden:
        del APP_STATE[ctx.author.id]
        await ctx.send(f"❌ {ctx.author.mention}, откройте личные сообщения, чтобы я мог отправить заявку!", delete_after=10)

class AppReviewView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="✅ Одобрить", style=discord.ButtonStyle.green, custom_id="app_accept")
    async def accept(self, interaction, button):
        if not is_leader(interaction.user):
            await interaction.response.send_message("❌ Только лидеры могут рассматривать заявки.", ephemeral=True)
            return
        row = db.execute("SELECT user_id, channel_id, status FROM applications WHERE message_id=?",
                         (interaction.message.id,)).fetchone()
        if not row:
            await interaction.response.send_message("⚠ Заявка не найдена в базе.", ephemeral=True)
            return
        uid, channel_id, status = row
        if status != "на рассмотрении":
            await interaction.response.send_message(f"⚠ Заявка уже обработана ({status}).", ephemeral=True)
            return
        db.execute("UPDATE applications SET status='одобрено' WHERE message_id=?", (interaction.message.id,))
        db.commit()
        role_id = CONFIG["application_channels"].get(str(channel_id))
        role = interaction.guild.get_role(role_id) if role_id else None
        member = interaction.guild.get_member(uid)
        if role and member:
            try:
                await member.add_roles(role, reason="Одобрена заявка")
            except discord.Forbidden:
                pass
        applicant = bot.get_user(uid)
        if applicant:
            try:
                await applicant.send(f"✅ Ваша заявка на сервере **{interaction.guild.name}** одобрена!"
                                     + (f" Выдана роль **{role.name}**." if role else ""))
            except discord.Forbidden:
                pass
        add_log(applicant or uid, "Заявка одобрена", interaction.user, f"роль: {role.name if role else '—'}")
        e = interaction.message.embeds[0]
        e.color = 0x57F287
        e.insert_field_at(0, name="Статус", value=f"✅ Одобрена — {interaction.user.mention}", inline=False)
        await interaction.response.edit_message(embed=e, view=None)

    @discord.ui.button(label="❌ Отклонить", style=discord.ButtonStyle.red, custom_id="app_reject")
    async def reject(self, interaction, button):
        if not is_leader(interaction.user):
            await interaction.response.send_message("❌ Только лидеры могут рассматривать заявки.", ephemeral=True)
            return
        row = db.execute("SELECT user_id, status FROM applications WHERE message_id=?",
                         (interaction.message.id,)).fetchone()
        if not row or row[1] != "на рассмотрении":
            await interaction.response.send_message("⚠ Заявка уже обработана или не найдена.", ephemeral=True)
            return
        db.execute("UPDATE applications SET status='отклонено' WHERE message_id=?", (interaction.message.id,))
        db.commit()
        applicant = bot.get_user(row[0])
        if applicant:
            try:
                await applicant.send(f"❌ Ваша заявка на сервере **{interaction.guild.name}** отклонена. Попробуйте позже.")
            except discord.Forbidden:
                pass
        add_log(applicant or row[0], "Заявка отклонена", interaction.user)
        e = interaction.message.embeds[0]
        e.color = 0xED4245
        e.insert_field_at(0, name="Статус", value=f"❌ Отклонена — {interaction.user.mention}", inline=False)
        await interaction.response.edit_message(embed=e, view=None)

# ================= ПАНЕЛЬ ЛИДЕРА =================
def leader_check(interaction):
    return is_leader(interaction.user)

class RolePickView(discord.ui.View):
    """Выдача/снятие роли: выбор участника и роли."""
    def __init__(self, give: bool):
        super().__init__(timeout=180)
        self.give = give
        self.member = None
        self.role = None

    @discord.ui.select(cls=discord.ui.UserSelect, placeholder="1️⃣ Выберите участника", min_values=1, max_values=1)
    async def pick_user(self, interaction, select):
        self.member = select.values[0]
        await interaction.response.defer()

    @discord.ui.select(cls=discord.ui.RoleSelect, placeholder="2️⃣ Выберите роль", min_values=1, max_values=1)
    async def pick_role(self, interaction, select):
        self.role = select.values[0]
        await interaction.response.defer()

    @discord.ui.button(label="✅ Выдать роль", style=discord.ButtonStyle.green, row=2)
    async def give_btn(self, interaction, button):
        await self._apply(interaction, True)

    @discord.ui.button(label="🚫 Снять роль", style=discord.ButtonStyle.red, row=2)
    async def take_btn(self, interaction, button):
        await self._apply(interaction, False)

    async def _apply(self, interaction, give):
        if not is_leader(interaction.user):
            await interaction.response.send_message("❌ Недостаточно прав.", ephemeral=True)
            return
        if not self.member or not self.role:
            await interaction.response.send_message("⚠ Сначала выберите участника и роль.", ephemeral=True)
            return
        try:
            if give:
                await self.member.add_roles(self.role, reason=f"Выдано лидером {interaction.user}")
                verb = "выдана"
            else:
                await self.member.remove_roles(self.role, reason=f"Снято лидером {interaction.user}")
                verb = "снята"
        except discord.Forbidden:
            await interaction.response.send_message("❌ У меня нет прав на эту роль (поставьте мою роль выше).", ephemeral=True)
            return
        add_log(self.member, f"Роль {verb}: {self.role.name}", interaction.user)
        await send_log(interaction.guild, "🎭 Роли",
                       f"{interaction.user.mention} {'выдал' if give else 'снял'} роль **{self.role.name}** "
                       f"{'участнику' if give else 'у участника'} {self.member.mention}", 0x5865F2)
        await interaction.response.edit_message(content=f"✅ Роль **{self.role.name}** {verb}: {self.member.mention}",
                                                embed=None, view=None)

class UserActionModal(discord.ui.Modal):
    """Модалка с участником и причиной (выговор/блок/снятие/вызов)."""
    def __init__(self, title, user_label="Участник (упоминание)", action=None, extra=None):
        super().__init__(title=title)
        self.action = action
        self.user_in = discord.ui.TextInput(label=user_label, placeholder="Например: @участник", max_length=100)
        self.reason_in = discord.ui.TextInput(label="Причина", style=discord.TextStyle.paragraph,
                                              required=False, max_length=500)
        self.add_item(self.user_in)
        self.add_item(self.reason_in)
        self.extra = extra

    async def on_submit(self, interaction):
        if not is_leader(interaction.user):
            await interaction.response.send_message("❌ Недостаточно прав.", ephemeral=True)
            return
        member = parse_member(self.user_in.value, interaction.guild)
        if member is None:
            await interaction.response.send_message("❌ Участник не найден. Укажите @упоминание или ID.", ephemeral=True)
            return
        reason = self.reason_in.value or "без причины"
        await self.action(interaction, member, reason)

class EventModal(discord.ui.Modal, title="📅 Создание события"):
    title_in = discord.ui.TextInput(label="Название события", max_length=100)
    desc_in = discord.ui.TextInput(label="Описание", style=discord.TextStyle.paragraph, max_length=1000)

    async def on_submit(self, interaction):
        if not is_leader(interaction.user):
            await interaction.response.send_message("❌ Недостаточно прав.", ephemeral=True)
            return
        ch = interaction.guild.get_channel(CONFIG.get("event_channel_id", 0))
        if ch is None:
            await interaction.response.send_message("❌ Канал событий не найден (проверьте config.json).", ephemeral=True)
            return
        eid = save_event_local(self.title_in.value, self.desc_in.value, interaction.user.id)
        e = discord.Embed(title=f"📅 {self.title_in.value}", description=self.desc_in.value, color=0xFEE75C)
        e.set_author(name=f"Событие создал {interaction.user}", icon_url=interaction.user.display_avatar.url)
        e.add_field(name="Создано", value=fmt(datetime.datetime.now()), inline=True)
        e.set_footer(text=f"ID события: {eid}")
        m = await ch.send(embed=e, view=EventFinishView())
        db.execute("UPDATE events SET message_id=? WHERE id=?", (m.id, eid))
        db.commit()
        add_log(interaction.user, "Создано событие", details=self.title_in.value)
        await interaction.response.send_message(f"✅ Событие опубликовано в {ch.mention}", ephemeral=True)

def save_event_local(title, description, author_id):
    cur = db.execute("INSERT INTO events (title, description, author_id, created_at, status) VALUES (?,?,?,?,?)",
                     (title, description, author_id, fmt(datetime.datetime.now()), "активно"))
    db.commit()
    return cur.lastrowid

class EventFinishView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🏁 Завершить и в архив", style=discord.ButtonStyle.grey, custom_id="event_done")
    async def done(self, interaction, button):
        if not is_leader(interaction.user):
            await interaction.response.send_message("❌ Только лидеры могут завершать события.", ephemeral=True)
            return
        db.execute("UPDATE events SET status='архив' WHERE message_id=?", (interaction.message.id,))
        db.commit()
        ch = interaction.guild.get_channel(CONFIG.get("archive_channel_id", 0))
        e = interaction.message.embeds[0]
        e.color = 0x99AAB5
        e.insert_field_at(0, name="Статус", value=f"🏁 Проведено — архивировал {interaction.user.mention}", inline=False)
        if ch:
            try:
                await ch.send(embed=e)
            except discord.Forbidden:
                pass
        add_log(interaction.user, "Событие в архив", details=e.title or "")
        await interaction.response.edit_message(embed=e, view=None)

class LeaderPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=600)

    async def need_leader(self, interaction):
        if not is_leader(interaction.user):
            await interaction.response.send_message("❌ Панель доступна только лидерам.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="🎭 Выдать роль", style=discord.ButtonStyle.success, row=0)
    async def give_role(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        await interaction.response.send_message(view=RolePickView(True), ephemeral=True)

    @discord.ui.button(label="🚫 Снять роль", style=discord.ButtonStyle.danger, row=0)
    async def take_role(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        await interaction.response.send_message(view=RolePickView(False), ephemeral=True)

    @discord.ui.button(label="👥 Состав", style=discord.ButtonStyle.primary, row=0)
    async def staff(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        role = interaction.guild.get_role(CONFIG["staff_role_id"])
        if role is None:
            await interaction.response.send_message("❌ Роль состава не найдена.", ephemeral=True)
            return
        lines = []
        for m in role.members[:50]:
            w = get_warns(m.id)
            lines.append(f"• {m.mention} — выговоров: **{w}/3**")
        e = discord.Embed(title=f"👥 Состав сотрудников ({len(role.members)})",
                          description="\n".join(lines) or "Состав пуст.", color=0x5865F2)
        await interaction.response.send_message(embed=e, ephemeral=True)

    @discord.ui.button(label="📅 Событие", style=discord.ButtonStyle.primary, row=0)
    async def event(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        await interaction.response.send_modal(EventModal())

    @discord.ui.button(label="📣 Вызов", style=discord.ButtonStyle.primary, row=0)
    async def call(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        await interaction.response.send_modal(CallModal())

    @discord.ui.button(label="🗄 Архив событий", style=discord.ButtonStyle.secondary, row=1)
    async def archive(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        rows = db.execute("SELECT title, description, created_at, author_id FROM events WHERE status='архiv' "
                          "OR status='архив' ORDER BY id DESC LIMIT 10").fetchall()
        if not rows:
            await interaction.response.send_message("🗄 Архив событий пуст.", ephemeral=True)
            return
        e = discord.Embed(title="🗄 Архив событий (последние 10)", color=0x99AAB5)
        for t, d, c, a in rows:
            e.add_field(name=f"{t} — {c}", value=(d or "—")[:200], inline=False)
        await interaction.response.send_message(embed=e, ephemeral=True)

    @discord.ui.button(label="⚠ Выговор", style=discord.ButtonStyle.danger, row=1)
    async def warn_give(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        await interaction.response.send_modal(UserActionModal(
            title="Выдача выговора",
            action=lambda i, m, r: asyncio.ensure_future(give_warn(i, m, r))))

    @discord.ui.button(label="✅ Снять выговор", style=discord.ButtonStyle.success, row=1)
    async def warn_take(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        await interaction.response.send_modal(UserActionModal(
            title="Снятие выговора", user_label="Участник (упоминание)",
            action=lambda i, m, r: asyncio.ensure_future(remove_warn(i, m))))

    @discord.ui.button(label="🔒 Заблокировать", style=discord.ButtonStyle.danger, row=1)
    async def block(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        await interaction.response.send_modal(UserActionModal(
            title="Блокировка участника", action=lambda i, m, r: asyncio.ensure_future(block_user(i, m, r))))

    @discord.ui.button(label="🔓 Разблокировать", style=discord.ButtonStyle.success, row=1)
    async def unblock(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        await interaction.response.send_modal(UserActionModal(
            title="Разблокировка участника", user_label="Участник (упоминание)",
            action=lambda i, m, r: asyncio.ensure_future(unblock_user(i, m))))

    @discord.ui.button(label="❌ Удалить из состава", style=discord.ButtonStyle.secondary, row=2)
    async def kick_staff(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        await interaction.response.send_modal(UserActionModal(
            title="Удаление из состава", action=lambda i, m, r: asyncio.ensure_future(remove_staff(i, m, r))))

    @discord.ui.button(label="📜 Логи", style=discord.ButtonStyle.secondary, row=2)
    async def logs_btn(self, interaction, button):
        if not await self.need_leader(interaction):
            return
        rows = db.execute("SELECT ts, user_name, action, moderator, details FROM logs ORDER BY id DESC LIMIT 15").fetchall()
        e = discord.Embed(title="📜 Последние действия", color=0x5865F2)
        if rows:
            e.description = "\n".join(f"`{ts}` **{user}** — {action} *(модер: {mod})* {d and '— ' + d[:80] or ''}"
                                      for ts, user, action, mod, d in rows)
        else:
            e.description = "Логов пока нет."
        msgs = db.execute("SELECT ts, user_name, channel, content FROM messages ORDER BY id DESC LIMIT 10").fetchall()
        if msgs:
            e2 = discord.Embed(title="💬 Последние сообщения в чатах", color=0x99AAB5)
            e2.description = "\n".join(f"`{ts}` **{u}** в #{c}: {content[:80]}" for ts, u, c, content in msgs)
            await interaction.response.send_message(embeds=[e, e2], ephemeral=True)
        else:
            await interaction.response.send_message(embed=e, ephemeral=True)

# ---- действия панели ----
async def give_warn(interaction, member, reason):
    count = get_warns(member.id) + 1
    set_warns(member.id, count, reason)
    add_log(member, f"Выговор {count}/3", interaction.user, reason)
    try:
        await member.send(f"⚠ Вам выдан выговор **({count}/3)** на сервере **{interaction.guild.name}**\n"
                          f"Причина: {reason}\n{'🚨 Это третий выговор — вы заблокированы!' if count >= 3 else 'При 3/3 выговора — блокировка.'}")
    except discord.Forbidden:
        pass
    await send_log(interaction.guild, "⚠ Выговор",
                   f"{interaction.user.mention} выдал выговор ({count}/3) {member.mention}\nПричина: {reason}")
    if count >= 3:
        await _apply_block(interaction.guild, member, "3/3 выговора")
    await interaction.response.send_message(f"✅ Выговор **({count}/3)** выдан {member.mention}.", ephemeral=True)

async def remove_warn(interaction, member):
    count = get_warns(member.id)
    if count == 0:
        await interaction.response.send_message(f"У {member.mention} и так 0 выговоров.", ephemeral=True)
        return
    count -= 1
    set_warns(member.id, count)
    add_log(member, f"Снят выговор ({count}/3)", interaction.user)
    await send_log(interaction.guild, "✅ Выговор снят",
                   f"{interaction.user.mention} снял выговор у {member.mention} (стало {count}/3)", 0x57F287)
    await interaction.response.send_message(f"✅ Выговор снят. Теперь у {member.mention} **{count}/3**.", ephemeral=True)

async def _apply_block(guild, member, reason):
    role = guild.get_role(CONFIG.get("blocked_role_id", 0))
    if role and member:
        try:
            await member.add_roles(role, reason=reason)
        except discord.Forbidden:
            pass
    try:
        await member.timeout(datetime.timedelta(days=1), reason=reason)
    except (discord.Forbidden, Exception):
        pass
    add_log(member, "Блокировка", details=reason)
    await send_log(guild, "🔒 Блокировка", f"{member.mention} заблокирован. Причина: {reason}")

async def block_user(interaction, member, reason):
    await _apply_block(interaction.guild, member, reason)
    await interaction.response.send_message(f"🔒 {member.mention} заблокирован. Причина: {reason}", ephemeral=True)

async def unblock_user(interaction, member):
    role = interaction.guild.get_role(CONFIG.get("blocked_role_id", 0))
    if role and role in member.roles:
        try:
            await member.remove_roles(role, reason=f"Разблокирован {interaction.user}")
        except discord.Forbidden:
            pass
    try:
        await member.timeout(None, reason=f"Разблокирован {interaction.user}")
    except (discord.Forbidden, Exception):
        pass
    add_log(member, "Разблокировка", interaction.user)
    await send_log(interaction.guild, "🔓 Разблокировка", f"{member.mention} разблокирован {interaction.user.mention}", 0x57F287)
    await interaction.response.send_message(f"🔓 {member.mention} разблокирован.", ephemeral=True)

async def remove_staff(interaction, member, reason):
    role = interaction.guild.get_role(CONFIG["staff_role_id"])
    if role and role in member.roles:
        try:
            await member.remove_roles(role, reason=f"Удалён из состава {interaction.user}: {reason}")
        except discord.Forbidden:
            await interaction.response.send_message("❌ Не хватает прав на эту роль.", ephemeral=True)
            return
    add_log(member, "Удалён из состава", interaction.user, reason)
    await send_log(interaction.guild, "❌ Удаление из состава",
                   f"{interaction.user.mention} удалил {member.mention} из состава. Причина: {reason}")
    await interaction.response.send_message(f"✅ {member.mention} удалён из состава.", ephemeral=True)

class CallModal(discord.ui.Modal, title="📣 Вызов"):
    user_in = discord.ui.TextInput(label="Кого вызвать (упоминание)", placeholder="@участник", max_length=100)
    where_in = discord.ui.TextInput(label="Куда: лс / сообщество", placeholder="лс или сообщество", max_length=20)
    text_in = discord.ui.TextInput(label="Текст вызова", style=discord.TextStyle.paragraph, max_length=500)

    async def on_submit(self, interaction):
        if not is_leader(interaction.user):
            await interaction.response.send_message("❌ Недостаточно прав.", ephemeral=True)
            return
        member = parse_member(self.user_in.value, interaction.guild)
        if member is None:
            await interaction.response.send_message("❌ Участник не найден.", ephemeral=True)
            return
        text = f"📣 **Вызов!**\nВас вызывает: {interaction.user.mention}\nПричина: {self.text_in.value}"
        where = self.where_in.value.strip().lower()
        if where.startswith("лс"):
            try:
                await member.send(text)
                ok = "отправлен в личные сообщения"
            except discord.Forbidden:
                ok = "не доставлен (ЛС закрыты)"
        else:
            ch = interaction.guild.get_channel(CONFIG.get("call_channel_id", 0)) or interaction.channel
            await ch.send(f"{member.mention}\n{text}")
            ok = f"опубликован в {ch.mention}"
        add_log(member, "Вызов", interaction.user, self.text_in.value[:100])
        await interaction.response.send_message(f"✅ Вызов {ok}.", ephemeral=True)

# ================= КОМАНДЫ =================
@bot.hybrid_command(name="lpanel", aliases=["панель", "leaderpanel"], description="Панель лидера (ЛС)")
async def lpanel(ctx):
    if ctx.author.bot:
        return
    if not is_leader(ctx.author):
        if ctx.interaction:
            await ctx.interaction.response.send_message("❌ Панель доступна только лидерам.", ephemeral=True)
        return
    e = discord.Embed(title="🛡 Панель лидера",
                      description="Все кнопки работают в личных сообщениях. Действия логируются.",
                      color=0x5865F2)
    e.set_footer(text=f"UFSB Bot v{VERSION}")
    try:
        await ctx.author.send(embed=e, view=LeaderPanelView())
    except discord.Forbidden:
        if ctx.interaction:
            await ctx.interaction.response.send_message("❌ Откройте личные сообщения, чтобы получить панель!", ephemeral=True)
        return
    if ctx.interaction:
        await ctx.interaction.response.send_message("✅ Панель отправлена вам в личные сообщения.", ephemeral=True)
    else:
        try:
            await ctx.message.add_reaction("✅")
        except discord.Forbidden:
            pass

@bot.hybrid_command(name="version", aliases=["версия", "ver"], description="Проверить работу бота")
async def version_cmd(ctx):
    up = datetime.datetime.now() - START_TIME
    days, rem = divmod(int(up.total_seconds()), 86400)
    hours, rem = divmod(rem, 3600)
    mins = rem // 60
    e = discord.Embed(title="✅ Бот работает!", color=0x57F287)
    e.add_field(name="Версия", value=f"UFSB Bot v{VERSION}", inline=True)
    e.add_field(name="Задержка", value=f"{round(bot.latency*1000)} мс", inline=True)
    e.add_field(name="Аптайм", value=f"{days}д {hours}ч {mins}м", inline=True)
    e.add_field(name="Серверов", value=str(len(bot.guilds)), inline=True)
    e.add_field(name="Пользователей в базе", value=str(db.execute("SELECT COUNT(*) FROM logs").fetchone()[0]) + " записей логов", inline=True)
    e.set_footer(text=f"Проверено: {fmt(datetime.datetime.now())}")
    if ctx.interaction:
        await ctx.interaction.response.send_message(embed=e)
    else:
        await ctx.send(embed=e)

@bot.command(name="помощь", aliases=["help", "команды"])
async def help_cmd(ctx):
    e = discord.Embed(title="📖 Команды бота", color=0x5865F2)
    e.add_field(name="!заявка", value="Подать заявку (в каналах заявлений, идёт по вопросам в ЛС)", inline=False)
    e.add_field(name="!lpanel или /lpanel (!панель)", value="Панель лидера в личных сообщениях", inline=False)
    e.add_field(name="!версия / /version", value="Проверить, работает ли бот", inline=False)
    e.set_footer(text=f"UFSB Bot v{VERSION}")
    await ctx.send(embed=e)

# ================= ГЛАВНЫЕ СОБЫТИЯ =================
@bot.event
async def on_message(message):
    if message.author.bot:
        return
    if message.guild is None:
        await handle_dm(message)
        await bot.process_commands(message)
        return

    # слежка: запись сообщений в базу
    db.execute("INSERT INTO messages (ts, user_id, user_name, channel, content) VALUES (?,?,?,?,?)",
               (fmt(datetime.datetime.now()), message.author.id, str(message.author),
                message.channel.name, (message.content or "")[:300]))
    db.commit()

    if await automod(message):
        return
    await bot.process_commands(message)

@bot.event
async def on_ready():
    bot.add_view(AppReviewView())
    bot.add_view(EventFinishView())
    try:
        synced = await bot.tree.sync()
        print(f"Синхронизировано slash-команд: {len(synced)}")
    except Exception as ex:
        print("Ошибка синхронизации:", ex)
    print(f"✅ UFSB Bot v{VERSION} запущен как {bot.user} (серверов: {len(bot.guilds)})")

if __name__ == "__main__":
    bot.run(CONFIG["token"])
