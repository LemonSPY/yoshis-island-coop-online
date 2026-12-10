import type { Api } from './api';
import { createDemoApi } from './demo';
import { createDesktopApi } from './desktop';

// Desktop when the Qt transport exists, otherwise demo. `?demo` forces demo mode in a browser.
const forceDemo = new URLSearchParams(location.search).has('demo');
export const api: Api = (!forceDemo && typeof (window as any).qt !== 'undefined') ? createDesktopApi() : createDemoApi();
export { on } from './events';
