#ifndef YI_COOP_NATIVE_H
#define YI_COOP_NATIVE_H
#include <stdbool.h>
struct SaveLoadInfo;
void YiCoopNativeFrame(void);
void YiCoopNativeReset(void);
void YiCoopNativeSave(struct SaveLoadInfo *sli);
void YiCoopNativeLoad(struct SaveLoadInfo *sli);
void YiCoopNativeLoaded(void);
#endif
