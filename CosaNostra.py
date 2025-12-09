import discord
from discord import app_commands
from discord.ext import commands, tasks
from datetime import datetime, timedelta


intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="/", intents=intents)

# ---- Dictionnaire pour les warnings ----
warnings_db = {}  # {member_id: nombre_warnings}

# ---- Vérification rôle admin ----
def is_admin(interaction: discord.Interaction):
    admin_role = interaction.guild.get_role(ADMIN_ROLE_ID)
    return admin_role in interaction.user.roles

# ---- Logs ----
async def log_action(guild, message):
    channel = guild.get_channel(LOG_CHANNEL_ID)
    if channel:
        await channel.send(message)

# ---- Événement ready ----
@bot.event
async def on_ready():
    print(f"Connecté en tant que {bot.user}")
    try:
        synced = await bot.tree.sync()
        print(f"Commandes synchronisées ({len(synced)})")
    except Exception as e:
        print(e)

# ---- COMMANDES ADMIN / MODÉRATEUR ----
@bot.tree.command(name="ban", description="Bannir un membre")
@app_commands.describe(member="Le membre à bannir", reason="Raison du ban")
async def ban(interaction: discord.Interaction, member: discord.Member, reason: str = None):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    await member.ban(reason=reason)
    await interaction.response.send_message(f"✅ {member} a été banni. Raison: {reason}")
    await log_action(interaction.guild, f"🔨 {member} a été banni par {interaction.user}. Raison: {reason}")

@bot.tree.command(name="kick", description="Expulser un membre")
@app_commands.describe(member="Le membre à expulser", reason="Raison du kick")
async def kick(interaction: discord.Interaction, member: discord.Member, reason: str = None):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    await member.kick(reason=reason)
    await interaction.response.send_message(f"✅ {member} a été expulsé. Raison: {reason}")
    await log_action(interaction.guild, f"👢 {member} a été kick par {interaction.user}. Raison: {reason}")

@bot.tree.command(name="mute", description="Met un membre en sourdine")
@app_commands.describe(member="Membre à mute")
async def mute(interaction: discord.Interaction, member: discord.Member):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    mute_role = discord.utils.get(interaction.guild.roles, name="Muted")
    if not mute_role:
        mute_role = await interaction.guild.create_role(name="Muted")
        for channel in interaction.guild.channels:
            await channel.set_permissions(mute_role, speak=False, send_messages=False)
    await member.add_roles(mute_role)
    await interaction.response.send_message(f"🔇 {member} a été mute.")
    await log_action(interaction.guild, f"🔇 {member} a été mute par {interaction.user}.")

@bot.tree.command(name="unmute", description="Retire le mute d'un membre")
@app_commands.describe(member="Membre à unmute")
async def unmute(interaction: discord.Interaction, member: discord.Member):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    mute_role = discord.utils.get(interaction.guild.roles, name="Muted")
    if mute_role in member.roles:
        await member.remove_roles(mute_role)
        await interaction.response.send_message(f"🔊 {member} a été unmute.")
        await log_action(interaction.guild, f"🔊 {member} a été unmute par {interaction.user}.")
    else:
        await interaction.response.send_message(f"{member} n'est pas mute.")

@bot.tree.command(name="tempmute", description="Mute temporairement un membre")
@app_commands.describe(member="Membre à tempmute", minutes="Durée en minutes")
async def tempmute(interaction: discord.Interaction, member: discord.Member, minutes: int):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    mute_role = discord.utils.get(interaction.guild.roles, name="Muted")
    if not mute_role:
        mute_role = await interaction.guild.create_role(name="Muted")
        for channel in interaction.guild.channels:
            await channel.set_permissions(mute_role, speak=False, send_messages=False)
    await member.add_roles(mute_role)
    await interaction.response.send_message(f"🔇 {member} a été mute pour {minutes} minutes.")
    await log_action(interaction.guild, f"🔇 {member} a été tempmute par {interaction.user} pour {minutes} minutes.")

    # Tâche pour enlever le mute après X minutes
    async def remove_temp_mute():
        await discord.utils.sleep_until(datetime.utcnow() + timedelta(minutes=minutes))
        if mute_role in member.roles:
            await member.remove_roles(mute_role)
            await log_action(interaction.guild, f"🔊 {member} a été unmute automatiquement après {minutes} minutes.")
    bot.loop.create_task(remove_temp_mute())

@bot.tree.command(name="warn", description="Avertir un membre")
@app_commands.describe(member="Membre à avertir", reason="Raison de l'avertissement")
async def warn(interaction: discord.Interaction, member: discord.Member, reason: str = "Non spécifiée"):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    warnings_db[member.id] = warnings_db.get(member.id, 0) + 1
    await interaction.response.send_message(f"⚠️ {member} a été averti. Total warnings: {warnings_db[member.id]}")
    await log_action(interaction.guild, f"⚠️ {member} a reçu un avertissement de {interaction.user}. Raison: {reason}")

@bot.tree.command(name="warnings", description="Voir le nombre d'avertissements d'un membre")
@app_commands.describe(member="Membre à vérifier")
async def warnings(interaction: discord.Interaction, member: discord.Member):
    count = warnings_db.get(member.id, 0)
    await interaction.response.send_message(f"⚠️ {member} a {count} avertissement(s).")

@bot.tree.command(name="clear", description="Supprime des messages dans un salon")
@app_commands.describe(number="Nombre de messages à supprimer")
async def clear(interaction: discord.Interaction, number: int):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    deleted = await interaction.channel.purge(limit=number)
    await interaction.response.send_message(f"🧹 {len(deleted)} messages supprimés.", ephemeral=True)
    await log_action(interaction.guild, f"🧹 {len(deleted)} messages supprimés par {interaction.user} dans #{interaction.channel.name}")

@bot.tree.command(name="lock", description="Verrouille un canal")
async def lock(interaction: discord.Interaction):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    overwrite = interaction.channel.overwrites_for(interaction.guild.default_role)
    overwrite.send_messages = False
    await interaction.channel.set_permissions(interaction.guild.default_role, overwrite=overwrite)
    await interaction.response.send_message(f"🔒 {interaction.channel.mention} est maintenant verrouillé.")
    await log_action(interaction.guild, f"🔒 {interaction.channel.mention} verrouillé par {interaction.user}")

@bot.tree.command(name="unlock", description="Déverrouille un canal")
async def unlock(interaction: discord.Interaction):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    overwrite = interaction.channel.overwrites_for(interaction.guild.default_role)
    overwrite.send_messages = True
    await interaction.channel.set_permissions(interaction.guild.default_role, overwrite=overwrite)
    await interaction.response.send_message(f"🔓 {interaction.channel.mention} est maintenant déverrouillé.")
    await log_action(interaction.guild, f"🔓 {interaction.channel.mention} déverrouillé par {interaction.user}")

# ---- COMMANDES GANG GTARP ----
gangs_db = {"Gang A": 1, "Gang B": 2, "Gang C": 3}

@bot.tree.command(name="ganglist", description="Afficher la liste des gangs")
async def ganglist(interaction: discord.Interaction):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    await interaction.response.send_message(f"📜 Liste des gangs : {', '.join(gangs_db.keys())}")

@bot.tree.command(name="gangrank", description="Afficher le rang d'un gang")
@app_commands.describe(gang="Nom du gang")
async def gangrank(interaction: discord.Interaction, gang: str):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    rank = gangs_db.get(gang, "Inconnu")
    await interaction.response.send_message(f"📊 Rang du gang {gang} : {rank}")

@bot.tree.command(name="gangadd", description="Ajouter un gang")
@app_commands.describe(gang="Nom du gang", rank="Rang du gang")
async def gangadd(interaction: discord.Interaction, gang: str, rank: int):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    gangs_db[gang] = rank
    await interaction.response.send_message(f"✅ Gang {gang} ajouté avec le rang {rank}")

@bot.tree.command(name="gangremove", description="Supprimer un gang")
@app_commands.describe(gang="Nom du gang")
async def gangremove(interaction: discord.Interaction, gang: str):
    if not is_admin(interaction):
        await interaction.response.send_message("🚫 Vous n'avez pas la permission.", ephemeral=True)
        return
    if gang in gangs_db:
        del gangs_db[gang]
        await interaction.response.send_message(f"❌ Gang {gang} supprimé")
    else:
        await interaction.response.send_message(f"⚠️ Gang {gang} non trouvé")

# ---- COMMANDES UTILES ----
@bot.tree.command(name="userinfo", description="Afficher des informations sur un membre")
@app_commands.describe(member="Membre à inspecter")
async def userinfo(interaction: discord.Interaction, member: discord.Member):
    embed = discord.Embed(title=f"Info sur {member}", color=discord.Color.blue())
    embed.add_field(name="Nom", value=member.name)
    embed.add_field(name="ID", value=member.id)
    embed.add_field(name="Rôle le plus haut", value=member.top_role)
    embed.add_field(name="Date de création du compte", value=member.created_at.strftime("%d/%m/%Y"))
    embed.set_thumbnail(url=member.avatar.url)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="serverinfo", description="Afficher des informations sur le serveur")
async def serverinfo(interaction: discord.Interaction):
    guild = interaction.guild
    embed = discord.Embed(title=f"{guild.name}", color=discord.Color.green())
    embed.add_field(name="Membres", value=guild.member_count)
    embed.add_field(name="ID du serveur", value=guild.id)
    embed.add_field(name="Propriétaire", value=guild.owner)
    embed.set_thumbnail(url=guild.icon.url)
    await interaction.response.send_message(embed=embed)

# ---- LANCEMENT DU BOT ----
bot.run(TOKEN)

# ---- CONFIGURATION ----
TOKEN = ("MTQ0NzQ0OTk0MTQyODQwODM5Mw.GDQEpI._62BRkQJlFKXiQzP2LfS2sxxJrlHQXFznQgHp4")
ADMIN_ROLE_ID = 1447446914181238895  # ID du rôle admin
LOG_CHANNEL_ID = 1447454951168020581  # ID du channel pour logs
