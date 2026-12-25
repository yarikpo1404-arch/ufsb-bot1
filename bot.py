import os
import discord
import asyncio
import json
from datetime import datetime
from discord.ext import commands

TOKEN = os.environ["TOKEN"]

# ═══════════════════════ КОНФИГУРАЦИЯ ═══════════════════════

GUILD_IDS = [
    1585735473236811789,  # сервер УФСБ
]

STAFF_ROLE_IDS = [
    1585369704854200431,  # Полковник (старый сервер — если он не нужен, удали строку)
    1585369880851513434,  # Подполковник (старый сервер)
    1585737639351550056,  # Полковник (текущий сервер)
]

# Панель лидера
LEADER_ROLE_IDS   = [1585737639351550056, 1586112528587554837]  # ← «Полковник» и «Лидер Организации»
EVENTS_CHANNEL_ID = 1585748783268888717     # ← канал событий в «Сообществе»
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

# ⚠️ Эти два ID выглядят как со СТАРОГО сервера (1585376... / 1585371...).
# Если заявки перестанут падать в канал — замени на ID канала и роли нового сервера.
APPLICATIONS_CHANNEL_ID = 1585376728900182148   # ← ID канала #заявки
ACCEPTED_ROLE_ID        = 1585371832645718137   # ← ID роли принятого участника

ACCENT = 0x1e3a5f
LDF = "leader_data.json"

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

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

def get_member(user_id):
    """Ищет участника в обоих серверах."""
    for gid in GUILD_IDS:
        g = bot.get_guild(gid)
        if g:
            m = g.get_member(user_id)
            if m:
                return m
    return None

def is_leader_user(user_id):
    m = get_member(user_id)
    return bool(m) and any(r.id in LEADER_ROLE_IDS for r in m.roles)

def _has_any_staff_role(user):
    return any(r.id in STAFF_ROLE_IDS for r in getattr(user, "roles", []))

@bot.event
async def on_ready():
    try:
        await bot.tree.sync()
    except Exception as e:
        print("sync:", e)
    print(f"Бот запущен: {bot.user}")

# --- Информация о сообществе ---
@bot.command(name="инфо")
async def info(ctx):
    embed = discord.Embed(
        title="УФСБ — Официальное сообщество",
        description="Всё самое важное в одном месте:",
        color=ACCENT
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
        color=ACCENT
    )
    embed.add_field(name="!инфо", value="Ссылки на сайт, игру и форум сообщества", inline=False)
    embed.add_field(name="!вызов <причина>", value="Срочный вызов сотрудников (не чаще 1 раза в 5 минут)", inline=False)
    embed.add_field(name="!заявка", value="Подать заявку на вступление в УФСБ", inline=False)
    embed.add_field(name="!меню · /lmenu", value="Панель лидера (в ЛС с ботом, только руководство)", inline=False)
    embed.add_field(name="!помощь", value="Показать этот список", inline=False)
    embed.set_footer(text="По вопросам обращайтесь к сотрудникам УФСБ")
    await ctx.send(embed=embed)

# --- Срочный вызов: бот пишет в ЛС сотрудникам ---
@bot.command(name="вызов")
@commands.cooldown(1, 300, commands.BucketType.user)
async def call_staff(ctx, *, reason: str = "Причина не указана"):
    targets = []
    for gid in GUILD_IDS:
        guild = bot.get_guild(gid)
        if not guild:
            continue
        members = set()
        for rid in STAFF_ROLE_IDS:
            role = guild.get_role(rid)
            if role:
                members.update(role.members)
        targets.extend(members)

    if not targets:
        return await ctx.send("Роль сотрудников не найдена, сообщите администрации.")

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
        if not _has_any_staff_role(interaction.user):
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
    if str(ctx.author.id) in leader_data["blocked"]:
        return await ctx.author.send(
            embed=discord.Embed(
                title="⛔ ДОСТУП ОГРАНИЧЕН",
                description="Вы заблокированы руководством. Подача заявок недоступна.",
                color=0x8b1a1a))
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

    embed = discord.Embed(title="📄 Новая заявка на вступление", color=ACCENT)
    embed.add_field(name="Участник", value=f"{ctx.author.mention} (`{ctx.author}`)", inline=False)
    for question, answer in zip(QUESTIONS, answers):
        embed.add_field(name=question.split(" ", 1)[1], value=answer[:1024] or "—", inline=False)

    channel = bot.get_channel(APPLICATIONS_CHANNEL_ID)
    if channel:
        await channel.send(embed=embed, view=ApplicationView(ctx.author.id))
        await ctx.author.send("✅ Заявка отправлена! Ожидай решения сотрудников.")
    else:
        await ctx.author.send("Канал заявок не найден — сообщите администрации.")

# ═════════════════ ПАНЕЛЬ ЛИДЕРА УФСБ ═════════════════

def panel_embed():
    blocked = len(leader_data["blocked"])
    vyp = len(leader_data["vypovory"])
    e = discord.Embed(
        title="🎖️ ПАНЕЛЬ ЛИДЕРА",
        description=(
            "**УФСБ Sandow Russia** · командный терминал руководства\n"
            "Выберите раздел в меню ниже — действия выполняются мгновенно."
        ),
        color=ACCENT)
    e.add_field(name="📋 Состав", value="Выговоры · блокировки · удаление из состава", inline=False)
    e.add_field(name="📢 События", value="Публикация мероприятий в Сообщество", inline=True)
    e.add_field(name="🎭 Роли", value="Выдача и снятие любых ролей", inline=True)
    e.add_field(name="📊 Статистика",
                value=f"Выговоров: **{vyp}** · Заблокировано: **{blocked}**",
                inline=False)
    e.set_footer(text="УФСБ Sandow Russia · Доступ: руководство")
    return e

# ---------- Модалка: причина ----------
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
                        color=0xd4883c).set_footer(text="УФСБ Sandow Russia"))
            except discord.Forbidden:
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
                        color=0x8b1a1a).set_footer(text="УФСБ Sandow Russia"))
            except discord.Forbidden:
                pass
            msg = f"🔒 **{self.target.display_name}** заблокирован"
        else:
            if uid in leader_data["blocked"]:
                leader_data["blocked"].remove(uid)
            _ld_save()
            msg = f"🔓 **{self.target.display_name}** разблокирован"
        await interaction.response.send_message(
            embed=discord.Embed(description=msg, color=ACCENT), ephemeral=True)

class TargetSelectView(discord.ui.View):
    def __init__(self, action):
        super().__init__(timeout=180)
        self.action = action
    @discord.ui.user_select(placeholder="Выберите участника", row=0)
    async def pick(self, interaction, select):
        await interaction.response.send_modal(ReasonModal(self.action, select.values[0]))

# ---------- Событие ----------
class EventModal(discord.ui.Modal, title="Создание события"):
    name = discord.ui.TextInput(label="Название события", max_length=80,
                                placeholder="Например: Строевой смотр")
    date = discord.ui.TextInput(label="Дата и время (ДД.ММ.ГГГГ ЧЧ:ММ)",
                                max_length=60, placeholder="28.12.2026 19:00")
    desc = discord.ui.TextInput(label="Описание события",
                                style=discord.TextStyle.paragraph,
                                max_length=800, required=False)

    async def on_submit(self, interaction):
        guild = bot.get_guild(GUILD_IDS[0])
        emb = discord.Embed(
            title=f"📢 {self.name}",
            description=self.desc or "Подробности уточняются",
            color=ACCENT)
        emb.add_field(name="🗓 Дата и время", value=f"```{self.date}```")
        emb.set_footer(text="УФСБ Sandow Russia · Событие ведомства")
        ok = ""
        if guild:
            try:
                start = datetime.strptime(self.date.strip(), "%d.%m.%Y %H:%M")
                ch_obj = bot.get_channel(EVENTS_CHANNEL_ID)
                await guild.create_scheduled_event(
                    name=self.name, description=self.desc or self.date,
                    scheduled_start_time=start,
                    entity_type=discord.EntityType.external,
                    location=(ch_obj.mention if ch_obj else "Сообщество УФСБ"))
                ok = "и создано событие сервера "
            except (ValueError, discord.HTTPException):
                pass
        ch = bot.get_channel(EVENTS_CHANNEL_ID)
        if ch:
            await ch.send(content="@everyone", embed=emb)
            await interaction.response.send_message(
                embed=discord.Embed(
                    description=f"✅ Анонс опубликован {ok}", color=ACCENT),
                ephemeral=True)
        else:
            await interaction.response.send_message(
                "❌ Канал событий не найден — проверьте EVENTS_CHANNEL_ID",
                ephemeral=True)

# ---------- Роли ----------
class RoleManageView(discord.ui.View):
    def __init__(self, mode):
        super().__init__(timeout=180)
        self.mode, self.member, self.role = mode, None, None

    @discord.ui.user_select(placeholder="1. Выберите сотрудника", row=0)
    async def pick_user(self, interaction, select):
        self.member = select.values[0]
        await self._apply(interaction)

    @discord.ui.role_select(placeholder="2. Выберите роль", row=1)
    async def pick_role(self, interaction, select):
        self.role = select.values[0]
        await self._apply(interaction)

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

class RemoveView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)
    @discord.ui.user_select(placeholder="Выберите сотрудника", row=0)
    async def pick(self, interaction, select):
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
        guild = bot.get_guild(GUILD_IDS[0])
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

    @discord.ui.button(label="Создать событие", emoji="📢", style=discord.ButtonStyle.primary, row=1)
    async def event_btn(self, interaction, button):
        if not is_leader_user(interaction.user.id):
            return await interaction.response.send_message(
                "⛔ Доступ только для руководства", ephemeral=True)
        await interaction.response.send_modal(EventModal())

    @discord.ui.button(label="Выдать роль", emoji="➕", style=discord.ButtonStyle.success, row=1)
    async def give_btn(self, interaction, button):
        if not is_leader_user(interaction.user.id):
            return await interaction.response.send_message(
                "⛔ Доступ только для руководства", ephemeral=True)
        await interaction.response.send_message(view=RoleManageView("give"), ephemeral=True)

    @discord.ui.button(label="Снять роль", emoji="➖", style=discord.ButtonStyle.danger, row=1)
    async def take_btn(self, interaction, button):
        if not is_leader_user(interaction.user.id):
            return await interaction.response.send_message(
                "⛔ Доступ только для руководства", ephemeral=True)
        await interaction.response.send_message(view=RoleManageView("take"), ephemeral=True)

async def _open_panel(interaction=None, ctx=None):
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
        await interaction.response.send_message(embed=emb, view=LeaderPanel(), ephemeral=True)
    else:
        await ctx.author.send(embed=emb, view=LeaderPanel())

@bot.tree.command(name="lmenu", description="Панель лидера УФСБ (только для руководства)")
async def lmenu(interaction):
    await _open_panel(interaction=interaction)

@bot.command(name="меню")
async def меню(ctx):
    await _open_panel(ctx=ctx)

bot.run(TOKEN)
