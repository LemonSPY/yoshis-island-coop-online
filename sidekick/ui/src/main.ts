import './theme/tokens.css';
import { mount } from 'svelte';
import App from './App.svelte';

// Theme tokens come from themes/default.json (mirrored in tokens.css). Reduce motion sets a data attribute.
const app = mount(App, { target: document.getElementById('app')! });
export default app;
