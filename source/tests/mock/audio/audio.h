// SPDX-License-Identifier: MIT
#ifndef PUFFLE_MOCK_AUDIO_H
#define PUFFLE_MOCK_AUDIO_H
#include <stdint.h>
typedef uint32_t u32;
typedef uint64_t u64;
enum { AUDIO_PORT_2CH = 2, AUDIO_BLOCK_16 = 16 };
typedef struct { u64 channels, blocks, attributes; float level; } audioPortParam;
typedef struct { uintptr_t readIndex, audioDataStart; u32 portSize; } audioPortConfig;
int audioInit(void);
int audioQuit(void);
int audioPortOpen(audioPortParam *, u32 *);
int audioGetPortConfig(u32, audioPortConfig *);
int audioPortStart(u32);
int audioPortStop(u32);
int audioPortClose(u32);
#endif
