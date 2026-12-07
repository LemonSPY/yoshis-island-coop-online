#ifndef SIDEKICK_CONTROL_H
#define SIDEKICK_CONTROL_H
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#endif
static int sidekick_control_volume(void) {
  const char *dir=getenv("SIDEKICK_SESSION_DIR");if(!dir)return -1;
  char path[2048];snprintf(path,sizeof(path),"%s/volume.txt",dir);
  FILE *f=fopen(path,"rb");if(!f)return -1;int value=-1;
  if(fscanf(f,"%d",&value)!=1)value=-1;fclose(f);
  return value>=0 && value<=100 ? value : -1;
}
/* A bounded local command inbox. No paths, memory writes or inputs accepted. */
static void sidekick_control_reply(const char *id,const char *result) {
  const char *dir=getenv("SIDEKICK_SESSION_DIR");if(!dir)return;
  char path[2048],temp[2048];snprintf(path,sizeof(path),"%s/control-result.json",dir);snprintf(temp,sizeof(temp),"%s/control-result.pending",dir);
  FILE *f=fopen(temp,"wb");if(!f)return;
  fprintf(f,"{\"id\":\"%s\",\"result\":\"%s\"}",id,result);fflush(f);fclose(f);
#ifdef _WIN32
  MoveFileExA(temp,path,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH);
#else
  rename(temp,path);
#endif
}
static int sidekick_control_take(char *id,char *action) {
  const char *dir=getenv("SIDEKICK_SESSION_DIR");if(!dir)return 0;
  char path[2048];snprintf(path,sizeof(path),"%s/control.txt",dir);
  FILE *f=fopen(path,"rb");if(!f)return 0;
  int ok=fscanf(f,"%32s %15s",id,action)==2;fclose(f);remove(path);
  if(!ok || strlen(id)!=32 || strspn(id,"0123456789abcdef")!=32)return 0;
  return !strcmp(action,"states") || !strcmp(action,"exit") || !strcmp(action,"lobby");
}
/* Nested save/lobby menus still service Exit and Return to lobby. The host
 * commits the named exit checkpoint during normal shutdown after this quit. */
static int sidekick_control_menu_tick(int lobby_inline) {
  char id[33],action[16];if(!sidekick_control_take(id,action))return 0;
  if(!strcmp(action,"states")){sidekick_control_reply(id,"close-menu-first");return 0;}
  if(lobby_inline && !strcmp(action,"lobby")){sidekick_control_reply(id,"online-open");return 1;}
  const char *dir=getenv("SIDEKICK_SESSION_DIR");char path[2048];snprintf(path,sizeof(path),"%s/exit-request.txt",dir);
  FILE *f=fopen(path,"wb");if(f){fprintf(f,"%s %s",id,action);fclose(f);}
  sidekick_control_reply(id,"closing");SDL_Event event;memset(&event,0,sizeof(event));
#if SDL_MAJOR_VERSION >= 3
  event.type=SDL_EVENT_QUIT;
#else
  event.type=SDL_QUIT;
#endif
  SDL_PushEvent(&event);
  return 0;
}
#endif
