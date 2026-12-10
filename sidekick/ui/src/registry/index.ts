// Import the declarations so they register on load. Edit the declaration files, not the screens.
import './declarations';
export { action, getAction } from './actions';
export { place, resolve, INLINE_MAX } from './slots';
export type { ResolvedSlot } from './slots';
export { setting, CATEGORIES } from './settings';
export { page, navPages, getPage } from './pages';
export { actions, placements, settings, pages } from './store';
export type { ActionDef, SettingDef, PageDef, Tone } from './types';
