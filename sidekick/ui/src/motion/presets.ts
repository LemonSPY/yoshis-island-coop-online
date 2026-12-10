// One place for every named motion preset (docs/gui.md §6). Import from here, not from the individual files.
export { T, reduced, staggerDelay, easeOut } from './timing';
export { pageIn, sheetIn, sheetOut, toastIn, toastOut, iconMorph } from './transitions';
export { press, hoverLift, artParallax, titleReveal, skeleton, autoHide, pulse, success } from './actions';
import { T, easeOut, reduced } from './timing';

/** progress: config for a Tween on the bar and MB counter. Duration is 0 under reduce motion. */
export const progress = {
  duration: () => (reduced() ? 0 : T.progress),
  easing: easeOut,
};
