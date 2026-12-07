#ifndef SIDEKICK_EMBED_H
#define SIDEKICK_EMBED_H
#include <stdlib.h>
#if defined(_WIN32)
#include <windows.h>
#if SDL_MAJOR_VERSION < 3
#include <SDL_syswm.h>
#endif
#endif
/* Reparent only after WGL initialization, and let SDL show its own child. */
static void sidekick_embed_ready(SDL_Window *window) {
#if defined(_WIN32)
  if (!getenv("SIDEKICK_EMBED")) return;
  HWND handle = NULL;
#if SDL_MAJOR_VERSION >= 3
  handle = (HWND)SDL_GetPointerProperty(SDL_GetWindowProperties(window), SDL_PROP_WINDOW_WIN32_HWND_POINTER, NULL);
#else
  SDL_SysWMinfo info; SDL_VERSION(&info.version);
  if (SDL_GetWindowWMInfo(window, &info) && info.subsystem == SDL_SYSWM_WINDOWS) handle=info.info.win.window;
#endif
  if (!handle) return;
  SetPropW(handle,L"SidekickReady",(HANDLE)1);
  Uint32 started=SDL_GetTicks();
  while (!GetParent(handle) && SDL_GetTicks()-started<10000) SDL_Delay(5);
  if (GetParent(handle)) SDL_ShowWindow(window);
#else
  (void)window;
#endif
}
#endif
