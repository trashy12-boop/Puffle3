// SPDX-License-Identifier: MIT
#include <audio/audio.h>
#include "player.h"
#include <assert.h>
#include <stdio.h>

static float ring[16*512];
static u64 index_read;
static int running, starts, stops, mixes, notices, fail_start, fail_stop;
int audioInit(void) { return 0; }
int audioQuit(void) { return 0; }
int audioPortOpen(audioPortParam *params, u32 *port) {
    assert(params->channels==2 && params->blocks==16);
    *port=5;
    return 0;
}
int audioGetPortConfig(u32 port, audioPortConfig *cfg) {
    assert(port==5);
    cfg->readIndex=(uintptr_t)&index_read;
    cfg->audioDataStart=(uintptr_t)ring;
    cfg->portSize=sizeof ring;
    return 0;
}
int audioPortStart(u32 port) {
    assert(port==5 && !running);
    if (fail_start) return -1;
    starts++;
    running=1;
    return 0;
}
int audioPortStop(u32 port) {
    assert(port==5 && running);
    if (fail_stop) return -1;
    stops++;
    running=0;
    return 0;
}
int audioPortClose(u32 port) { assert(port==5 && !running); return 0; }
void rp_log_write(const unsigned char *s,size_t n) { assert(s && n); notices++; }
void rp_player_mix(void *player,float *out,size_t count) {
    assert(player && count==512 && running);
    mixes++;
    out[0]=.5f;
}
int main(void) {
    assert(!rp_audio_init());
    rp_audio_reset();
    rp_audio_pause(1);
    fail_start=1;
    rp_audio_pause(0);
    fail_start=0;
    rp_audio_pause(0);
    rp_audio_pause(0);
    assert(starts==1);
    index_read=2;
    rp_audio_pump(ring);
    assert(mixes==2 && notices==1 && ring[0]==.5f && ring[512]==.5f);
    fail_stop=1;
    rp_audio_reset();
    assert(running && ring[0]==.5f);
    fail_stop=0;
    rp_audio_reset();
    assert(!running && !ring[0] && !ring[512]);
    rp_audio_reset();
    rp_audio_shutdown();
    assert(stops==1);
    assert(!rp_audio_init());
    rp_audio_pause(0);
    rp_audio_shutdown();
    assert(starts==2 && stops==2);
    puts("Audio mock: initial reset, retries, pause, mix and shutdown passed");
}
