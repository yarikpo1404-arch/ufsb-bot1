# -*- coding: utf-8 -*-
# =====================================================================
#  UFSB-BOT v3.0 — бот управления сообществом для Discord
#  Python 3.10+  |  библиотека:  pip install -U discord.py
#
#  Возможности:
#   - приветствие новых участников (эмбед как на образце)
#   - заявка по команде !заявка (вопросы приходят в ЛС по одному)
#   - панель лидера: /lpanel или !панель (в личных сообщениях)
#   - выговоры 3/3 с авто-тайм-аутом, роли, состав, события, вызовы,
#     архив событий, блокировка, логи и слежка за чатами
#   - !версия / /version — проверка работоспособности
#   - база данных SQLite (bot.db) — ничего не теряется при перезапуске
# =====================================================================

import sqlite3
import time
import datetime as dt
import discord
from discord.ext import commands

# ==================== НАСТРОЙКИ (заполни!) ====================

TOKEN = "PASTE_YOUR_TOKEN_HERE"

GUILD_ID                = 0   # ID сервера
WELCOME_CHANNEL_ID      = 0   # канал приветствий
APPLICATION_CHANNEL_ID  = 0   # канал, где пишут !заявка
STAFF_REVIEW_CHANNEL_ID = 0   # канал, куда падают готовые заявки
CALL_CHANNEL_ID         = 0   # канал, куда уходят вызовы в сообщество
EVENTS_CHANNEL_ID       = 0   # канал событий
ARCHIVE_CHANNEL_ID      = 0   # канал архива событий
LOGS_CHANNEL_ID         = 0   # канал логов

LEADER_ROLE_ID  = 0   # роль "Лидер" (доступ к панели)
STAFF_ROLE_ID   = 0   # роль "Состав"
BLOCKED_ROLE_ID = 0   # роль "Заблокирован" (можно 0 — тогда тайм-аут)

APPLICATION_QUESTIONS = [
    "Ваш никнейм?",
    "Ваш возраст?",
    "Ваш часовой пояс и сколько времени онлайн?",
    "Почему хотите вступить к нам?",
    "Что можете дать команде?",
]

BAD_WORDS = [
    "example1", "example2",   # впиши свои запрещённые слова
]

SPAM_MESSAGES = 6        # сколько сообщений за отрезок считать флудом
SPAM_SECONDS  = 6        # отрезок в секундах
MAX_WARNS     = 3        # максимум выговоров
WARN_TIMEOUT_MINUTES = 60  # тайм-аут на 3-м выговоре
EMBED_COLOR   = 0x5865F2
BOT_VERSION   = "3.0"

# ==================== БАЗА ДАННЫХ ====================

db = sqlite3.connect("bot.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS warns (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, user_id INTEGER, moderator_id INTEGER, reason TEXT, created TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, title TEXT, description TEXT, event_time TEXT, author_id INTEGER, message_id INTEGER, archived INTEGER DEFAULT 0)")
db.execute("CREATE TABLE IF NOT EXISTS logs (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, action TEXT, moderator_id INTEGER, target_id INTEGER, details TEXT, created TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS activity (guild_id INTEGER, user_id INTEGER, cnt INTEGER DEFAULT 0, PRIMARY KEY (guild_id, user_id))")
db.commit()


def now_str():
    return discord.utils.utcnow().strftime("%d.%m.%Y %H:%M")


def warn_count(gid, uid):
    return db.execute(
        "SELECT COUNT(*) FROM warns WHERE guild_id=? AND user_id=?", (gid, uid)
    ).fetchone()[0]


def add_warn(gid, uid, mid, reason):
    db.execute(
        "INSERT INTO warns (guild_id, user_id, moderator_id, reason, created) VALUES (?,?,?,?,?)",
        (gid, uid, mid, reason, now_str()),
    )
    db.commit()
    return warn_count(gid, uid)


def remove_last_warn(gid, uid):
    row = db.execute(
        "SELECT id FROM warns WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 1",
        (gid, uid),
    ).fetchone()
    if row is None:
        return None
    db.execute("DELETE FROM warns WHERE id=?", (row[0],))
    db.commit()
    return warn_count(gid, uid)


def write_log(gid, action, moderator_id, target_id, details):
    db.execute(
        "INSERT INTO logs (guild_id, action, moderator_id, target_id, details, created) VALUES (?,?,?,?,?,?)",
        (gid, action, moderator_id or 0, target_id or 0, details, now_str()),
    )
    db.commit()

# ==================== ХЕЛПЕРЫ ====================


def parse_user(guild, text):
    if not text:
        return None
    t = text.strip().strip("<@!>").strip()
    if t.isdigit():
        m = guild.get_member(int(t))
        if m:
            return m
    t_low = text.strip().lower()
    for m in guild.members:
        if m.name.lower() == t_low or str(m).lower() == t_low or m.display_name.lower() == t_low:
            return m
    return None


def parse_role(guild, text):
    if not text:
        return None
    t = text.strip().strip("<@&>").strip()
    if t.isdigit():
        r = guild.get_role(int(t))
        if r:
            return r
    t_low = text.strip().lower()
    for r in guild.roles:
        if r.name.lower() == t_low:
            return r
    return None


def base_embed(title, description=None):
    return discord.Embed(title=title, description=description, color=EMBED_COLOR)


async def send_log_embed(guild, embed):
    ch = guild.get_channel(LOGS_CHANNEL_ID)
    if ch is None:
        return
    try:
        await ch.send(embed=embed)
    except discord.Forbidden:
        pass


async def log_action(guild, action, moderator_id=None, target_id=None, details=""):
    if guild is None:
        return
    write_log(guild.id, action, moderator_id, target_id, details)
    parts = ["**Действие:** " + action]
    if moderator_id:
        parts.append("**Модератор:** <@" + str(moderator_id) + ">")
    if target_id:
        parts.append("**Участник:** <@" + str(target_id) + ">")
    if details:
        parts.append("**Детали:** " + details)
    e = base_embed("📜 Лог", "\n".join(parts))
    e.set_footer(text=now_str())
    await send_log_embed(guild, e)


def is_leader(member):
    if member.guild_permissions.administrator:
        return True
    return any(r.id == LEADER_ROLE_ID for r in member.roles)

# ==================== ЗАПУСК БОТА ====================

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)
START_TIME = time.time()
app_sessions = {}    # заявки: user_id -> {"step": n, "answers": [...]}
spam_watch = {}      # анти-флуд: user_id -> [timestamp...]

# ==================== ПРИВЕТСТВИЕ ====================


@bot.event
async def on_member_join(member):
    ch = member.guild.get_channel(WELCOME_CHANNEL_ID)
    if ch:
        total = member.guild.member_count
        created = member.created_at.strftime("%d.%m.%Y %H:%M")
        e = base_embed(
            "🎉 Welcome to the server!",
            "Welcome " + member.mention + " to the server! We are now " + str(total) + " members.",
        )
        e.set_author(name=str(member), icon_url=member.display_avatar.url)
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name="👤 New Member", value=member.mention, inline=False)
        e.add_field(name="📊 Total Count", value=str(total) + " members", inline=False)
        e.add_field(name="📅 Account Created", value=created, inline=False)
        e.set_footer(text="ID: " + str(member.id) + " • " + now_str())
        try:
            await ch.send(embed=e)
        except discord.Forbidden:
            pass
    await log_action(member.guild, "Вход", target_id=member.id, details="Присоединился к серверу")


@bot.event
async def on_member_remove(member):
    await log_action(member.guild, "Выход", target_id=member.id, details="Покинул сервер")

# ==================== МОДЕРАЦИЯ И СЛЕЖКА ====================


@bot.event
async def on_message(message):
    if message.author.bot:
        return

    # --- личные сообщения: вопросы заявки ---
    if message.guild is None:
        sess = app_sessions.get(message.author.id)
        if sess:
            await app_step(message)
        return

    content = (message.content or "").lower()

    # --- запрещённые слова ---
    for w in BAD_WORDS:
        if w and w in content:
            try:
                await message.delete()
            except Exception:
                pass
            try:
                await message.author.timeout(dt.timedelta(minutes=5), reason="Запрещённое слово")
            except Exception:
                pass
            await log_action(message.guild, "Нарушение", bot.user.id, message.author.id,
                             "Запрещённое слово в #" + message.channel.name)
            return

    # --- анти-флуд ---
    dq = spam_watch.setdefault(message.author.id, [])
    dq.append(time.time())
    while dq and dq[0] < time.time() - SPAM_SECONDS:
        dq.pop(0)
    if len(dq) >= SPAM_MESSAGES:
        dq.clear()
        try:
            await message.author.timeout(dt.timedelta(minutes=5), reason="Флуд")
        except Exception:
            pass
        await log_action(message.guild, "Флуд", bot.user.id, message.author.id,
                         "Тайм-аут 5 минут в #" + message.channel.name)
        return

    # --- учёт активности (слежка за чатами) ---
    db.execute(
        "INSERT INTO activity (guild_id, user_id, cnt) VALUES (?,?,1) "
        "ON CONFLICT(guild_id, user_id) DO UPDATE SET cnt = cnt + 1",
        (message.guild.id, message.author.id),
    )
    db.commit()

    await bot.process_commands(message)


@bot.event
async def on_message_edit(before, after):
    if before.author.bot or before.content == after.content:
        return
    await log_action(before.guild, "Сообщение изменено", target_id=before.author.id,
                     details="#" + before.channel.name + ": " + (before.content or "")[:80]
                     + "  ->  " + (after.content or "")[:80])


@bot.event
async def on_message_delete(message):
    if message.author.bot:
        return
    await log_action(message.guild, "Сообщение удалено", target_id=message.author.id,
                     details="#" + message.channel.name + ": " + (message.content or "")[:120])

# ==================== ЗАЯВКИ ====================


@bot.command(name="заявка")
async def application_cmd(ctx):
    if APPLICATION_CHANNEL_ID and ctx.channel.id != APPLICATION_CHANNEL_ID:
        return
    uid = ctx.author.id
    if uid in app_sessions:
        try:
            await ctx.author.send("У тебя уже есть активная заявка — ответь на предыдущий вопрос.")
        except discord.Forbidden:
            pass
        return
    app_sessions[uid] = {"step": 0, "answers": []}
    try:
        await ctx.author.send(
            "📝 **Заявка начата!**\n\n❓ Вопрос 1/" + str(len(APPLICATION_QUESTIONS)) + "\n**"
            + APPLICATION_QUESTIONS[0] + "**"
        )
    except discord.Forbidden:
        app_sessions.pop(uid, None)
        await ctx.send("Я не могу написать тебе в ЛС — открой личные сообщения и попробуй снова.")
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass


async def app_step(message):
    sess = app_sessions.get(message.author.id)
    if not sess:
        return
    sess["answers"].append(message.content.strip())
    guild = bot.get_guild(GUILD_ID)
    if guild is None:
        app_sessions.pop(message.author.id, None)
        return
    if sess["step"] + 1 < len(APPLICATION_QUESTIONS):
        sess["step"] += 1
        q = APPLICATION_QUESTIONS[sess["step"]]
        await message.author.send(
            "❓ Вопрос " + str(sess["step"] + 1) + "/" + str(len(APPLICATION_QUESTIONS)) + "\n**" + q + "**"
        )
        return

    # заявка закончена — отправляем лидерам
    app_sessions.pop(message.author.id, None)
    ch = guild.get_channel(STAFF_REVIEW_CHANNEL_ID)
    e = base_embed("📝 Новая заявка!", "Заявитель: " + message.author.mention)
    for q, a in zip(APPLICATION_QUESTIONS, sess["answers"]):
        e.add_field(name=q, value=a[:1000] or "—", inline=False)
    e.set_footer(text="Заявитель: " + str(message.author) + " • ID: " + str(message.author.id))
    if ch:
        try:
            await ch.send(embed=e)
        except discord.Forbidden:
            pass
    try:
        await message.author.send("✅ Заявка отправлена! Лидеры рассмотрят её в ближайшее время.")
    except Exception:
        pass
    await log_action(guild, "Заявка", message.author.id, message.author.id, "Отправил(а) заявку")

# ==================== ПАНЕЛЬ ЛИДЕРА ====================


class ActionModal(discord.ui.Modal):
    """Универсальная форма: участник + (роль) + (причина)."""

    def __init__(self, title, action, need_role=False, need_reason=False):
        super().__init__(title=title)
        self.action = action
        self.user_in = discord.ui.TextInput(
            label="Участник", placeholder="@упоминание или ID или ник", max_length=100
        )
        self.add_item(self.user_in)
        self.role_in = None
        if need_role:
            self.role_in = discord.ui.TextInput(
                label="Роль", placeholder="@роль или ID роли или название", max_length=100
            )
            self.add_item(self.role_in)
        self.reason_in = None
        if need_reason:
            self.reason_in = discord.ui.TextInput(
                label="Причина", style=discord.TextStyle.paragraph, required=False, max_length=500
            )
            self.add_item(self.reason_in)

    async def on_submit(self, itx):
        guild = itx.client.get_guild(GUILD_ID)
        if guild is None:
            await itx.response.send_message("❌ Сервер недоступен.", ephemeral=True)
            return
        user = parse_user(guild, self.user_in.value)
        if user is None:
            await itx.response.send_message("❌ Участник не найден. Укажи @упоминание или ID.", ephemeral=True)
            return
        role = None
        if self.role_in is not None:
            role = parse_role(guild, self.role_in.value)
            if role is None:
                await itx.response.send_message("❌ Роль не найдена. Укажи @роль или ID.", ephemeral=True)
                return
        reason = self.reason_in.value.strip() if (self.reason_in and self.reason_in.value.strip()) else "без причины"
        await self.action(itx, user, role, reason)


class EventModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Создание события")
        self.title_in = discord.ui.TextInput(label="Название события", max_length=100)
        self.desc_in = discord.ui.TextInput(label="Описание", style=discord.TextStyle.paragraph, max_length=1000)
        self.time_in = discord.ui.TextInput(label="Дата и время", placeholder="например 28.12.2026 19:00", max_length=50)
        self.add_item(self.title_in)
        self.add_item(self.desc_in)
        self.add_item(self.time_in)

    async def on_submit(self, itx):
        guild = itx.client.get_guild(GUILD_ID)
        if guild is None:
            await itx.response.send_message("❌ Сервер недоступен.", ephemeral=True)
            return
        ch = guild.get_channel(EVENTS_CHANNEL_ID)
        e = base_embed("📅 Событие: " + self.title_in.value, self.desc_in.value)
        e.add_field(name="⏰ Когда", value=self.time_in.value, inline=False)
        e.add_field(name="👥 Организатор", value=itx.user.mention, inline=False)
        e.set_footer(text="ID: " + str(itx.user.id) + " • " + now_str())
        msg = None
        if ch:
            try:
                msg = await ch.send(embed=e)
            except discord.Forbidden:
                pass
        db.execute(
            "INSERT INTO events (guild_id, title, description, event_time, author_id, message_id) VALUES (?,?,?,?,?,?)",
            (guild.id, self.title_in.value, self.desc_in.value, self.time_in.value, itx.user.id, msg.id if msg else 0),
        )
        db.commit()
        await log_action(guild, "Событие создано", itx.user.id, None,
                         self.title_in.value + " — " + self.time_in.value)
        await itx.response.send_message("✅ Событие создано и опубликовано.", ephemeral=True)


class CallModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Вызов")
        self.user_in = discord.ui.TextInput(label="Кого вызвать", placeholder="@упоминание или ID", max_length=100)
        self.text_in = discord.ui.TextInput(label="Причина вызова", style=discord.TextStyle.paragraph, max_length=800)
        self.add_item(self.user_in)
        self.add_item(self.text_in)

    async def on_submit(self, itx):
        guild = itx.client.get_guild(GUILD_ID)
        if guild is None:
            await itx.response.send_message("❌ Сервер недоступен.", ephemeral=True)
            return
        user = parse_user(guild, self.user_in.value)
        if user is None:
            await itx.response.send_message("❌ Участник не найден.", ephemeral=True)
            return
        dm_ok = False
        try:
            dm = base_embed("📣 Вызов", self.text_in.value)
            dm.add_field(name="Вызвал(а)", value=itx.user.mention, inline=False)
            dm.set_footer(text=now_str())
            await user.send(embed=dm)
            dm_ok = True
        except Exception:
            pass
        ch = guild.get_channel(CALL_CHANNEL_ID)
        if ch:
            e = base_embed("📣 Вызов участника", self.text_in.value)
            e.add_field(name="Кого", value=user.mention, inline=False)
            e.add_field(name="Кто вызвал", value=itx.user.mention, inline=False)
            e.set_footer(text=now_str())
            try:
                await ch.send(content=user.mention, embed=e)
            except discord.Forbidden:
                pass
        await log_action(guild, "Вызов", itx.user.id, user.id, self.text_in.value)
        if dm_ok:
            await itx.response.send_message("✅ Вызов отправлен в ЛС и в сообщество.", ephemeral=True)
        else:
            await itx.response.send_message("⚠️ В ЛС не дошло (закрыты), в сообщество отправлено.", ephemeral=True)


class ArchiveSelect(discord.ui.View):
    def __init__(self, events):
        super().__init__(timeout=300)
        options = [
            discord.SelectOption(label="#" + str(ev[0]) + " " + ev[1][:60], description=ev[3][:90], value=str(ev[0]))
            for ev in events
        ]
        sel = discord.ui.Select(placeholder="Выбери событие для архива", options=options)
        sel.callback = self.pick
        self.add_item(sel)

    async def pick(self, itx):
        eid = int(itx.data["values"][0])
        row = db.execute("SELECT * FROM events WHERE id=?", (eid,)).fetchone()
        guild = itx.client.get_guild(GUILD_ID)
        if guild is None or row is None:
            await itx.response.send_message("❌ Событие не найдено.", ephemeral=True)
            return
        ch = guild.get_channel(ARCHIVE_CHANNEL_ID)
        e = base_embed("🗄 Архив: " + row[2], row[3])
        e.add_field(name="⏰ Было запланировано", value=row[4], inline=False)
        e.add_field(name="👥 Организатор", value="<@" + str(row[5]) + ">", inline=False)
        e.set_footer(text="Событие #" + str(row[0]) + " • в архиве с " + now_str())
        if ch:
            try:
                await ch.send(embed=e)
            except discord.Forbidden:
                pass
        db.execute("UPDATE events SET archived=1 WHERE id=?", (eid,))
        db.commit()
        await log_action(guild, "Событие в архив", itx.user.id, None, "#" + str(row[0]) + " " + row[2])
        await itx.response.send_message("✅ Событие отправлено в архив.", ephemeral=True)


class LeaderPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=900)

    async def interaction_check(self, itx):
        guild = itx.client.get_guild(GUILD_ID)
        member = guild.get_member(itx.user.id) if guild else None
        ok = member is not None and is_leader(member)
        if not ok:
            await itx.response.send_message("❌ Доступ только для лидеров.", ephemeral=True)
        return ok

    # ---------- РОЛИ ----------

    @discord.ui.button(label="Выдать роль", emoji="➕", style=discord.ButtonStyle.primary, row=0)
    async def btn_give_role(self, itx, button):
        async def act(i, user, role, reason):
            try:
                await user.add_roles(role, reason="Выдал " + str(i.user) + " — " + reason)
                await log_action(i.guild, "Роль выдана", i.user.id, user.id, role.name + " — " + reason)
                await i.response.send_message("✅ Роль **" + role.name + "** выдана **" + str(user) + "**.", ephemeral=True)
            except discord.Forbidden:
                await i.response.send_message("❌ Не хватает прав (моя роль должна быть выше выдаваемой).", ephemeral=True)
        await itx.response.send_modal(ActionModal("Выдать роль", act, need_role=True, need_reason=True))

    @discord.ui.button(label="Снять роль", emoji="➖", style=discord.ButtonStyle.primary, row=0)
    async def btn_take_role(self, itx, button):
        async def act(i, user, role, reason):
            try:
                await user.remove_roles(role, reason="Снял " + str(i.user) + " — " + reason)
                await log_action(i.guild, "Роль снята", i.user.id, user.id, role.name + " — " + reason)
                await i.response.send_message("✅ Роль **" + role.name + "** снята с **" + str(user) + "**.", ephemeral=True)
            except discord.Forbidden:
                await i.response.send_message("❌ Не хватает прав.", ephemeral=True)
        await itx.response.send_modal(ActionModal("Снять роль", act, need_role=True, need_reason=True))

    @discord.ui.button(label="Состав сотрудников", emoji="👥", style=discord.ButtonStyle.primary, row=0)
    async def btn_staff(self, itx, button):
        guild = itx.client.get_guild(GUILD_ID)
        staff_role = guild.get_role(STAFF_ROLE_ID)
        members = [m for m in guild.members if staff_role and staff_role in m.roles]
        lines = [str(i + 1) + ". " + m.mention + " — " + str(m) for i, m in enumerate(members)]
        e = base_embed("👥 Состав сотрудников", "Всего: **" + str(len(members)) + "**")
        chunk = ""
        for ln in lines:
            if len(chunk) + len(ln) > 3800:
                e.add_field(name="Участники", value=chunk, inline=False)
                chunk = ""
            chunk += ln + "\n"
        if chunk:
            e.add_field(name="Участники", value=chunk, inline=False)
        e.set_footer(text="Роль: " + (staff_role.name if staff_role else "не задана"))
        await itx.response.send_message(embed=e, ephemeral=True)

    # ---------- СОБЫТИЯ И ВЫЗОВЫ ----------

    @discord.ui.button(label="Создать событие", emoji="📅", style=discord.ButtonStyle.success, row=1)
    async def btn_event(self, itx, button):
        await itx.response.send_modal(EventModal())

    @discord.ui.button(label="Вызов", emoji="📣", style=discord.ButtonStyle.success, row=1)
    async def btn_call(self, itx, button):
        await itx.response.send_modal(CallModal())

    @discord.ui.button(label="Архив событий", emoji="🗄", style=discord.ButtonStyle.success, row=1)
    async def btn_archive(self, itx, button):
        guild = itx.client.get_guild(GUILD_ID)
        rows = db.execute(
            "SELECT id, title, description, event_time, author_id FROM events WHERE guild_id=? AND archived=0 ORDER BY id DESC LIMIT 25",
            (guild.id,),
        ).fetchall()
        if not rows:
            await itx.response.send_message("📂 Нечего архивировать — активных событий нет.", ephemeral=True)
            return
        await itx.response.send_message(view=ArchiveSelect(rows), ephemeral=True)

    # ---------- ВЫГОВОРЫ ----------

    @discord.ui.button(label="Выдать выговор", emoji="⚠️", style=discord.ButtonStyle.danger, row=1)
    async def btn_warn(self, itx, button):
        async def act(i, user, role, reason):
            cnt = add_warn(i.guild.id, user.id, i.user.id, reason)
            try:
                dm = base_embed("⚠️ Предупреждение", "**Причина:** " + reason)
                dm.add_field(name="Выговор", value=str(cnt) + "/" + str(MAX_WARNS), inline=False)
                dm.add_field(name="Выдал(а)", value=i.user.mention, inline=False)
                dm.set_footer(text=now_str())
                await user.send(embed=dm)
            except Exception:
                pass
            if cnt >= MAX_WARNS:
                try:
                    await user.timeout(dt.timedelta(minutes=WARN_TIMEOUT_MINUTES), reason="Достигнут лимит выговоров")
                except Exception:
                    pass
                await log_action(i.guild, "Выговор (лимит!)", i.user.id, user.id, reason + " — " + str(cnt) + "/" + str(MAX_WARNS) + ", тайм-аут " + str(WARN_TIMEOUT_MINUTES) + " мин")
                await i.response.send_message("🚨 **" + str(user) + "** получил(а) выговор **" + str(cnt) + "/" + str(MAX_WARNS) + "** — достигнут лимит, выдан тайм-аут!", ephemeral=True)
            else:
                await log_action(i.guild, "Выговор", i.user.id, user.id, reason + " — " + str(cnt) + "/" + str(MAX_WARNS))
                await i.response.send_message("⚠️ Выговор **" + str(cnt) + "/" + str(MAX_WARNS) + "** для **" + str(user) + "**. Причина: " + reason, ephemeral=True)
        await itx.response.send_modal(ActionModal("Выдать выговор", act, need_reason=True))

    @discord.ui.button(label="Снять выговор", emoji="🤝", style=discord.ButtonStyle.danger, row=1)
    async def btn_unwarn(self, itx, button):
        async def act(i, user, role, reason):
            cur = warn_count(i.guild.id, user.id)
            if cur == 0:
                await i.response.send_message("ℹ️ У **" + str(user) + "** и так нет выговоров (0/" + str(MAX_WARNS) + ").", ephemeral=True)
                return
            new_cnt = remove_last_warn(i.guild.id, user.id)
            try:
                dm = base_embed("🤝 Выговор снят", "Один выговор снят. Теперь: **" + str(new_cnt) + "/" + str(MAX_WARNS) + "**.")
                dm.add_field(name="Снял(а)", value=i.user.mention, inline=False)
                dm.set_footer(text=now_str())
                await user.send(embed=dm)
            except Exception:
                pass
            await log_action(i.guild, "Выговор снят", i.user.id, user.id, "стало " + str(new_cnt) + "/" + str(MAX_WARNS))
            await i.response.send_message("✅ Выговор снят. Теперь у **" + str(user) + "** — **" + str(new_cnt) + "/" + str(MAX_WARNS) + "**.", ephemeral=True)
        await itx.response.send_modal(ActionModal("Снять выговор", act))

    # ---------- БЛОКИРОВКИ ----------

    @discord.ui.button(label="Заблокировать", emoji="🔨", style=discord.ButtonStyle.danger, row=2)
    async def btn_block(self, itx, button):
        async def act(i, user, role, reason):
            done = ""
            b_role = i.guild.get_role(BLOCKED_ROLE_ID) if BLOCKED_ROLE_ID else None
            if b_role:
                try:
                    await user.add_roles(b_role, reason="Блок " + str(i.user) + " — " + reason)
                    done = "роль " + b_role.name
                except discord.Forbidden:
                    await i.response.send_message("❌ Не хватает прав на роль блокировки.", ephemeral=True)
                    return
            else:
                try:
                    await user.timeout(dt.timedelta(days=1), reason="Блок " + str(i.user) + " — " + reason)
                    done = "тайм-аут 1 день"
                except Exception:
                    await i.response.send_message("❌ Не хватает прав на тайм-аут.", ephemeral=True)
                    return
            try:
                dm = base_embed("🔨 Вы заблокированы", "**Причина:** " + reason)
                dm.set_footer(text=now_str())
                await user.send(embed=dm)
            except Exception:
                pass
            await log_action(i.guild, "Блокировка", i.user.id, user.id, reason + " (" + done + ")")
            await i.response.send_message("🔨 **" + str(user) + "** заблокирован(а). " + done + ". Причина: " + reason, ephemeral=True)
        await itx.response.send_modal(ActionModal("Заблокировать", act, need_reason=True))

    @discord.ui.button(label="Разблокировать", emoji="🔓", style=discord.ButtonStyle.success, row=2)
    async def btn_unblock(self, itx, button):
        async def act(i, user, role, reason):
            b_role = i.guild.get_role(BLOCKED_ROLE_ID) if BLOCKED_ROLE_ID else None
            if b_role and b_role in user.roles:
                try:
                    await user.remove_roles(b_role, reason="Разблок " + str(i.user))
                except discord.Forbidden:
                    await i.response.send_message("❌ Не хватает прав.", ephemeral=True)
                    return
            try:
                await user.timeout(None)
            except Exception:
                pass
            await log_action(i.guild, "Разблокировка", i.user.id, user.id, "")
            await i.response.send_message("🔓 **" + str(user) + "** разблокирован(а).", ephemeral=True)
        await itx.response.send_modal(ActionModal("Разблокировать", act))

    @discord.ui.button(label="Удалить из состава", emoji="🗑", style=discord.ButtonStyle.danger, row=2)
    async def btn_kick_staff(self, itx, button):
        async def act(i, user, role, reason):
            s_role = i.guild.get_role(STAFF_ROLE_ID)
            if not s_role:
                await i.response.send_message("❌ Роль состава не настроена (STAFF_ROLE_ID).", ephemeral=True)
                return
            try:
                await user.remove_roles(s_role, reason="Удалён из состава " + str(i.user) + " — " + reason)
            except discord.Forbidden:
                await i.response.send_message("❌ Не хватает прав.", ephemeral=True)
                return
            try:
                dm = base_embed("🗑 Вы удалены из состава", "**Причина:** " + reason)
                dm.set_footer(text=now_str())
                await user.send(embed=dm)
            except Exception:
                pass
            await log_action(i.guild, "Удалён из состава", i.user.id, user.id, reason)
            await i.response.send_message("🗑 **" + str(user) + "** удалён(а) из состава. Причина: " + reason, ephemeral=True)
        await itx.response.send_modal(ActionModal("Удалить из состава", act, need_reason=True))

    @discord.ui.button(label="Логи", emoji="📜", style=discord.ButtonStyle.secondary, row=2)
    async def btn_logs(self, itx, button):
        guild = itx.client.get_guild(GUILD_ID)
        rows = db.execute(
            "SELECT action, moderator_id, target_id, details, created FROM logs WHERE guild_id=? ORDER BY id DESC LIMIT 15",
            (guild.id,),
        ).fetchall()
        text = ""
        for r in rows:
            who = "<@" + str(r[2]) + ">" if r[2] else "—"
            text += "`" + r[4] + "` **" + r[0] + "** — " + who + " — " + (r[3] or "")[:60] + "\n"
        if not text:
            text = "Пока ничего не записано."
        top = db.execute(
            "SELECT user_id, cnt FROM activity WHERE guild_id=? ORDER BY cnt DESC LIMIT 10", (guild.id,)
        ).fetchall()
        top_text = "\n".join("<@" + str(u) + "> — " + str(c) + " сообщ." for u, c in top) or "Пока тихо."
        e = base_embed("📜 Последние действия в сообществе", text[:3900])
        e.add_field(name="💬 Самые активные в чатах", value=top_text[:1000], inline=False)
        e.set_footer(text="Полные логи: канал логов • " + now_str())
        await itx.response.send_message(embed=e, ephemeral=True)


def panel_embed():
    e = base_embed(
        "🛡 Панель лидера",
        "Выбери действие кнопкой ниже — я пошагово всё спрошу.\n\n"
        "👥 **Состав** тянется прямо с сервера по роли состава.\n"
        "📅 **События** публикуются в канале событий, архив — в канале архива.\n"
        "⚠️ **Выговоры:** максимум " + str(MAX_WARNS) + ", на 3-м — тайм-аут.\n"
        "📜 **Логи** показывают действия участников и активность в чатах.",
    )
    e.set_footer(text="UFSB-Bot v" + BOT_VERSION + " • " + now_str())
    return e


@bot.command(name="панель")
async def panel_cmd(ctx):
    if not is_leader(ctx.author):
        await ctx.send("❌ Доступ только для лидеров.")
        return
    try:
        await ctx.author.send(embed=panel_embed(), view=LeaderPanel())
        await ctx.send("📩 Панель отправила в личные сообщения.", delete_after=5)
    except discord.Forbidden:
        await ctx.send("❌ Открой личные сообщения, чтобы получить панель.")
    try:
        await ctx.message.delete()
    except Exception:
        pass


@bot.tree.command(name="lpanel", description="Панель лидера (придёт в личные сообщения)", guild=discord.Object(GUILD_ID))
async def lpanel_cmd(itx):
    if not is_leader(itx.user):
        await itx.response.send_message("❌ Доступ только для лидеров.", ephemeral=True)
        return
    try:
        await itx.user.send(embed=panel_embed(), view=LeaderPanel())
        await itx.response.send_message("📩 Панель отправила в личные сообщения.", ephemeral=True)
    except discord.Forbidden:
        await itx.response.send_message("❌ Открой личные сообщения, чтобы получить панель.", ephemeral=True)

# ==================== ВЕРСИЯ ====================


def version_embed():
    up = int(time.time() - START_TIME)
    h, m = up // 3600, (up % 3600) // 60
    e = base_embed(
        "✅ Бот работает",
        "Всё живо, слежу за сообществом как надо.",
    )
    e.add_field(name="🔧 Версия", value="UFSB-Bot v" + BOT_VERSION, inline=True)
    e.add_field(name="📶 Пинг", value=str(int(bot.latency * 1000)) + " мс", inline=True)
    e.add_field(name="⏱ Аптайм", value=str(h) + " ч " + str(m) + " мин", inline=True)
    e.set_footer(text="Проверено • " + now_str())
    return e


@bot.command(name="версия")
async def version_cmd(ctx):
    await ctx.send(embed=version_embed())


@bot.tree.command(name="version", description="Проверить, что бот работает", guild=discord.Object(GUILD_ID))
async def version_slash(itx):
    await itx.response.send_message(embed=version_embed(), ephemeral=True)

# ==================== ЗАПУСК ====================


@bot.event
async def on_ready():
    try:
        await bot.tree.sync(guild=discord.Object(GUILD_ID))
    except Exception:
        pass
    try:
        await bot.change_presence(
            activity=discord.Activity(type=discord.ActivityType.watching, name="за сообществом 🛡")
        )
    except Exception:
        pass
    print("[UFSB] Запущен как " + str(bot.user) + " (v" + BOT_VERSION + ")")


if TOKEN == "PASTE_YOUR_TOKEN_HERE":
    print("=" * 60)
    print("ЗАПОЛНИ настройки в начале файла:")
    print("  TOKEN, GUILD_ID, ID каналов и ролей")
    print("Как взять ID: Настройки Discord -> Расширенные ->")
    print("Режим разработчика, затем ПКМ по каналу/роли -> Копировать ID.")
    print("=" * 60)
else:
    bot.run(TOKEN)
