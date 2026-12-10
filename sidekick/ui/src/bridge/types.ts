export interface Account { email: string; displayName?: string; username?: string; avatar?: string; signedIn: boolean; note?: string }
export interface Game {
  id: string;
  title: string;
  system: string;           // e.g. "SNES"
  mode: 'coop' | 'solo';    // co-op ready or solo only
  status: 'ready' | 'testing' | 'setup' | 'planned';
  installed: boolean;
  lastPlayed?: string;
  newlyAdded?: boolean;
  art: { cover: string; hero: string; logo?: string };   // data: URLs or demo placeholders
  rating?: string;
  ageRating?: string;
  controller?: string;
  save?: string;
}
export interface Friend { id: string; name: string; username?: string; email?: string; presence: 'online' | 'hosting' | 'away' | 'offline'; activity?: string; avatar: string; sharesSave?: boolean }
export interface Room { id: string; name: string; game: string; host: string; players: number; status: string }
export interface Transfer { id: string; name: string; size: number; direction: 'in' | 'out'; friend: string; status: string; done: number }
export interface LibraryFile { id: string; name: string; size: number; from?: string; added: string }
export interface Save { id: string; game: string; when: string; note: string; kind: 'local' | 'documents' }
export interface Settings { delay: number; device: string; volume: number; muted: boolean; fps: boolean; reduceMotion: boolean; transparency: 'auto' | 'off'; autoUpdate: boolean; folders: string[]; theme: string }
export interface Notice { id: string; text: string; tone: 'info' | 'good' | 'warn' | 'bad'; action?: { label: string; command: string; args?: unknown[] } }
