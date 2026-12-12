// SPDX-License-Identifier: MIT
#define _POSIX_C_SOURCE 200809L
#include <time.h>
#define main upload_checks
#include "test_rsx_upload.c"
#undef main

static double now(void) {
    struct timespec t;
    assert(!clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t));
    return t.tv_sec + t.tv_nsec*1e-9;
}

int main(void) {
    const float mul[4]={1,1,1,1}, add[4]={0};
    const rsxkit_vertex v[3]={0};
    static uint8_t tex[384][4];
    assert(rp_rsx_init());
    puts("persistent,textures,ns_per_draw,batches,hits");
    for(int stable=0;stable<=1;stable++) {
        for(unsigned count=1;count<=384;count=count==1?16:count==256?384:count*2) {
            if(!stable && count>128) break;
            rp_rsx_cache_reset();
            RpRsxProfile before,after;
            double start=0;
            for(unsigned f=0;f<=500;f++) {
                if(f==1) {rp_rsx_profile_snapshot(&before);start=now();}
                assert(rp_rsx_begin(0));
                for(unsigned i=0;i<2048;i++) {
                    unsigned k=(i*37)%count;
                    assert(rp_rsx_mesh(v,3,tex[k],1,1,0,0,0,0,0,mul,add,stable?k+1:0,0));
                }
                rp_rsx_end(1);
            }
            double ns=(now()-start)*1e9/(500*2048);
            rp_rsx_profile_snapshot(&after);
            assert(after.failed_draws==before.failed_draws);
            assert(after.uploaded_textures-before.uploaded_textures==(stable?0:500*count));
            printf("%d,%u,%.3f,%llu,%llu\n",stable,count,ns,
                (unsigned long long)(after.submitted_batches-before.submitted_batches),
                (unsigned long long)(after.reused_textures-before.reused_textures));
        }
    }
    rp_rsx_shutdown();
    return 0;
}
