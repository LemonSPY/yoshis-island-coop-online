// Real backend: Python exposes a QWebChannel object named "splitsync" (sidekick/source/bridge.py).
import type { Api, AppState, Result, EventKind } from './api';
import { emit, on as subscribe } from './events';

declare const qt: { webChannelTransport: unknown } | undefined;

interface PyBridge {
  call(command: string, argsJson: string): Promise<string> | string;
  state(): Promise<string> | string;
  event: { connect(fn: (raw: string) => void): void };
}

function loadChannelScript(): Promise<void> {
  if (window.QWebChannel) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = 'qrc:///qtwebchannel/qwebchannel.js';
    script.onload = () => resolve();
    script.onerror = () => reject(new Error('QWebChannel script missing'));
    document.head.appendChild(script);
  });
}

function connect(): Promise<PyBridge> {
  return new Promise((resolve, reject) => {
    loadChannelScript().then(() => {
      if (typeof qt === 'undefined' || !window.QWebChannel) return reject(new Error('No Qt transport'));
      new window.QWebChannel(qt.webChannelTransport, (channel) => {
        const bridge = channel.objects.splitsync as PyBridge;
        bridge.event.connect((raw: string) => {
          const { kind, payload } = JSON.parse(raw) as { kind: EventKind; payload: unknown };
          emit(kind, payload);
        });
        resolve(bridge);
      });
    }, reject);
  });
}

export function createDesktopApi(): Api {
  const ready = connect();
  const parse = <T>(raw: string): Result<T> => JSON.parse(raw) as Result<T>;
  return {
    mode: 'desktop',
    async call<T>(command: string, args: unknown[] = []): Promise<Result<T>> {
      const bridge = await ready;
      return parse<T>(await bridge.call(command, JSON.stringify(args)));
    },
    async state(): Promise<AppState> {
      const bridge = await ready;
      return JSON.parse(await bridge.state()) as AppState;
    },
    on: subscribe,
  };
}
