"""Moderation commands with centralized permission and Discord hierarchy checks."""

from datetime import timedelta

import discord
from discord.ext import commands

import checks
import config


class ModerationCog(commands.Cog, name="Moderation"):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _target_error(self, ctx, member: discord.Member, action: str) -> str | None:
        if not checks.can_manage_member(ctx, member):
            return f"❌ You cannot {action} this member because of Discord's member hierarchy."
        if not checks.can_bot_manage_member(ctx, member):
            return f"❌ I cannot {action} this member because of my role hierarchy."
        return None

    @commands.hybrid_command(name="mute", description="Temporarily mutes a member.")
    @commands.guild_only()
    @checks.owner_or_permission(moderate_members=True)
    @checks.kill_switch_required()
    async def mute(self, ctx, member: discord.Member, minutes: int, *, reason: str = "No reason specified"):
        if not 1 <= minutes <= config.MAX_MUTE_MINUTES:
            await ctx.send(f"❌ Mute duration must be between 1 minute and {config.MAX_MUTE_MINUTES} minutes.")
            return
        error = self._target_error(ctx, member, "mute")
        if error:
            await ctx.send(error)
            return
        try:
            await member.timeout(timedelta(minutes=minutes), reason=reason)
        except discord.Forbidden:
            await ctx.send("❌ I do not have permission to mute this member.")
            return
        except discord.HTTPException:
            await ctx.send("⚠️ Discord rejected the moderation request.")
            return

        # The timeout has succeeded; notification failures must not be reported
        # as failures of the moderation action itself.
        await ctx.send(f"🔇 {member.mention} has been muted for {minutes} minute(s).\nReason: {reason}")
        try:
            await member.send(
                f"🔇 You have been muted on **{ctx.guild.name}** for {minutes} minute(s).\nReason: {reason}"
            )
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.hybrid_command(name="unmute", description="Removes a member's mute.")
    @commands.guild_only()
    @checks.owner_or_permission(moderate_members=True)
    @checks.kill_switch_required()
    async def unmute(self, ctx, member: discord.Member):
        error = self._target_error(ctx, member, "unmute")
        if error:
            await ctx.send(error)
            return
        try:
            await member.timeout(None)
        except discord.Forbidden:
            await ctx.send("❌ I do not have permission to unmute this member.")
            return
        except discord.HTTPException:
            await ctx.send("⚠️ Discord rejected the moderation request.")
            return
        await ctx.send(f"🔊 {member.mention} has been unmuted.")

    @commands.hybrid_command(name="kick", description="Kicks a member from the server.")
    @commands.guild_only()
    @checks.owner_or_permission(kick_members=True)
    @checks.kill_switch_required()
    async def kick(self, ctx, member: discord.Member, *, reason: str = "No reason specified"):
        error = self._target_error(ctx, member, "kick")
        if error:
            await ctx.send(error)
            return
        try:
            await member.kick(reason=reason)
        except discord.Forbidden:
            await ctx.send("❌ I do not have permission to kick this member.")
            return
        except discord.HTTPException:
            await ctx.send("⚠️ Discord rejected the moderation request.")
            return
        await ctx.send(f"👢 {member.mention} has been kicked. Reason: {reason}")

    @commands.hybrid_command(name="ban", description="Bans a member from the server.")
    @commands.guild_only()
    @checks.owner_or_permission(ban_members=True)
    @checks.kill_switch_required()
    async def ban(self, ctx, member: discord.Member, *, reason: str = "No reason specified"):
        error = self._target_error(ctx, member, "ban")
        if error:
            await ctx.send(error)
            return
        try:
            await member.ban(reason=reason)
        except discord.Forbidden:
            await ctx.send("❌ I do not have permission to ban this member.")
            return
        except discord.HTTPException:
            await ctx.send("⚠️ Discord rejected the moderation request.")
            return
        await ctx.send(f"⛔ {member.mention} has been banned. Reason: {reason}")

    @commands.hybrid_command(name="unban", description="Unbans a user using their ID.")
    @commands.guild_only()
    @checks.owner_or_permission(ban_members=True)
    @checks.kill_switch_required()
    async def unban(self, ctx, user_id: int):
        if user_id <= 0:
            await ctx.send("❌ Invalid user ID.")
            return
        try:
            await ctx.guild.unban(discord.Object(id=user_id))
        except discord.NotFound:
            await ctx.send("❌ The user is not banned or the ID is invalid.")
            return
        except discord.Forbidden:
            await ctx.send("❌ I do not have permission to unban this user.")
            return
        except discord.HTTPException:
            await ctx.send("⚠️ Discord rejected the unban request.")
            return
        await ctx.send(f"✅ User `{user_id}` has been unbanned.")

    @commands.hybrid_command(name="give_role", description="Gives a role to a member.")
    @commands.guild_only()
    @checks.owner_or_permission(manage_roles=True)
    @checks.kill_switch_required()
    async def give_role(self, ctx, member: discord.Member, role: discord.Role):
        if role in member.roles:
            await ctx.send(f"⚠️ {member.mention} already has the role {role.mention}.")
            return
        if not checks.can_manage_member(ctx, member):
            await ctx.send("❌ You cannot modify this member because of Discord's member hierarchy.")
            return
        if ctx.author.id != ctx.guild.owner_id and role >= ctx.author.top_role:
            await ctx.send("❌ You cannot assign a role at or above your highest role.")
            return
        if not checks.can_manage_role(ctx, role):
            await ctx.send("❌ I cannot assign this role because it is not assignable by the bot.")
            return
        try:
            await member.add_roles(role, reason=f"Added by {ctx.author}")
        except discord.Forbidden:
            await ctx.send("❌ I do not have permission to give this role.")
            return
        except discord.HTTPException:
            await ctx.send("⚠️ Discord rejected the role change.")
            return
        await ctx.send(f"✅ Role {role.mention} given to {member.mention}.")

    @commands.hybrid_command(name="unlock", description="Restores the channel's default message permission.")
    @commands.guild_only()
    @checks.owner_or_permission(manage_channels=True)
    @checks.kill_switch_required()
    async def unlock(self, ctx):
        try:
            # Remove only the bot's @everyone overwrite instead of forcing True.
            await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=None)
        except discord.Forbidden:
            await ctx.send("❌ I do not have permission to modify this channel.")
            return
        except discord.HTTPException:
            await ctx.send("⚠️ Discord rejected the channel change.")
            return
        await ctx.send("🔓 Channel unlocked.")

    @commands.hybrid_command(name="lock", description="Locks the channel for @everyone.")
    @commands.guild_only()
    @checks.owner_or_permission(manage_channels=True)
    @checks.kill_switch_required()
    async def lock(self, ctx):
        try:
            await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=False)
        except discord.Forbidden:
            await ctx.send("❌ I do not have permission to modify this channel.")
            return
        except discord.HTTPException:
            await ctx.send("⚠️ Discord rejected the channel change.")
            return
        await ctx.send("🔒 Channel locked.")

    @commands.hybrid_command(name="slowmode", description="Configures the channel's slowmode.")
    @commands.guild_only()
    @checks.owner_or_permission(manage_channels=True)
    @checks.kill_switch_required()
    async def slowmode(self, ctx, seconds: int):
        if not 0 <= seconds <= config.MAX_SLOWMODE_SECONDS:
            await ctx.send(f"❌ Slowmode must be between 0 and {config.MAX_SLOWMODE_SECONDS} seconds.")
            return
        try:
            await ctx.channel.edit(slowmode_delay=seconds)
        except discord.Forbidden:
            await ctx.send("❌ I do not have permission to modify this channel.")
            return
        except discord.HTTPException:
            await ctx.send("⚠️ Discord rejected the channel change.")
            return
        await ctx.send(f"⏳ Slowmode set to {seconds} seconds.", delete_after=5)

    @commands.hybrid_command(name="clear", description="Deletes 1 to 100 messages from the channel.")
    @commands.guild_only()
    @checks.owner_or_permission(manage_messages=True)
    @checks.kill_switch_required()
    async def clear(self, ctx, amount: int):
        if not 1 <= amount <= config.MAX_CLEAR_AMOUNT:
            await ctx.send(f"❌ Amount must be between 1 and {config.MAX_CLEAR_AMOUNT}.")
            return
        # Prefix commands include their invocation message in the purge;
        # slash commands do not have a message to account for.
        purge_limit = amount + (1 if ctx.message is not None else 0)
        try:
            await ctx.channel.purge(limit=purge_limit)
        except discord.Forbidden:
            await ctx.send("❌ I do not have permission to delete messages here.")
            return
        except discord.HTTPException:
            await ctx.send("⚠️ Discord rejected the deletion request.")
            return
        await ctx.send(f"✅ Up to {amount} messages deleted.", delete_after=5)


async def setup(bot: commands.Bot):
    await bot.add_cog(ModerationCog(bot))
