// Every setting, once. The Settings sheet and the terminal (`set`/existing commands) read the same declarations.
import { setting } from '../settings';

// Account
setting({ key: 'account.email', label: 'Signed in as', category: 'account', control: { type: 'info' }, default: '' });
setting({ key: 'account.signout', label: 'Sign out', category: 'account', control: { type: 'info' }, default: '' });

// Controls
setting({ key: 'device', label: 'Default device', category: 'controls', control: { type: 'choice', options: ['Xbox controller', 'Keyboard'] },
  default: 'Xbox controller', command: (v) => ['device', [v === 'Keyboard' ? 'keyboard' : 'xbox']] });
setting({ key: 'volume', label: 'Game volume', category: 'controls', control: { type: 'slider', min: 0, max: 100, unit: '%' },
  default: 80, command: (v) => ['volume', [v]] });

// Online
setting({ key: 'delay', label: 'Preferred input delay', category: 'online', control: { type: 'slider', min: 2, max: 16, unit: ' frames' },
  default: 8, hint: '8 is recommended. The lobby may negotiate a different delay.', command: (v) => ['delay', [v]] });

// Library
setting({ key: 'folders', label: 'Auto-detect folders', category: 'library', control: { type: 'text' }, default: '', status: 'planned', needs: 'rom-scan' });

// Saves and storage
setting({ key: 'backup-keep', label: 'Backups kept per game', category: 'saves', control: { type: 'info' }, default: '40',
  hint: 'Backups are made automatically whenever a save changes.' });
setting({ key: 'cloud-sync', label: 'Cloud backup', category: 'saves', control: { type: 'info' }, default: 'off', status: 'planned', needs: 'shared-saves' });

// Appearance
setting({ key: 'transparency', label: 'Window transparency', category: 'appearance', control: { type: 'choice', options: ['Auto', 'Off'] },
  default: 'Auto', hint: 'Off uses a solid window when the system blur is unavailable.', command: (v) => ['set', ['transparency', v]] });
setting({ key: 'reduce-motion', label: 'Reduce motion', category: 'appearance', control: { type: 'toggle' }, default: false,
  command: (v) => ['motion', [v ? 'on' : 'off']] });
setting({ key: 'show-fps', label: 'Show FPS in game', category: 'appearance', control: { type: 'toggle' }, default: false,
  command: (v) => ['fps', [v ? 'on' : 'off']] });

// Updates
setting({ key: 'auto-update', label: 'Install updates automatically when idle', category: 'updates', control: { type: 'toggle' }, default: true,
  command: (v) => ['auto-update', [v ? 'on' : 'off']] });

// Help
setting({ key: 'logs', label: 'Bug report logs', category: 'help', control: { type: 'info' }, default: '',
  hint: 'Saved to a file you choose. Emails, names, IPs and tokens are blanked out. Nothing is uploaded.' });

// Package owner (shown only to the owner account)
setting({ key: 'owner-keys', label: 'Send saved package keys', category: 'owner', control: { type: 'info' }, default: '', hidden: true });
