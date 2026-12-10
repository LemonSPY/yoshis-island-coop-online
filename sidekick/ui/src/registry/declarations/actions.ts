// The whole menu map. Each action says what it does; `place()` says where it shows.
import { action } from '../actions';
import { place } from '../slots';
import { command, navigate, openSheet, toast } from '../../shell/ui';
import { app } from '../../shell/state';
import { get } from 'svelte/store';
import type { Game, Friend } from '../../bridge/types';
import type { AppState, FoundGame } from '../../bridge/api';

const ready = (g?: Game) => !!g && g.installed;

// --- Game page and My Games cards ---------------------------------------------------------
action({ id: 'host', label: 'Host co-op', icon: 'play', primary: true,
  enabled: (g: Game) => ready(g) && g.mode === 'coop', reason: (g: Game) => !ready(g) ? 'Pick the game file first' : 'Solo only: no co-op build for this game',
  run: (g: Game) => openSheet('host', g) });
action({ id: 'solo', label: 'Play solo', icon: 'user',
  enabled: (g: Game) => ready(g), reason: () => 'Pick the game file first',
  run: (g: Game) => command('play', [g.id]) });
action({ id: 'join', label: 'Join a friend', icon: 'users',
  enabled: (g: Game) => ready(g) && g.mode === 'coop', reason: () => 'Co-op ready games only',
  run: (g: Game) => openSheet('join', g) });
action({ id: 'setup', label: 'Game setup', icon: 'wrench', run: (g: Game) => openSheet('setup', g) });
action({ id: 'controls', label: 'Controls', icon: 'pad', run: (g: Game) => openSheet('controls', g) });
action({ id: 'saves', label: 'Saves', icon: 'save', run: (g: Game) => navigate('library', { tab: 'Saves' }) });
action({ id: 'mods', label: 'Mods', icon: 'puzzle', run: (g: Game) => openSheet('mods', g) });
action({ id: 'backups', label: 'Back up now', icon: 'save', run: (g: Game) => command('backup', [g.id]) });
action({ id: 'open-game', label: 'Open game page', icon: 'grid', run: (g: Game) => navigate('game', { gameId: g.id }) });
action({ id: 'add-game', label: 'Add game', icon: 'plus', primary: true, run: () => openSheet('setup') });
action({ id: 'scan', label: 'Scan my folders', icon: 'search',
  enabled: (s?: AppState) => !s?.scanning, reason: () => 'Scanning now',
  run: () => command(get(app)?.settings.folders.length ? 'scan' : 'scan-pick', []) });
action({ id: 'scan-pick', label: 'Add a folder', icon: 'folder', primary: true,
  enabled: (s?: AppState) => !s?.scanning, reason: () => 'Scanning now',
  run: () => command('scan-pick', []) });
action({ id: 'add-found', label: 'Add all', icon: 'plus', primary: true,
  enabled: (s?: AppState) => !!s?.found?.some((f) => !f.needs), reason: () => 'Open Review to see what is missing',
  run: async () => { for (const f of get(app)?.found ?? []) if (!f.needs) await command('scan-add', [f.gameId]); } });
action({ id: 'review-found', label: 'Review', icon: 'eye', run: () => openSheet('found') });
action({ id: 'scan-folders', label: 'Folders', icon: 'folder', run: () => openSheet('found') });
action({ id: 'found-add', label: 'Add', icon: 'plus', primary: true, run: (f: FoundGame) => command('scan-add', [f.gameId]) });
action({ id: 'found-setup', label: 'Game setup', icon: 'wrench',
  run: (f: FoundGame) => openSheet('setup', get(app)?.games.find((g) => g.id === f.gameId)) });
action({ id: 'folder-forget', label: 'Remove', icon: 'x', tone: 'danger', run: (folder: string) => command('scan-forget', [folder]) });
action({ id: 'cover-art', label: 'Covers and metadata', icon: 'image', status: 'planned', needs: 'metadata',
  run: () => toast('Covers arrive with metadata.', 'info') });

// --- Friends --------------------------------------------------------------------------------
action({ id: 'friend-send', label: 'Send a file', icon: 'send', run: (f: Friend) => openSheet('send-file', { friend: f }) });
action({ id: 'friend-join', label: 'Join', icon: 'users', primary: true,
  enabled: (f: Friend) => f.presence === 'hosting', reason: () => 'They are not hosting right now',
  run: (f: Friend) => command('friend-join', [f.name]) });
action({ id: 'friend-invite', label: 'Invite', icon: 'plus', status: 'planned', needs: 'invites',
  run: () => toast('Invites are coming soon.', 'info') });
action({ id: 'friend-remove', label: 'Remove friend', icon: 'x', tone: 'danger', run: (f: Friend) => command('friend-remove', [f.name]) });
action({ id: 'friend-add', label: 'Add by code', icon: 'plus', status: 'planned', needs: 'friend-accounts',
  run: () => toast('Adding by code is coming soon.', 'info') });

// --- Library --------------------------------------------------------------------------------
action({ id: 'file-add', label: 'Add files', icon: 'plus', primary: true, run: () => command('file-pick', []) });
action({ id: 'file-export', label: 'Save a copy', icon: 'download', run: (f: any) => command('file-export', [f.id]) });
action({ id: 'file-remove', label: 'Remove', icon: 'x', tone: 'danger', run: (f: any) => command('file-remove', [f.id]) });
action({ id: 'file-send', label: 'Send to friend', icon: 'send', run: (f: any) => openSheet('send-file', { file: f }) });
action({ id: 'save-restore', label: 'Restore', icon: 'undo', run: (s: any) => command('restore', [s.id]) });
action({ id: 'transfer-accept', label: 'Accept', icon: 'check', primary: true, run: (t: any) => command('file-accept', [t.id]) });
action({ id: 'transfer-decline', label: 'Decline', icon: 'x', tone: 'danger', run: (t: any) => command('file-decline', [t.id]) });
action({ id: 'transfer-cancel', label: 'Stop', icon: 'x', tone: 'danger', run: (t: any) => command('file-cancel', [t.id]) });

// --- Global ---------------------------------------------------------------------------------
action({ id: 'settings', label: 'Settings', icon: 'gear', run: () => openSheet('settings') });
action({ id: 'send-logs', label: 'Save logs for a bug report', icon: 'bug', run: () => command('send-logs', []) });
action({ id: 'sign-out', label: 'Sign out', icon: 'logout', tone: 'danger', run: () => command('logout', []) });
action({ id: 'check-updates', label: 'Check for updates', icon: 'refresh', run: () => command('version', []) });

// --- Placements (one line each) -------------------------------------------------------------
place('host', 'game.primary', 'game.card.hover', 'palette');
place('solo', 'game.primary', 'game.card.hover', 'palette');
place('join', 'game.primary', 'palette');
place('setup', 'game.more', 'game.card.needs_setup', 'palette');
place('controls', 'game.links', 'game.more');
place('saves', 'game.links', 'game.more');
place('mods', 'game.links', 'game.more');
place('backups', 'game.more');
place('open-game', 'game.card.hover');
place('add-game', 'games.primary', 'palette');
place('open-game', 'home.hero');
place('scan', 'games.secondary', 'found.footer');
place('scan-folders', 'games.secondary', 'settings.library');
place('add-found', 'games.found.primary');
place('review-found', 'games.found.primary');
place('scan-pick', 'found.footer');
place('scan-pick', 'setup.games.pick');
place('scan', 'setup.games.scan');
place('add-found', 'setup.games.add');
place('found-add', 'found.row');
place('found-setup', 'found.row.setup');
place('folder-forget', 'folder.row');
place('cover-art', 'game.more');

place('friend-join', 'friend.primary', 'friend.row');
place('friend-send', 'friend.row', 'friend.more');
place('friend-invite', 'friend.more');
place('friend-remove', 'friend.more');
place('friend-add', 'friends.primary');

place('file-add', 'library.files.primary', 'palette');
place('file-send', 'file.row', 'file.more');
place('file-export', 'file.more');
place('file-remove', 'file.more');
place('save-restore', 'save.row');
place('transfer-accept', 'transfer.in.primary');
place('transfer-decline', 'transfer.in.more');
place('transfer-cancel', 'transfer.out.more');

place('settings', 'sidebar.footer', 'palette');
place('send-logs', 'settings.help', 'palette');
place('sign-out', 'settings.account');
place('check-updates', 'settings.updates', 'palette');

// --- Sheet and page actions that take a richer context --------------------------------------
action({ id: 'host-start', label: 'Start co-op', icon: 'play', primary: true,
  enabled: (c: any) => !!c?.room?.trim(), reason: () => 'Name the room first',
  run: (c: any) => command('host', [c.game.id, c.room.trim()]) });
action({ id: 'join-room', label: 'Join room', icon: 'users', primary: true,
  enabled: (c: any) => !!c?.room?.trim(), reason: () => 'Type the room name',
  run: (c: any) => command('join', [c.game.id, c.room.trim()]) });
action({ id: 'game-path-save', label: 'Save game file', icon: 'check', primary: true,
  enabled: (c: any) => !!c?.path?.trim(), reason: () => 'Paste the path to the game file',
  run: (c: any) => command('game-path', [c.game.id, c.path.trim()]) });
action({ id: 'mods-refresh', label: 'Refresh list', icon: 'refresh', run: (g: Game) => command('mods', [g.id]) });
place('host-start', 'host.footer');
place('join-room', 'join.footer');
place('game-path-save', 'setup.footer');
place('mods-refresh', 'mods.footer');
place('backups', 'library.saves.primary');
place('file-add', 'library.files.primary');
place('friend-invite', 'host.invite');
place('open-game', 'home.hero');
