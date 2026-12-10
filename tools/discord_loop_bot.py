"""SplitSync's Discord control room: builds the server, runs the development loop, reports progress.

    python tools/discord_loop_bot.py            # run (restarts itself after a self-update)
    python tools/discord_loop_bot.py --check    # build every menu without connecting, then exit

Settings come from .env in the repository root (see .env.example). Only DISCORD_USER_ID can control
anything; everyone else can pick community roles and send ideas.
"""
import asyncio
from datetime import datetime, timedelta
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

import discord
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
from loopbot import actions, engine, release, roadmap, status   # noqa: E402

REPO = engine.REPO
STATE_FILE = REPO/'tools'/'bot_state.json'
BOT_FILES = ('tools/discord_loop_bot.py', 'tools/loopbot/', 'tools/test_loopbot.py', 'tools/requirements-bot.txt')
RESTART = 42
INSTANCE_PORT = 47613
ITERATION_TIMEOUT = 45 * 60
POLICY_URL = 'https://raw.githubusercontent.com/LemonSPY/yoshis-island-coop-online/main/sidekick/compatibility.json'

FOUNDER, TESTER, PLAYER, AGENT_ROLE = '👑 Founder / Lead Dev', '🛠️ Core Tester', '🎮 Co-op Player', '🤖 AI Agent'
VOTER = '📣 Roadmap Voter'
LAYOUT_VERSION = 2
COMMUNITY, DEV, ARCHIVE = '📢 WELCOME & COMMUNITY', '🤖 DEV COMMAND CENTER', '🗄️ ARCHIVE'
LAYOUT = {
    COMMUNITY: [('rules-and-roles', 'Rules and self-assigned roles', True),
                ('announcements', 'Release notes', True),
                ('general-chat', 'Community chat', False),
                ('bug-reports-and-ideas', 'Bugs and feature ideas', False),
                ('game-progress', 'Which games are tested, level by level', True)],
    DEV: [('control-chat', 'Commands and direct chat with Claude', False),
          ('live-progress', 'One report per finished task', False),
          ('roadmap-projection', 'Live roadmap, velocity and ETA', False),
          ('blockers-alerts', 'Blockers, rate limits and failed builds', False)],
}
RULES = ('1. Be kind. No harassment.\n'
         '2. Never share ROMs, game files or links to them.\n'
         '3. Remove emails, passwords and IP addresses from logs before posting.\n'
         '4. Online co-op is experimental: say which version you run when reporting a bug.\n\n'
         'Choose your roles below. Choosing a role you already have removes it.')

RED, GREEN, BLUE = discord.Color.red(), discord.Color.green(), discord.Color.blurple()


class Store:
    """tools/bot_state.json: the server layout and everything the bot must remember."""

    def __init__(self, path=STATE_FILE):
        self.path = path
        try:
            self.data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            self.data = {}
        for key, value in (('roles', {}), ('categories', {}), ('channels', {}), ('messages', {}),
                           ('self_roles', [TESTER, PLAYER, VOTER]), ('menus', {}), ('ideas', {}), ('chat', [])):
            self.data.setdefault(key, value)
        self.data.setdefault('model', 'sonnet')
        self.data.setdefault('durations', [])

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def get(self, key, default=None):
        return self.data.get(key, default)

    def save(self):
        temp = self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(self.data, indent=1, ensure_ascii=False), encoding='utf-8')
        temp.replace(self.path)

    def layout(self):
        """What the planner is shown: names only, no ids and no member data."""
        return {'categories': list(self['categories']),
                'channels': {name: {'category': c['category'], 'private': c['private']}
                             for name, c in self['channels'].items()},
                'roles': list(self['roles']), 'self_assign_roles': self['self_roles'],
                'role_menu': {k: v.get('title') for k, v in self['menus'].items()}}


def chunks(text, size=1900):
    text = text.strip() or '(no reply)'
    return [text[i:i + size] for i in range(0, len(text), size)][:5]


# views ────────────────────────────────────────────────────────────────────

class OwnerView(discord.ui.View):
    def __init__(self, bot, timeout=None):
        super().__init__(timeout=timeout)
        self.bot = bot

    async def interaction_check(self, interaction):
        if interaction.user.id == self.bot.owner:
            return True
        await interaction.response.send_message('Only the project owner can use this.', ephemeral=True)
        return False


class RoleView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot
        names = bot.store['self_roles'][:25] or [PLAYER]
        select = discord.ui.Select(custom_id='splitsync:roles', placeholder='Add or remove a role…',
                                   min_values=1, max_values=len(names),
                                   options=[discord.SelectOption(label=n[:100], value=n[:100]) for n in names])
        select.callback = self.choose
        self.select = select
        self.add_item(select)

    async def choose(self, interaction):
        await interaction.response.defer(ephemeral=True)
        added, removed = [], []
        for name in interaction.data.get('values', []):
            role = interaction.guild.get_role(self.bot.store['roles'].get(name, 0))
            # Only listed roles that grant nothing, whatever someone later did to them.
            if name not in self.bot.store['self_roles'] or not role or role.permissions.value:
                continue
            if role in interaction.user.roles:
                await interaction.user.remove_roles(role, reason='Role menu')
                removed.append(name)
            else:
                await interaction.user.add_roles(role, reason='Role menu')
                added.append(name)
        text = ' '.join(filter(None, [f"Added: {', '.join(added)}." if added else '',
                                      f"Removed: {', '.join(removed)}." if removed else '']))
        await interaction.followup.send(text or 'Nothing changed.', ephemeral=True)


class FeedbackModal(discord.ui.Modal, title='Report a bug or suggest an idea'):
    kind = discord.ui.TextInput(label='Bug or idea?', placeholder='bug / idea', max_length=20)
    summary = discord.ui.TextInput(label='One-line summary', max_length=150)
    details = discord.ui.TextInput(label='Details (version, what happened)', style=discord.TextStyle.paragraph,
                                   required=False, max_length=1500)

    def __init__(self, bot):
        super().__init__(timeout=600)
        self.bot = bot

    async def on_submit(self, interaction):
        await self.bot.submit_idea(interaction, str(self.kind), str(self.summary), str(self.details))


class FeedbackView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(label='Submit Bug / Feature Idea', emoji='📝', style=discord.ButtonStyle.primary,
                       custom_id='splitsync:feedback')
    async def submit(self, interaction, button):
        await interaction.response.send_modal(FeedbackModal(self.bot))


class IdeaView(OwnerView):
    @discord.ui.button(label='Add to roadmap', style=discord.ButtonStyle.success, custom_id='splitsync:idea:yes')
    async def approve(self, interaction, button):
        await self.bot.decide_idea(interaction, True)

    @discord.ui.button(label='Dismiss', style=discord.ButtonStyle.secondary, custom_id='splitsync:idea:no')
    async def dismiss(self, interaction, button):
        await self.bot.decide_idea(interaction, False)


class ControlPanel(OwnerView):
    async def reply(self, interaction, text):
        await interaction.response.send_message(text, ephemeral=True)

    @discord.ui.button(label='Start Loop', emoji='▶️', style=discord.ButtonStyle.success, custom_id='splitsync:start')
    async def start_loop(self, interaction, button):
        await self.reply(interaction, self.bot.start_loop())

    @discord.ui.button(label='Pause', emoji='⏸️', style=discord.ButtonStyle.secondary, custom_id='splitsync:pause')
    async def pause(self, interaction, button):
        await self.reply(interaction, self.bot.pause_loop())

    @discord.ui.button(label='Kill Turn', emoji='🛑', style=discord.ButtonStyle.danger, custom_id='splitsync:kill')
    async def kill(self, interaction, button):
        self.bot.pause_loop()
        await self.reply(interaction, 'Turn killed and loop paused. Check for uncommitted changes before starting.'
                         if self.bot.agent.kill() else 'No turn is running. Loop paused.')

    @discord.ui.button(label='Refresh Projection', emoji='📊', style=discord.ButtonStyle.primary,
                       custom_id='splitsync:refresh')
    async def refresh(self, interaction, button):
        await interaction.response.defer(ephemeral=True)
        await self.bot.refresh_projection(force=True)
        await interaction.followup.send('Projection updated.', ephemeral=True)

    @discord.ui.button(label='Switch Sonnet/Opus', emoji='🧠', style=discord.ButtonStyle.secondary,
                       custom_id='splitsync:model')
    async def model(self, interaction, button):
        self.bot.store['model'] = 'opus' if self.bot.store['model'] == 'sonnet' else 'sonnet'
        self.bot.store.save()
        await self.reply(interaction, f"Model: {self.bot.store['model']} (used from the next turn).")


class ReleaseView(OwnerView):
    """The release gate: nothing reaches players until the owner presses Ship."""

    @discord.ui.button(label='Ship', emoji='🚀', style=discord.ButtonStyle.success, custom_id='splitsync:ship')
    async def ship(self, interaction, button):
        await self.bot.ship(interaction, everyone=False)

    @discord.ui.button(label='Ship + @everyone', emoji='📣', style=discord.ButtonStyle.primary,
                       custom_id='splitsync:ship-all')
    async def ship_all(self, interaction, button):
        await self.bot.ship(interaction, everyone=True)

    @discord.ui.button(label='Rewrite notes', emoji='✏️', style=discord.ButtonStyle.secondary,
                       custom_id='splitsync:redraft')
    async def redraft(self, interaction, button):
        await interaction.response.edit_message(content='Rewriting…', view=None)
        await self.bot.draft_release()

    @discord.ui.button(label='Keep building', style=discord.ButtonStyle.secondary, custom_id='splitsync:later')
    async def later(self, interaction, button):
        self.bot.store['candidate'] = None
        self.bot.store.save()
        await interaction.response.edit_message(content='Not released. `!release` brings this back.', view=None)
        self.bot.start_loop()


class PollView(OwnerView):
    @discord.ui.button(label='Post poll', emoji='🗳️', style=discord.ButtonStyle.success, custom_id='splitsync:poll-yes')
    async def post(self, interaction, button):
        await self.bot.post_poll(interaction)

    @discord.ui.button(label='Discard', style=discord.ButtonStyle.secondary, custom_id='splitsync:poll-no')
    async def discard(self, interaction, button):
        self.bot.store['poll_draft'] = None
        self.bot.store.save()
        await interaction.response.edit_message(content='Poll discarded.', view=None)


class RebuildView(OwnerView):
    def __init__(self, bot):
        super().__init__(bot, timeout=120)

    async def run(self, interaction, delete_starters):
        self.stop()
        await interaction.response.edit_message(content='Rebuilding the server…', view=None)
        await self.bot.build_server(interaction.guild, tidy=True, delete_starters=delete_starters)
        await self.bot.say('control-chat', 'Server rebuilt.')

    @discord.ui.button(label='Rebuild, archive other channels', style=discord.ButtonStyle.primary)
    async def archive(self, interaction, button):
        await self.run(interaction, False)

    @discord.ui.button(label='Also delete the starter #general channels', style=discord.ButtonStyle.danger)
    async def wipe(self, interaction, button):
        await self.run(interaction, True)

    @discord.ui.button(label='Cancel', style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction, button):
        self.stop()
        await interaction.response.edit_message(content='Cancelled. Nothing changed.', view=None)


# bot ──────────────────────────────────────────────────────────────────────

class LoopBot(discord.Client):
    def __init__(self, owner, guild_id, resume=False, permission_mode='auto'):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        super().__init__(intents=intents, allowed_mentions=discord.AllowedMentions.none())
        self.owner, self.guild_id, self.permission_mode = owner, guild_id, permission_mode
        self.store = Store()
        self.agent = engine.Agent()
        self.loop_task = None
        self.loop_wanted = resume and bool(self.store.get('loop_wanted'))
        self.wake = asyncio.Event()
        self.building = asyncio.Lock()
        self.restart = False
        self.projection_seen = None
        self.alerted_blocker = None
        self.last_idea = {}
        self.background = []
        self.mode = 'idle'                  # idle | working | sleeping | shipping
        self.turn_task, self.turn_started = '', 0

    async def setup_hook(self):
        for view in (ControlPanel(self), RoleView(self), FeedbackView(self), IdeaView(self), ReleaseView(self),
                     PollView(self)):
            self.add_view(view)

    @property
    def home(self):
        return self.get_guild(self.guild_id)

    async def on_ready(self):
        engine.log(f'connected as {self.user}')
        if not self.home:
            print('The bot is not in server DISCORD_GUILD_ID yet. Invite it; it builds the server when it joins.')
            return
        await self.startup()

    async def on_guild_join(self, guild):
        if guild.id == self.guild_id:
            await self.startup()

    async def startup(self):
        if self.store.get('layout_version') != LAYOUT_VERSION:
            await self.build_server(self.home)       # adds anything new; never deletes
        if self.background:
            return
        if self.loop_wanted:
            self.start_loop()
        elif roadmap.get_state(roadmap.read()) == 'RUNNING':
            self.set_state('PAUSED')                 # a fresh start never runs anything by itself
        self.background = [asyncio.create_task(self.ticker()), asyncio.create_task(self.dashboard_ticker())]
        await self.say('control-chat', f"Online. Loop {'resumed' if self.loop_wanted else 'paused'}; "
                                       f"model {self.store['model']}.")

    # channels and messages ────────────────────────────────────────────────

    def channel(self, name):
        info = self.store['channels'].get(name)
        return self.get_channel(info['id']) if info else None

    async def say(self, name, content=None, **kwargs):
        channel = self.channel(name)
        if not channel:
            engine.log(f'no channel #{name}: {content}')
            return None
        try:
            return await channel.send(content, **kwargs)
        except discord.HTTPException as error:
            engine.log(f'could not post to #{name}: {error}')

    async def alert(self, title, text):
        engine.log(f'ALERT {title}: {text}')
        embed = discord.Embed(title=title, description=text[:4000], color=RED)
        await self.say('blockers-alerts', f'<@{self.owner}>', embed=embed,
                       allowed_mentions=discord.AllowedMentions(users=[discord.Object(self.owner)]))

    async def keep_message(self, key, channel_name, **kwargs):
        """Edit the remembered message in place, or post and pin a new one."""
        channel = self.channel(channel_name)
        if not channel:
            return
        saved = self.store['messages'].get(key)
        if saved and saved[0] == channel.id:
            try:
                await channel.get_partial_message(saved[1]).edit(**kwargs)
                return
            except discord.NotFound:
                pass
        message = await channel.send(**kwargs)
        try:
            await message.pin()
        except discord.HTTPException as error:
            engine.log(f'could not pin in #{channel_name}: {error}')
        self.store['messages'][key] = [channel.id, message.id]
        self.store.save()

    # building the server ──────────────────────────────────────────────────

    def overwrites(self, guild, private=False, read_only=False):
        rules = {}
        if private:
            rules[guild.default_role] = discord.PermissionOverwrite(view_channel=False)
        elif read_only:
            rules[guild.default_role] = discord.PermissionOverwrite(view_channel=True, send_messages=False,
                                                                    create_public_threads=False)
        if private or read_only:
            rules[guild.me] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
            owner = guild.get_member(self.owner)
            if owner:
                rules[owner] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        return rules

    async def ensure_role(self, guild, name, permissions=None):
        role = guild.get_role(self.store['roles'].get(name, 0)) or discord.utils.get(guild.roles, name=name)
        if not role:
            role = await guild.create_role(name=name, permissions=permissions or discord.Permissions.none(),
                                           reason='SplitSync layout')
        self.store['roles'][name] = role.id
        return role

    async def ensure_category(self, guild, name, private=False):
        category = guild.get_channel(self.store['categories'].get(name, 0)) or next(
            (c for c in guild.categories if c.name.lower() == name.lower()), None)
        if not category:
            category = await guild.create_category(name, overwrites=self.overwrites(guild, private))
        elif private:
            await category.edit(overwrites=self.overwrites(guild, True))
        self.store['categories'][name] = category.id
        return category

    async def ensure_channel(self, guild, name, category, topic='', private=False, read_only=False):
        info = self.store['channels'].get(name)
        channel = guild.get_channel(info['id']) if info else None
        channel = channel or discord.utils.get(category.text_channels if category else guild.text_channels, name=name)
        rules = self.overwrites(guild, private, read_only)
        if not channel:
            channel = await guild.create_text_channel(name, category=category, topic=topic, overwrites=rules)
        elif private or read_only:
            await channel.edit(overwrites=rules, category=category)
        self.store['channels'][name] = {'id': channel.id, 'category': category.name if category else '',
                                        'private': private}
        return channel

    async def build_server(self, guild, tidy=False, delete_starters=False):
        async with self.building:
            try:
                await self._build(guild, tidy, delete_starters)
            except discord.Forbidden as error:
                print(f'Missing permission while building the server: {error}. Give the bot Administrator.')
                engine.log(f'build forbidden: {error}')
            finally:
                self.store.save()

    async def _build(self, guild, tidy, delete_starters):
        owner = guild.get_member(self.owner) or await guild.fetch_member(self.owner)
        founder = await self.ensure_role(guild, FOUNDER, discord.Permissions(administrator=True))
        await self.ensure_role(guild, TESTER)
        await self.ensure_role(guild, PLAYER)
        await self.ensure_role(guild, VOTER)
        if VOTER not in self.store['self_roles']:
            self.store['self_roles'].append(VOTER)
        agent = await self.ensure_role(guild, AGENT_ROLE)
        for member, role in ((owner, founder), (guild.me, agent)):
            try:
                await member.add_roles(role, reason='SplitSync layout')
            except discord.HTTPException as error:
                engine.log(f'could not assign {role.name}: {error}')
        for category_name, channels in LAYOUT.items():
            private = category_name == DEV
            category = await self.ensure_category(guild, category_name, private)
            for name, topic, read_only in channels:
                await self.ensure_channel(guild, name, category, topic, private, read_only)
        self.store.save()
        if tidy:
            await self.tidy(guild, delete_starters)
        menu = self.store['menus'].get('rules-and-roles') or {'title': '📜 Rules and roles', 'body': RULES}
        await self.post_role_menu('rules-and-roles', menu['title'], menu['body'])
        await self.post_feedback('bug-reports-and-ideas', '🐛 Bugs and ideas',
                                 'Press the button to report a bug or suggest a feature.')
        await self.keep_message('panel', 'control-chat', embed=discord.Embed(
            title='Control panel', color=BLUE,
            description='Buttons run the loop. Type a normal message to talk to Claude, `!server <request>` to '
                        'change this server, `!rebuild` to restore the layout.\n`!release` · `!poll` · '
                        '`!played yoshi 1-1` · `!runs yoshi 1-2` · `!issue yoshi <what broke>`'), view=ControlPanel(self))
        await self.refresh_projection(force=True)
        await self.refresh_games()
        await self.refresh_dashboard()
        self.store['layout_version'] = LAYOUT_VERSION

    async def tidy(self, guild, delete_starters):
        """Move channels that aren't part of the layout into a private archive."""
        keep = {c['id'] for c in self.store['channels'].values()}
        ours = set(self.store['categories'].values())
        extra = [c for c in guild.channels
                 if not isinstance(c, discord.CategoryChannel) and c.id not in keep]
        if delete_starters:
            for channel in [c for c in extra if c.name in ('general', 'General')]:
                await channel.delete(reason='Rebuild confirmed by the owner')
                extra.remove(channel)
        if extra:
            archive = await self.ensure_category(guild, ARCHIVE, private=True)
            for channel in extra:
                if channel.category_id != archive.id:
                    await channel.edit(category=archive, sync_permissions=True)
        if delete_starters:
            for category in guild.categories:
                if category.id not in ours and category.name in ('Text Channels', 'Voice Channels') \
                        and not category.channels:
                    await category.delete(reason='Rebuild confirmed by the owner')

    async def post_role_menu(self, channel, title, body):
        self.store['menus'][channel] = {'title': title, 'body': body}
        self.store.save()
        await self.keep_message(f'roles:{channel}', channel,
                                embed=discord.Embed(title=title, description=body or RULES, color=BLUE),
                                view=RoleView(self))

    async def post_feedback(self, channel, title, body):
        await self.keep_message(f'feedback:{channel}', channel,
                                embed=discord.Embed(title=title, description=body, color=BLUE),
                                view=FeedbackView(self))

    # community ideas ──────────────────────────────────────────────────────

    async def submit_idea(self, interaction, kind, summary, details):
        user = interaction.user.id
        if user != self.owner and time.monotonic() - self.last_idea.get(user, -999) < 120:
            await interaction.response.send_message('Please wait a couple of minutes between submissions.',
                                                    ephemeral=True)
            return
        if len(self.store['ideas']) >= 200:
            await interaction.response.send_message('The queue is full right now. Try again later.', ephemeral=True)
            return
        self.last_idea[user] = time.monotonic()
        kind = 'bug' if 'bug' in kind.lower() else 'idea'
        await interaction.response.send_message('Thanks, it was sent to the developer.', ephemeral=True)
        embed = discord.Embed(title=f'New {kind}: {summary[:200]}', description=details[:3000] or '—', color=BLUE)
        embed.set_footer(text=f'From {interaction.user} in #{interaction.channel}')
        message = await self.say('control-chat', embed=embed, view=IdeaView(self))
        if message:
            self.store['ideas'][str(message.id)] = {'kind': kind, 'summary': summary, 'details': details,
                                                    'user': user, 'status': 'new', 'time': int(time.time())}
            self.store.save()

    async def decide_idea(self, interaction, approve):
        idea = self.store['ideas'].pop(str(interaction.message.id), None)
        if not idea:
            await interaction.response.send_message('That submission was already handled.', ephemeral=True)
            return
        note = 'Dismissed.'
        if approve:
            text = roadmap.read()
            phase = roadmap.metrics(text)['current'].number
            try:
                # Only the one-line summary goes in; the owner has just read it. Details stay in Discord.
                prefix = 'Fix reported bug: ' if idea['kind'] == 'bug' else 'Community idea: '
                roadmap.write(roadmap.recalculate(roadmap.add_task(text, phase, prefix + idea['summary'], True)))
                note = f'Added to the end of phase {phase}.'
            except ValueError as error:
                note = str(error)
        self.store.save()
        await interaction.response.edit_message(content=note, view=None)
        await self.refresh_projection()

    # roadmap display ──────────────────────────────────────────────────────

    def set_state(self, state, reason=''):
        roadmap.write(roadmap.with_state(roadmap.read(), state, reason))

    async def refresh_projection(self, force=False):
        try:
            text = roadmap.read()
            summary, fields = roadmap.projection(text)
        except (OSError, ValueError, AttributeError) as error:
            engine.log(f'cannot read ROADMAP.md: {error}')
            return
        if not force and (summary, fields) == self.projection_seen:
            return
        embed = discord.Embed(title='🗺️ SplitSync roadmap', description=summary,
                              color=RED if roadmap.get_state(text) == 'BLOCKED' else BLUE)
        for name, value in fields:
            embed.add_field(name=name[:256], value=value[:1024], inline=False)
        embed.timestamp = discord.utils.utcnow()
        try:
            await self.keep_message('projection', 'roadmap-projection', embed=embed)
            self.projection_seen = (summary, fields)
        except discord.HTTPException as error:
            engine.log(f'projection update failed: {error}')

    async def check_blocked(self):
        text = roadmap.read()
        if roadmap.get_state(text) != 'BLOCKED':
            self.alerted_blocker = None
            return
        reason = roadmap.header_value(text, 'BLOCKER_REASON') or 'No reason given.'
        if reason != self.alerted_blocker:
            self.alerted_blocker = reason
            await self.alert('⛔ Blocked: your input is needed', reason + '\n\nReply here to answer.')

    async def announce_release(self):
        def fetch():
            with urllib.request.urlopen(f'{POLICY_URL}?t={int(time.time())}', timeout=20) as response:
                return json.loads(response.read(512 * 1024))['launcher']
        try:
            launcher = await asyncio.to_thread(fetch)
        except (OSError, ValueError, KeyError) as error:
            engine.log(f'release check failed: {error}')
            return
        latest = launcher.get('latest')
        if not latest or latest == self.store.get('announced'):
            return
        if self.store.get('announced'):
            notes = next((r.get('summary', '') for r in launcher.get('releases', []) if r.get('version') == latest), '')
            embed = discord.Embed(
                title=f'🚀 SplitSync {latest} is out', color=GREEN,
                description=notes.removeprefix('Patch:').strip()[:3500] or 'See the release notes.',
                url=f'https://github.com/LemonSPY/yoshis-island-coop-online/releases/tag/sidekick-v{latest}')
            if not await self.say('announcements', embed=embed):
                return
        self.store['announced'] = latest
        self.store.save()

    async def refresh_dashboard(self):
        mode = self.mode
        if mode == 'idle' and self.store.get('candidate'):
            mode = 'waiting for you to press Ship'
        text = roadmap.read()
        state = roadmap.get_state(text)
        title = {'working': '🔨 Working', 'sleeping': '⏳ Sleeping (rate limit)', 'shipping': '🚀 Releasing'}.get(
            mode, '🚀 Waiting for you to press Ship' if self.store.get('candidate') else
            {'RUNNING': '▶️ Between tasks', 'BLOCKED': '⛔ Blocked', 'COMPLETE': '🏁 Complete'}.get(state, '⏸️ Paused'))
        embed = discord.Embed(title=title, color=RED if state == 'BLOCKED' else BLUE)
        for name, value in status.dashboard(
                text, mode, self.turn_task, self.turn_started, self.store.get('last_done', ''),
                status.codex_workers(), self.agent.busy, self.store['durations'], time.time()):
            embed.add_field(name=name, value=value, inline=name not in ('Current task', 'Last completed'))
        embed.timestamp = discord.utils.utcnow()
        await self.keep_message('dashboard', 'live-progress', embed=embed)

    async def dashboard_ticker(self):
        while not self.is_closed():
            try:
                await self.refresh_dashboard()
                await self.check_poll()
            except Exception as error:
                engine.log(f'dashboard: {type(error).__name__}: {error}')
            await asyncio.sleep(30)

    async def refresh_games(self):
        try:
            fields = status.game_fields(status.load_progress())
        except (OSError, ValueError, KeyError) as error:
            engine.log(f'cannot read game progress: {error}')
            return
        if fields == getattr(self, 'games_seen', None):
            return
        embed = discord.Embed(title='🎮 Co-op testing, game by game', color=BLUE,
                              description='A level counts only once co-op has been proven there.')
        for name, value in fields:
            embed.add_field(name=name, value=value, inline=False)
        await self.keep_message('games', 'game-progress', embed=embed)
        self.games_seen = fields

    def record_playtest(self, command, rest):
        data = status.load_progress()
        game, _, tail = rest.partition(' ')
        if command == '!issue':
            status.add_issue(data, game, tail)
        else:
            status.mark(data, game, tail.split(), verified=command == '!played')
        status.PROGRESS.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    # releases ─────────────────────────────────────────────────────────────

    async def draft_release(self):
        """Write notes and the owner's message, and ask the owner whether to ship."""
        try:
            version = release.next_version(release.current_version())
            subjects, risky = release.changes()
        except (release.ReleaseError, OSError, ValueError) as error:
            await self.alert('❌ Could not prepare a release', str(error))
            return False
        if not subjects:
            await self.say('control-chat', 'Nothing new since the last release.')
            return False
        samples = [line.removeprefix('Owner: ') for line in self.store['chat'] if line.startswith('Owner: ')]
        turn = await self.agent.plan(release.draft_prompt(subjects, version, self.store.get('poll_winners', []),
                                                          samples), self.store['model'])
        draft = release.parse_json(turn.text) if turn.ok else None
        if not draft or not draft.get('summary') or not draft.get('message'):
            await self.alert('❌ Could not write release notes', turn.text[-800:])
            return False
        self.store['candidate'] = {'version': version, 'summary': str(draft['summary'])[:600],
                                   'message': str(draft['message'])[:900], 'commit': engine.head()}
        self.store.save()
        embed = discord.Embed(title=f'🚀 Ready to release {version}', color=GREEN,
                              description=self.store['candidate']['summary'])
        embed.add_field(name='Message from you (shown to players)', value=self.store['candidate']['message'][:1024],
                        inline=False)
        embed.add_field(name='Changes', value='\n'.join(f'• {s}' for s in subjects[:12])[:1024], inline=False)
        if risky:
            embed.add_field(name='⚠️ Check first', inline=False,
                            value='Game code or the save format changed. Notes will say it plays with older versions.')
        await self.say('control-chat', f'<@{self.owner}>', embed=embed, view=ReleaseView(self),
                       allowed_mentions=discord.AllowedMentions(users=[discord.Object(self.owner)]))
        return True

    async def ship(self, interaction, everyone):
        candidate = self.store.get('candidate')
        if not candidate or self.mode == 'shipping':
            await interaction.response.send_message('There is nothing waiting to ship.', ephemeral=True)
            return
        await interaction.response.edit_message(content=f"Shipping {candidate['version']}…", view=None)
        self.pause_loop()
        self.mode = 'shipping'
        version = candidate['version']
        try:
            async with self.agent.lock:
                if engine.head() != candidate['commit'] or engine.branch() != 'main' or engine.dirty_files():
                    raise release.ReleaseError('The project changed since this was drafted. Run `!release` again.')
                ok, tail = await asyncio.to_thread(engine.run_checks)
                if not ok:
                    raise release.ReleaseError(tail)
                commit = await asyncio.to_thread(release.commit_and_tag, version, candidate['summary'],
                                                 candidate['message'])
            await self.say('control-chat', 'Tag pushed. Building the installers (about 10 minutes)…')
            if not await asyncio.to_thread(release.wait_for_build, version):
                async with self.agent.lock:
                    await asyncio.to_thread(release.undo, version, engine.REPO, commit)
                raise release.ReleaseError('The installer build failed, so players see nothing new. '
                                           'Check the Release workflow on GitHub.')
            async with self.agent.lock:
                await asyncio.to_thread(release.publish_main)
        except release.ReleaseError as error:
            self.mode = 'idle'
            self.store['candidate'] = None
            self.store.save()
            await self.alert('❌ Release stopped', str(error)[:1500])
            return
        self.mode = 'idle'
        self.store['candidate'] = None
        self.store['announced'] = version
        self.store['poll_winners'] = []
        self.store.save()
        embed = discord.Embed(title=f'🎉 SplitSync {version} is out', color=GREEN, description=candidate['summary'],
                              url=f'https://github.com/LemonSPY/yoshis-island-coop-online/releases/tag/sidekick-v{version}')
        embed.add_field(name='From the developer', value=candidate['message'][:1024], inline=False)
        await self.say('announcements', '@everyone' if everyone else None, embed=embed,
                       allowed_mentions=discord.AllowedMentions(everyone=everyone))
        if not await asyncio.to_thread(release.web_issue, version, candidate['summary']):
            await self.say('control-chat', 'The website issue could not be opened; tell ChatGPT about this release.')
        await self.say('control-chat', f'{version} is released. Loop resumed.')
        self.start_loop()

    # polls ────────────────────────────────────────────────────────────────

    async def draft_poll(self):
        text = roadmap.read()
        data = roadmap.metrics(text)
        current = data['current']
        upcoming = [t.text for p in data['phases'] if p.number > current.number for t in p.tasks if not t.done]
        ideas = [t.text for p in data['phases'] for t in p.tasks if not t.done and t.text.endswith('(community)')]
        try:
            vision = (REPO/'VISION.md').read_text(encoding='utf-8')
        except OSError:
            vision = ''
        turn = await self.agent.plan(status.poll_prompt(vision, current.name, upcoming, ideas), self.store['model'])
        poll = status.clean_poll(release.parse_json(turn.text)) if turn.ok else None
        if not poll:
            await self.say('control-chat', f'Could not draft a poll: {turn.text[-500:]}')
            return
        self.store['poll_draft'] = poll
        self.store.save()
        embed = discord.Embed(title='🗳️ Poll draft', color=BLUE, description=poll['debrief'])
        embed.add_field(name=poll['question'][:256], inline=False,
                        value='\n'.join(f'{i}. {o}' for i, o in enumerate(poll['options'], 1)))
        await self.say('control-chat', embed=embed, view=PollView(self))

    async def post_poll(self, interaction):
        draft = self.store.get('poll_draft')
        channel = self.channel('announcements')
        if not draft or not channel:
            await interaction.response.send_message('There is no poll waiting.', ephemeral=True)
            return
        await interaction.response.edit_message(content='Posting the poll…', view=None)
        poll = discord.Poll(question=draft['question'], duration=timedelta(days=3), multiple=True)
        for option in draft['options']:
            poll.add_answer(text=option)
        role = interaction.guild.get_role(self.store['roles'].get(VOTER, 0))
        await channel.send(embed=discord.Embed(title='🗺️ Where SplitSync goes next', description=draft['debrief'],
                                               color=BLUE))
        message = await channel.send(role.mention if role else None, poll=poll,
                                     allowed_mentions=discord.AllowedMentions(roles=[role] if role else []))
        self.store['poll'] = {'channel': channel.id, 'message': message.id, 'ends': time.time() + 3 * 86400}
        self.store['poll_draft'] = None
        self.store.save()

    async def check_poll(self):
        poll = self.store.get('poll')
        if not poll or time.time() < poll['ends'] + 120:
            return
        channel = self.get_channel(poll['channel'])
        try:
            message = await channel.fetch_message(poll['message'])
        except (discord.HTTPException, AttributeError):
            self.store['poll'] = None
            self.store.save()
            return
        chosen = status.winners([(a.text, a.vote_count) for a in message.poll.answers])
        self.store['poll'] = None
        if chosen:
            text = roadmap.read()
            current = roadmap.metrics(text)['current'].number
            phases = [p.number for p in roadmap.parse(text)[0]]
            target = next((n for n in phases if n > current), current)
            for option in chosen:
                text = roadmap.add_task(text, target, 'Voted by players: ' + option, community=True)
            roadmap.write(roadmap.recalculate(text))
            self.store['poll_winners'] = chosen
            await channel.send('The votes are in. Added to the roadmap: ' + ', '.join(chosen))
        self.store.save()

    async def ticker(self):
        count = 0
        while not self.is_closed():
            try:
                await self.refresh_projection()
                await self.refresh_games()
                await self.check_blocked()
                if count % 5 == 0:
                    await self.announce_release()
            except Exception as error:                 # a bad tick must not end the ticker
                engine.log(f'ticker: {type(error).__name__}: {error}')
            count += 1
            await asyncio.sleep(60)

    # the loop ─────────────────────────────────────────────────────────────

    def start_loop(self):
        self.loop_wanted = True
        self.store['loop_wanted'] = True
        self.store.save()
        self.set_state('RUNNING')
        self.wake.set()
        if self.loop_task and not self.loop_task.done():
            return 'The loop is already running.'
        self.loop_task = asyncio.create_task(self.run_loop())
        return 'Loop started.'

    def pause_loop(self, state='PAUSED', reason=''):
        self.loop_wanted = False
        self.store['loop_wanted'] = False
        self.store.save()
        self.set_state(state, reason)
        self.wake.set()
        return 'Paused. A turn already running will finish.' if self.agent.busy else 'Paused.'

    async def sleep(self, seconds):
        """Wait, but wake at once for Start or Pause."""
        self.wake.clear()
        try:
            await asyncio.wait_for(self.wake.wait(), seconds)
        except asyncio.TimeoutError:
            pass

    async def stop_with(self, title, reason):
        self.pause_loop()
        await self.alert(title, reason + '\n\nThe loop is paused.')

    async def run_loop(self):
        failures = stalls = 0
        try:
            while self.loop_wanted:
                outcome = await self.iteration()
                if outcome == 'progress':
                    failures = stalls = 0
                    await self.sleep(15)
                elif outcome == 'stall':
                    stalls += 1
                    if stalls >= 2:
                        await self.stop_with('⚠️ No progress', 'Two turns in a row finished nothing.')
                    await self.sleep(30)
                elif outcome == 'error':
                    failures += 1
                    if failures >= 2:
                        await self.stop_with('❌ The loop keeps failing', 'See tools/loop.log.')
                    await self.sleep(60)
                elif outcome == 'stop':
                    break
        except Exception as error:
            engine.log(f'loop crashed: {type(error).__name__}: {error}')
            await self.stop_with('❌ Loop crashed', f'{type(error).__name__}: {error}')

    async def iteration(self):
        text = roadmap.read()
        state = roadmap.get_state(text)
        if state in ('BLOCKED', 'COMPLETE'):
            self.pause_loop(state, roadmap.header_value(text, 'BLOCKER_REASON'))
            await self.check_blocked()
            return 'stop'
        phases, waiting = roadmap.parse(text)
        if not roadmap.unblocked(phases):
            open_items = '; '.join(t.text for t in waiting if not t.done) or 'every remaining task is blocked'
            self.pause_loop('BLOCKED', 'No unblocked tasks left. Waiting on: ' + open_items)
            await self.check_blocked()
            return 'stop'
        async with self.agent.lock:                    # let a chat or self-update turn finish first
            current, dirty = engine.branch(), engine.dirty_files()
        if current != 'main':
            await self.stop_with('⚠️ Not on main', f'The repository is on `{current}`. Switch to `main` first.')
            return 'stop'
        if dirty:
            await self.stop_with('⚠️ Uncommitted changes', 'Someone else\'s or unfinished work is in the folder, '
                                 'so nothing was touched:\n' + '\n'.join(dirty[:15]))
            return 'stop'
        before = engine.head()
        done = {t.text for p in phases for t in p.tasks if t.done}
        phase = roadmap.active_phase(phases).number
        started = time.time()
        self.mode, self.turn_started = 'working', started
        self.turn_task = roadmap.unblocked(phases)[0].text
        await self.say('live-progress', f'🔨 Started: {self.turn_task[:1800]}')
        await self.refresh_dashboard()
        try:
            turn = await self.agent.run(engine.LOOP_PROMPT, self.store['model'], 40, self.permission_mode,
                                        ITERATION_TIMEOUT)
        finally:
            self.mode = 'idle'
        if turn.kind == 'killed':
            return 'stop'
        if turn.kind == 'auth':
            await self.stop_with('🔑 Claude is signed out', 'Run `claude` in a terminal on the PC and use `/login`.')
            return 'stop'
        if turn.kind == 'rate_limit':
            until = turn.reset
            await self.alert('⏳ Claude rate limit', f'Sleeping until <t:{int(until.timestamp())}:t> '
                                                    f'(<t:{int(until.timestamp())}:R>), then resuming.')
            self.mode = 'sleeping'
            while self.loop_wanted and datetime.now() < until:
                await self.sleep(min(300, max(1, (until - datetime.now()).total_seconds())))
            self.mode = 'idle'
            return 'waited'
        if turn.kind in ('error', 'timeout'):
            await self.alert('❌ Turn failed', turn.text[-1500:])
            return 'error'
        codex = engine.marker('CODEX_RATE_LIMIT', turn.text)
        if codex:
            await self.alert('⏳ Codex rate limit', f'{codex}\nClaude is doing the work itself meanwhile.')
        failed = engine.marker('BUILD_FAILED', turn.text)
        if failed:
            await self.stop_with('❌ Build failed', failed)
            return 'stop'
        roadmap.write(roadmap.recalculate(roadmap.read()))
        committed = engine.head() != before
        finished = [t.text for p in roadmap.parse(roadmap.read())[0] for t in p.tasks if t.done and t.text not in done]
        if committed:
            ok, tail = await asyncio.to_thread(engine.run_checks)
            if not ok:
                await self.stop_with('❌ Tests fail after the last commit', tail)
                return 'stop'
        if not self.loop_wanted:
            self.set_state('PAUSED')
        if committed or finished:
            self.store['durations'] = (self.store['durations'] + [time.time() - started])[-20:]
            if finished:
                self.store['last_done'] = finished[-1]
            self.store.save()
            await self.report_progress(turn, before, finished, started)
        await self.refresh_projection()
        await self.refresh_games()
        await self.check_blocked()
        if finished:
            await self.milestone(phase)
        await self.refresh_dashboard()
        return 'progress' if committed or finished else 'stall'

    async def milestone(self, number):
        """Draft a poll when a phase is nearly done; stop at the release gate when it is done."""
        phase = next((p for p in roadmap.parse(roadmap.read())[0] if p.number == number), None)
        if not phase or not phase.tasks:
            return
        open_now = len(roadmap.unblocked([phase]))
        if phase.done / len(phase.tasks) >= 0.8 and self.store.get('polled_phase') != number \
                and not self.store.get('poll'):
            self.store['polled_phase'] = number
            self.store.save()
            await self.draft_poll()
        if not open_now and self.store.get('released_phase') != number:
            self.store['released_phase'] = number
            self.store.save()
            if await self.draft_release():
                self.pause_loop()

    async def report_progress(self, turn, before, finished, started):
        data = roadmap.metrics(roadmap.read())
        current = data['current']
        embed = discord.Embed(title='✅ ' + (finished[0][:200] if finished else 'Progress committed'),
                              description='\n'.join(f'• {t}' for t in finished[1:])[:1000] or None, color=GREEN)
        embed.add_field(name=f'Phase {current.number}: {current.name}',
                        value=f'{roadmap.bar(current.done, len(current.tasks))} {current.done}/{len(current.tasks)}',
                        inline=False)
        embed.add_field(name='Velocity', value=data['velocity'])
        embed.add_field(name='Phase ETA', value=data['phase_eta'])
        embed.add_field(name='Release ETA', value=data['release_eta'])
        if engine.head() != before:
            files = engine.changed_since(before)
            listed = '\n'.join(files[:12]) + (f'\n… +{len(files) - 12} more' if len(files) > 12 else '')
            embed.add_field(name=f'Commit {engine.head()[:8]}', value=listed[:1024] or '—', inline=False)
        embed.add_field(name='Summary', value=turn.text.strip()[:600] or '—', inline=False)
        extra = {}
        preview = engine.PREVIEW
        if preview.is_file() and preview.stat().st_mtime >= started and preview.stat().st_size < 8_000_000:
            extra['file'] = discord.File(io.BytesIO(preview.read_bytes()), filename='preview.png')
            embed.set_image(url='attachment://preview.png')
        await self.say('live-progress', embed=embed, **extra)

    # talking to the owner ─────────────────────────────────────────────────

    async def on_message(self, message):
        if message.author.id != self.owner or not message.guild or message.guild.id != self.guild_id:
            return
        content = message.content.strip()
        if content == '!rebuild':
            await message.channel.send('Restore the SplitSync layout? Other channels move to a private archive.',
                                       view=RebuildView(self))
            return
        private = {self.store['channels'].get(n, {}).get('id') for n in ('control-chat', 'blockers-alerts')}
        command, _, rest = content.partition(' ')
        if command in ('!release', '!poll', '!played', '!runs', '!issue'):
            if message.channel.id not in private:
                await message.channel.send('Use this in #control-chat.')
            elif command == '!release':
                if self.agent.busy:
                    await message.channel.send('Pause the loop and wait for the turn to finish first.')
                else:
                    self.pause_loop()
                    await self.draft_release()
            elif command == '!poll':
                await self.draft_poll()
            else:
                try:
                    self.record_playtest(command, rest.strip())
                    await self.refresh_games()
                    await message.channel.send('Recorded.')
                except (ValueError, OSError) as error:
                    await message.channel.send(str(error))
            return
        if content.startswith('!server'):
            if message.channel.id not in private:
                await message.channel.send('Use this in #control-chat.')
                return
            await self.server_request(message, content[len('!server'):].strip())
        elif content and not content.startswith('!') and message.channel.id in private:
            await self.chat(message, content)

    async def server_request(self, message, request):
        if not request:
            await message.channel.send('Say what to change, e.g. `!server add a #yoshi-playtest channel`.')
            return
        async with message.channel.typing():
            turn = await self.agent.plan(actions.planner_prompt(self.store.layout(), request), self.store['model'])
        plan = actions.extract_plan(turn.text) if turn.ok else None
        if not plan:
            await message.channel.send(chunks(f'No plan ({turn.kind}): {turn.text}')[0])
            return
        await self.execute(message.channel, *plan)

    async def chat(self, message, content):
        if self.agent.busy:
            await message.channel.send('A turn is running; your message is queued behind it.')
        text = roadmap.read()
        was = roadmap.get_state(text)
        history = '\n'.join(self.store['chat'][-8:])
        prompt = (
            'You are answering the project owner from Discord, in the SplitSync repository. Read CLAUDE.md and '
            f'ROADMAP.md as needed. Current STATE: {was}. BLOCKER_REASON: {roadmap.header_value(text, "BLOCKER_REASON")}\n'
            f'Recent chat:\n{history}\n\nOwner says:\n{content}\n\n'
            'If this answers a blocker or changes priorities, update ROADMAP.md, set STATE: RUNNING when work can '
            'continue, and commit. Reply in under 1500 characters. If they want the Discord server or the bot '
            'changed, do not edit files for that; instead include a plan. ' + actions.SCHEMA.replace(
                'Reply with one fenced block and nothing else:', 'The plan format (only when needed):')
            + f'\nServer layout: {json.dumps(self.store.layout(), ensure_ascii=False)}')
        async with message.channel.typing():
            turn = await self.agent.run(prompt, self.store['model'], 25, self.permission_mode, ITERATION_TIMEOUT)
        if turn.kind == 'auth':
            await message.channel.send('Claude is signed out on the PC. Run `claude` there and use `/login`.')
            return
        if turn.kind == 'rate_limit':
            await message.channel.send(f'Rate limited. Try again <t:{int(turn.reset.timestamp())}:R>.')
            return
        plan = actions.extract_plan(turn.text)
        reply = actions.strip_plan(turn.text)
        for part in chunks(reply) if reply else []:
            await message.channel.send(part)
        self.store['chat'] = (self.store['chat'] + [f'Owner: {content[:400]}', f'Claude: {reply[:400]}'])[-8:]
        self.store.save()
        if plan:
            await self.execute(message.channel, *plan)
        await self.refresh_projection()
        if was == 'BLOCKED' and roadmap.get_state(roadmap.read()) == 'RUNNING':
            self.start_loop()
            await message.channel.send('Unblocked. Loop resumed.')

    # server actions ───────────────────────────────────────────────────────

    async def execute(self, channel, summary, plan, errors):
        results = [f'⚠️ {e}' for e in errors]
        features = []
        for action in plan:
            if action['type'] == 'update_bot_feature':
                features.append(action['instruction'])
                continue
            try:
                results.append('✅ ' + await self.apply(self.home, action))
            except (discord.HTTPException, ValueError) as error:
                results.append(f"⚠️ {action['type']}: {error}")
        self.store.save()
        await channel.send(chunks('\n'.join(filter(None, [summary] + results)) or 'Nothing to change.')[0])
        if features:
            await self.update_self(channel, '\n'.join(features))

    async def apply(self, guild, action):
        kind = action['type']
        if kind == 'create_category':
            await self.ensure_category(guild, action['name'], action['private'])
            return f"category {action['name']}"
        if kind == 'create_channel':
            category = None
            if action['category']:
                wanted = action['category'].lower()
                name = next((n for n in self.store['categories'] if wanted in n.lower()), action['category'])
                category = await self.ensure_category(guild, name, action['private'] or name == DEV)
            private = action['private'] or bool(category and category.name == DEV)
            await self.ensure_channel(guild, action['name'], category, action['topic'], private)
            return f"channel #{action['name']}"
        if kind == 'create_role':
            role = await self.ensure_role(guild, action['name'])
            if action['self_assign'] and not role.permissions.value and action['name'] not in self.store['self_roles']:
                self.store['self_roles'].append(action['name'])
            return f"role {action['name']}"
        if kind == 'post_menu':
            if action['channel'] not in self.store['channels']:
                raise ValueError(f"unknown channel #{action['channel']}")
            if action['menu'] == 'role_selector':
                for name in action['roles']:
                    role = await self.ensure_role(guild, name)
                    if role.permissions.value:
                        raise ValueError(f'{name} grants permissions, so members cannot self-assign it')
                if action['roles']:
                    self.store['self_roles'] = action['roles']
                await self.post_role_menu(action['channel'], action['title'], action['body'])
            elif action['menu'] == 'feedback_button':
                await self.post_feedback(action['channel'], action['title'], action['body'] or 'Share feedback below.')
            else:
                await self.keep_message(f"info:{action['channel']}:{action['title']}", action['channel'],
                                        embed=discord.Embed(title=action['title'], description=action['body'],
                                                            color=BLUE))
            return f"{action['menu']} in #{action['channel']}"
        if kind == 'update_roadmap':
            text = roadmap.read()
            phase = action['phase'] or roadmap.metrics(text)['current'].number
            for task in action['add_tasks']:
                text = roadmap.add_task(text, phase, task)
            roadmap.write(roadmap.recalculate(text))
            await self.refresh_projection()
            return f"{len(action['add_tasks'])} task(s) added to phase {phase}"
        raise ValueError('unknown action')

    async def update_self(self, channel, instruction):
        """Claude edits the bot; it is kept only if it compiles, loads and passes its tests."""
        if engine.dirty_files():
            await channel.send('There are uncommitted changes in the folder, so I did not edit the bot.')
            return
        await channel.send('Editing the bot…')
        turn = await self.agent.run(
            'Change SplitSync\'s Discord bot. Edit only tools/discord_loop_bot.py, tools/loopbot/ and '
            'tools/test_loopbot.py (and tools/requirements-bot.txt if needed). Do not commit. Keep the '
            f'owner-only checks, mention limits and secret handling. Change requested:\n{instruction}',
            self.store['model'], 40, self.permission_mode, ITERATION_TIMEOUT)
        changed = engine.dirty_files()
        outside = [f for f in changed if not f.startswith(BOT_FILES)]
        problem = ''
        if not turn.ok:
            problem = f'The turn ended with {turn.kind}: {turn.text[-600:]}'
        elif outside:
            problem = 'It changed files outside the bot: ' + ', '.join(outside[:8])
        elif not changed:
            await channel.send(chunks('No code change was made. ' + turn.text)[0])
            return
        else:
            problem = await asyncio.to_thread(check_code)
        if problem:
            restore(changed)
            await channel.send(chunks(f'Update rejected and undone. {problem}')[0])
            return
        engine.git('add', '--', *changed)
        engine.git('commit', '-m', 'Discord bot: ' + roadmap.one_line(instruction, 60))
        await channel.send('Checks passed and committed. Restarting…')
        self.restart = True
        await self.close()


def check_code():
    """Empty when the bot on disk compiles, builds its menus and passes its tests."""
    files = ['tools/discord_loop_bot.py', *(f'tools/loopbot/{p.name}' for p in (REPO/'tools'/'loopbot').glob('*.py'))]
    for command in ([sys.executable, '-m', 'py_compile', *files],
                    [sys.executable, 'tools/discord_loop_bot.py', '--check'],
                    [sys.executable, '-m', 'unittest', 'discover', '-s', 'tools']):
        result = subprocess.run(command, cwd=REPO, capture_output=True, text=True, errors='replace', timeout=300)
        if result.returncode:
            return (result.stderr or result.stdout)[-900:]
    return ''


def restore(paths):
    """Undo a rejected self-update. Only used when the folder was clean beforehand."""
    tracked = set(engine.git('ls-files').splitlines())
    for path in paths:
        if path in tracked:
            engine.git('checkout', 'HEAD', '--', path)
        else:
            target = (REPO/path).resolve()
            if target.is_file() and REPO.resolve() in target.parents:
                target.unlink()


async def build_views():
    bot = LoopBot(owner=1, guild_id=1)
    await bot.setup_hook()
    RebuildView(bot)
    ReleaseView(bot)
    PollView(bot)
    FeedbackModal(bot)
    await bot.close()


def main(argv):
    if '--check' in argv:
        asyncio.run(build_views())
        print('ok')
        return 0
    if '--child' not in argv:                # supervisor: start the bot again after a self-update
        extra = []
        while True:
            code = subprocess.call([sys.executable, str(Path(__file__).resolve()), '--child', *argv, *extra])
            if code != RESTART:
                return code
            extra = ['--resume']
    load_dotenv(REPO/'.env')
    token = os.environ.get('DISCORD_BOT_TOKEN', '').strip()
    try:
        owner = int(os.environ['DISCORD_USER_ID'])
        guild_id = int(os.environ['DISCORD_GUILD_ID'])
    except (KeyError, ValueError):
        owner = guild_id = 0
    if not token or not owner or not guild_id:
        print('Fill in DISCORD_BOT_TOKEN, DISCORD_GUILD_ID and DISCORD_USER_ID in .env (copy .env.example).')
        return 2
    lock = socket.socket()
    try:
        lock.bind(('127.0.0.1', INSTANCE_PORT))
    except OSError:
        print('The bot is already running on this PC.')
        return 2
    mode = os.environ.get('CLAUDE_PERMISSION_MODE', '').strip() or 'auto'

    async def run():
        bot = LoopBot(owner, guild_id, resume='--resume' in argv, permission_mode=mode)
        try:
            await bot.start(token)
        finally:
            bot.agent.kill()
            if not bot.is_closed():
                await bot.close()
        return RESTART if bot.restart else 0

    try:
        return asyncio.run(run())
    except KeyboardInterrupt:
        return 0
    except discord.PrivilegedIntentsRequired:
        print('Turn on "Message Content Intent" and "Server Members Intent" in the Developer Portal (Bot page).')
        return 2
    except discord.LoginFailure:
        print('Discord rejected DISCORD_BOT_TOKEN.')
        return 2
    finally:
        lock.close()


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
