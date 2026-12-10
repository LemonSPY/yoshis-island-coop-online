/// <reference types="svelte" />
/// <reference types="vite/client" />
interface Window {
  qt?: { webChannelTransport: unknown };
  QWebChannel?: new (transport: unknown, cb: (channel: { objects: Record<string, any> }) => void) => unknown;
}
