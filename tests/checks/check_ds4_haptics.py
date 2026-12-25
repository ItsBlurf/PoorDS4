# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional DualShock 4 haptics: game audio -> hook -> supervisor -> motor values.

The hook, its gateway, the block length logic, the converter and the import
scan are the production code. The game is a model: its blocks end at a page
that cannot be read, so reading too far crashes the check. With --elf the hook
is the machine code of that payload instead of a host build of its source.
This shows what is computed, not that a game sends it or how it feels.
"""
import argparse, hashlib, json, os, re, struct, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from fixture_support import function
from import_scan_fixture import scanner_program

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--payload", type=Path, default=ROOT / "payload")
parser.add_argument("--elf", type=Path)
options = parser.parse_args()
payload = options.payload.resolve()
source = (payload / "wireless_ds4.c").read_text(encoding="utf-8-sig")
types = source[source.index("#define POORDS4_GAME_BRIDGE_MAGIC"):source.index("static pid_t g_game_bridge_direct_pid")]


def copied_code(path):
    """The range that is copied into a game, and where the two hooks are in it."""
    data = path.read_bytes()
    sections = struct.unpack_from("<Q", data, 40)[0]
    size, count = struct.unpack_from("<HH", data, 58)
    headers = [struct.unpack_from("<IIQQQQIIQQ", data, sections + i * size) for i in range(count)]
    symbols = {}
    for h in headers:
        if h[1] == 2:
            names = headers[h[6]][4]
            for at in range(h[4], h[4] + h[5], 24):
                name, _, _, _, value, _ = struct.unpack_from("<IBBHQQ", data, at)
                end = data.index(b"\0", names + name)
                symbols[data[names + name:end].decode()] = value
    entries = [symbols["game_audio2_set_attributes_stub"], symbols["game_audio2_get_state_stub"]]
    home = next(h for h in headers if h[1] == 1 and h[2] & 4 and h[3] <= entries[0] < h[3] + h[5])
    start, end = symbols["game_pad_read_state_stub"], symbols["game_pad_bridge_stub_end"]
    assert all(start <= entry < end for entry in entries)
    return data[home[4] + start - home[3]:home[4] + end - home[3]], [entry - start for entry in entries]


# The register of each hook's gateway, as the bridge is told to make it.
registers = re.search(r"args_in_rcx\[POORDS4_GAME_BRIDGE_API_COUNT\] = \{([^}]*)\};", source).group(1).split(",")
registers = [int(r) for r in registers] + [0] * 14


PROGRAM = r'''
#include <math.h>
#include <pthread.h>
#include <sched.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include "wireless_ds4.h"
#include "pad_types.h"
#include "haptic_tap_game.h"
#include "ds4_haptics.h"
''' + types + r'''
static __attribute__((always_inline)) inline int poords4_output_pointer_here(intptr_t v){(void)v;return 1;}
#define POORDS4_TAIL_CALL return
__attribute__((noinline)) int32_t
''' + function(source, "game_audio2_set_attributes_stub") + r'''
__attribute__((noinline)) int32_t
''' + function(source, "game_audio2_get_state_stub") + '\nstatic int\n' + function(source, "game_bridge_make_gateway") + r'''
#include "code.h"
#define CHECK(x) do{if(!(x)){fprintf(stderr,"%s line %d: %s\n",scenario,__LINE__,#x);return 1;}}while(0)
static const char *scenario="";
typedef int32_t (*Call)(uint64_t,uint64_t,uint64_t,uint64_t,uint64_t,uint64_t);
typedef struct {uint32_t id,reserved;uint64_t value,size;} Attribute;

/* What the bridge maps into a game: code, gateway, arguments. */
static uint8_t arena[1u<<18] __attribute__((aligned(4096)));
static GamePadBridgeTriggerArgs *args;
static PoorDS4HapticTap *tap;
static Call gateway,question;
static uint64_t got[6];
static _Atomic unsigned natives;
static __attribute__((noinline)) int32_t native(uint64_t a,uint64_t b,uint64_t c,uint64_t d,uint64_t e,uint64_t f){
    got[0]=a;got[1]=b;got[2]=c;got[3]=d;got[4]=e;got[5]=f;natives++;return -77;
}
/* The console's answer about a port. */
static uint32_t console_says[2];static int32_t console_result;static uint32_t *state_at;
static __attribute__((noinline)) int32_t native_state(uint64_t a,uint64_t b,uint64_t c,uint64_t d,uint64_t e,uint64_t f){
    got[0]=a;got[1]=b;got[2]=c;got[3]=d;got[4]=e;got[5]=f;natives++;
    if(state_at)memcpy(state_at,console_says,sizeof console_says);
    return console_result;
}
static int install(void){
    memset(arena,0,sizeof arena);natives=0;
    if(mprotect(arena,sizeof arena,PROT_READ|PROT_WRITE|PROT_EXEC))return 1;
    memcpy(arena,code,sizeof code);
    uint8_t *gate=arena+(1u<<17);
    args=(GamePadBridgeTriggerArgs*)(gate+4096);tap=&args->haptic;
    intptr_t entry=sizeof code>1?(intptr_t)arena+CODE_ENTRY:(intptr_t)game_audio2_set_attributes_stub;
    if(game_bridge_make_gateway(gate,(intptr_t)gate,(intptr_t)args,entry,REGISTER) || gate[0]!=0x4c || gate[2]!=0x15)return 1;
    entry=sizeof code>1?(intptr_t)arena+STATE_ENTRY:(intptr_t)game_audio2_get_state_stub;
    if(game_bridge_make_gateway(gate+16,(intptr_t)gate+16,(intptr_t)args,entry,STATE_REGISTER) || gate[16]!=0x4c || gate[18]!=0x15)return 1;
    args->input.magic=POORDS4_GAME_BRIDGE_MAGIC;args->magic=POORDS4_TRIGGER_ARGS_MAGIC;
    tap->magic=POORDS4_HAPTIC_MAGIC;tap->hooks=1;tap->fp_set_attributes=(intptr_t)native;
    tap->state_hooks=1;tap->fp_get_state=(intptr_t)native_state;
    gateway=(Call)(void*)gate;question=(Call)(void*)(gate+16);return 0;
}
/* A block that can only be read, right before a page that cannot be. */
static float *guarded(unsigned frames){
    size_t size=(frames*8u+4095u)&~4095u;
    uint8_t *p=mmap(0,size+4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    mprotect(p+size,4096,PROT_NONE);
    return (float*)(p+size-frames*8u);
}
static void lock_block(float *block){mprotect((void*)((uintptr_t)block&~4095ul),4096,PROT_READ);}
static int32_t play(uint32_t handle,const void *block){
    const void *pointer=block;Attribute a={0,0,(uint64_t)(uintptr_t)&pointer,8};
    return gateway(handle,(uint64_t)(uintptr_t)&a,1,4,5,6);
}

/* Everything the game passes reaches Sony's function, and its answer the game. */
static int passes_on(void){
    CHECK(!install());
    float *block=guarded(256);const void *pointer=block;Attribute a={0,0,(uint64_t)(uintptr_t)&pointer,8};
    CHECK(gateway(0x60002,(uint64_t)(uintptr_t)&a,1,UINT64_MAX,0x5555,0x6666)==-77);
    CHECK(natives==1 && got[0]==0x60002 && got[1]==(uint64_t)(uintptr_t)&a && got[2]==1 && got[3]==UINT64_MAX && got[4]==0x5555 && got[5]==0x6666);
    CHECK(tap->port[0].port==0x60002 && tap->port[0].blocks==1 && tap->port[0].block==(uint64_t)(uintptr_t)block);
    /* Other ports: speakers, the pad's own speaker, odd handles. */
    static const uint32_t others[]={0,2,0x30001,0x50000,0x70000,0x160002,0x80060002};
    for(unsigned i=0;i<sizeof others/4;i++)CHECK(play(others[i],block)==-77);
    CHECK(natives==8 && tap->port[0].blocks==1 && !tap->port[1].port);
    /* Lists that are not a block of sound. */
    const void *odd=(const char*)block+2,*none=0;
    Attribute list[3]={{3,0,(uint64_t)(uintptr_t)&pointer,8},{0,0,(uint64_t)(uintptr_t)&pointer,4},{0,0,0,8}};
    gateway(0x60002,(uint64_t)(uintptr_t)list,3,0,0,0);
    list[0]=(Attribute){0,0,(uint64_t)(uintptr_t)&odd,8};list[1]=(Attribute){0,0,(uint64_t)(uintptr_t)&none,8};
    gateway(0x60002,(uint64_t)(uintptr_t)list,2,0,0,0);
    gateway(0x60002,0,1,0,0,0);gateway(0x60002,(uint64_t)(uintptr_t)&a,17,0,0,0);
    gateway(0x60002,UINT64_C(0xffff800000001000),1,0,0,0);gateway(0x60002,(uint64_t)(uintptr_t)&a,0,0,0,0);
    CHECK(natives==14 && tap->port[0].blocks==1);
    list[0]=(Attribute){7,0,16,8};list[1]=a;gateway(0x60002,(uint64_t)(uintptr_t)list,2,0,0,0);
    CHECK(natives==15 && tap->port[0].blocks==2 && !tap->port[0].head);
    /* A fifth port finds no place and is only passed on. */
    for(uint32_t i=3;i<8;i++)CHECK(play(0x60000+i,block)==-77);
    CHECK(tap->port[3].port==0x60005 && natives==20);
    for(unsigned i=0;i<4;i++)CHECK(tap->port[i].blocks==(i?1u:2u));
    /* Arguments that are not ours: never jump to an unknown address. */
    tap->magic=0;CHECK((uint32_t)play(0x60002,block)==0x80268001u && natives==20);
    tap->magic=POORDS4_HAPTIC_MAGIC;tap->fp_set_attributes=0;CHECK((uint32_t)play(0x60002,block)==0x80268001u);
    return 0;
}
/* The game asks whether its pad has haptics. */
static uint32_t output(uint32_t out,uint32_t channels){return out|channels<<16;}
static int answers(void){
    CHECK(!install());
    /* The last 8 bytes before a page that cannot be used: no more is touched. */
    uint32_t *edge=(uint32_t*)((uint8_t*)guarded(512)+4096-8);
    state_at=edge;console_result=0;
    #define ASK(port,out,channels,volume) (console_says[0]=output(out,channels),console_says[1]=(uint16_t)(volume)|0x50000u,\
        question(port,(uint64_t)(uintptr_t)edge,3,4,5,6))
    /* Until the supervisor says so, the console's answer stands. */
    CHECK(ASK(0x60002,0,2,-1)==0 && edge[0]==output(0,2) && edge[1]==0x5ffff);
    CHECK(natives==1 && got[0]==0x60002 && got[1]==(uint64_t)(uintptr_t)edge && got[2]==3 && got[3]==4 && got[4]==5 && got[5]==6);
    CHECK(tap->asked==1 && !tap->changed && tap->said[0]==output(0,2) && tap->said[1]==0x5ffff && !tap->said_result);
    tap->connect=1;
    /* A port that nothing is on becomes the controller's, with sound. */
    static const struct {uint32_t out,channels;int volume;uint32_t now_out,now_channels;int now_volume;} change[]={
        {0,2,-1,4,2,-1},{0,2,127,4,2,127},{0,0,0,4,2,127},{1,2,127,4,2,127},{0x40,2,100,4,2,100},{4,0,127,4,2,127},{4,2,0,4,2,127},{0x44,1,0,0x44,1,127}};
    for(unsigned i=0;i<sizeof change/sizeof change[0];i++){
        CHECK(ASK(0x60002,change[i].out,change[i].channels,change[i].volume)==0);
        CHECK(edge[0]==output(change[i].now_out,change[i].now_channels) && edge[1]==((uint16_t)change[i].now_volume|0x50000u));
        CHECK(tap->changed==i+1 && tap->said[0]==console_says[0] && tap->said[1]==console_says[1]);
    }
    /* A DualSense's own answer is left as it is, whatever it says. */
    CHECK(ASK(0x60002,4,2,127)==0 && edge[0]==output(4,2) && tap->changed==8);
    CHECK(ASK(0x60005,0x44,1,-1)==0 && edge[0]==output(0x44,1) && edge[1]==0x5ffff && tap->changed==8 && tap->asked==11);
    /* Other ports: speakers, the pad's own speaker. */
    static const uint32_t others[]={0,2,0x20001,0x30001,0x40001,0x50000,0x70000,0x160002,0x1000006};
    for(unsigned i=0;i<sizeof others/4;i++)CHECK(ASK(others[i],0,2,0)==0 && edge[0]==output(0,2) && edge[1]==0x50000);
    CHECK(tap->asked==11 && tap->changed==8);
    /* An error stays one, and nothing is written. */
    console_result=(int32_t)0x80260503;
    CHECK((uint32_t)ASK(0x60002,0,2,0)==0x80260503u && edge[0]==output(0,2) && edge[1]==0x50000 && tap->changed==8 && tap->said_result==console_result);
    CHECK((uint32_t)question(0x60002,0,0,0,0,0)==0x80260503u && tap->changed==8);
    /* Nor through a pointer that cannot be one. */
    console_result=0;state_at=0;
    CHECK(!question(0x60002,0,0,0,0,0) && !question(0x60002,0xfff0,0,0,0,0) && !question(0x60002,UINT64_C(0xffff800000001000),0,0,0,0) &&
          !question(0x60002,(uint64_t)(uintptr_t)edge+2,0,0,0,0) && tap->changed==8 && edge[1]==0x50000);
    /* And it can be taken back. */
    state_at=edge;tap->connect=0;CHECK(ASK(0x60002,0,2,-1)==0 && edge[0]==output(0,2) && tap->changed==8);
    /* The sound and the question do not mix, and never a jump to an unknown address. */
    float *block=guarded(256);unsigned before=natives;
    CHECK(play(0x60002,block)==-77 && tap->port[0].blocks==1 && natives==before+1);
    tap->fp_get_state=0;CHECK((uint32_t)ASK(0x60002,0,2,0)==0x80268001u && natives==before+1);
    tap->fp_get_state=(intptr_t)native_state;tap->magic=0;CHECK((uint32_t)ASK(0x60002,0,2,0)==0x80268001u && natives==before+1);
    return 0;
}
/* Nothing is read before the supervisor says how much, and never more. */
static int reads_only_that(void){
    CHECK(!install());
    uint8_t *closed=mmap(0,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    CHECK(play(0x60002,closed)==-77 && tap->port[0].blocks==1 && !tap->port[0].head);
    static const uint32_t wrong[]={1,255,257,2049,2304,4096,UINT32_MAX};
    for(unsigned i=0;i<sizeof wrong/4;i++){tap->port[0].frames=wrong[i];play(0x60002,closed);}
    CHECK(tap->port[0].blocks==8 && !tap->port[0].head);
    uint32_t head=0;
    for(uint32_t frames=256;frames<=2048;frames+=256){
        float *block=guarded(frames);
        for(unsigned i=0;i<frames*2;i++)block[i]=0;
        block[frames*2-1]=1;lock_block(block);          /* the very last sample counts */
        tap->port[0].frames=frames;CHECK(play(0x60002,block)==-77);head+=frames/256;
        CHECK(tap->port[0].head==head && tap->port[0].ring[(head-1)%32].high[1]>32000 && !tap->port[0].ring[(head-1)%32].high[0]);
        CHECK(frames==256 || tap->port[0].ring[(head-2)%32].high[1]<1000);     /* the filter rings a little */
    }
    CHECK(!tap->port[0].odd);return 0;
}
/* The integer figures against the same filter in floating point. */
static int measures(void){
    static const struct {double hz,left,right;} tone[]={{30,1,.5},{60,.3,.3},{160,.9,.1},{400,.05,1},{1000,.6,.6},{3000,.2,.8}};
    float *block=guarded(256);
    for(unsigned t=0;t<sizeof tone/sizeof tone[0];t++){
        CHECK(!install());tap->port[0].port=0x60002;tap->port[0].frames=256;
        double split[2]={0,0};
        for(unsigned n=0;n<40;n++){
            double low[2]={0,0},high[2]={0,0};
            for(unsigned i=0;i<256;i++)for(unsigned s=0;s<2;s++){
                double v=sin(2*M_PI*tone[t].hz*(n*256+i)/48000)*(s?tone[t].right:tone[t].left);
                block[i*2+s]=(float)v;split[s]+=(v-split[s])*(1-exp(-2*M_PI*160/48000));
                low[s]=fmax(low[s],fabs(split[s]));high[s]=fmax(high[s],fabs(v-split[s]));
            }
            play(0x60002,block);
            for(unsigned s=0;s<2;s++){
                CHECK(fabs(tap->port[0].ring[n%32].low[s]/32768.-low[s])<.001);
                CHECK(fabs(tap->port[0].ring[n%32].high[s]/32768.-high[s])<.001);
            }
        }
        CHECK(tap->port[0].head==40 && !tap->port[0].odd);
    }
    uint32_t odd=0;float f;uint32_t b;
    #define SAMPLE(v) (f=(v),memcpy(&b,&f,4),poords4_haptic_sample(b,&odd))
    CHECK(SAMPLE(0.f)==0 && SAMPLE(-0.f)==0 && SAMPLE(1.f)==32767 && SAMPLE(-1.f)==-32767 && SAMPLE(.5f)==16384 && SAMPLE(-.25f)==-8192);
    CHECK(SAMPLE(1.f/32768)==1 && SAMPLE(1e-9f)==0 && SAMPLE(1e-40f)==0 && SAMPLE(2.5f)==32767 && SAMPLE(-7.99f)==-32767 && !odd);
    static const float bad[]={8.f,-1e10f,INFINITY,-INFINITY,NAN};
    for(unsigned i=0;i<5;i++){odd=0;CHECK(SAMPLE(bad[i])==0 && odd);}
    /* What is no audio counts as silence, and leaves nothing behind. */
    CHECK(!install());tap->port[0].port=0x60002;tap->port[0].frames=256;
    for(unsigned i=0;i<512;i++)block[i]=1;
    block[300]=NAN;play(0x60002,block);
    CHECK(tap->port[0].odd==1 && tap->port[0].head==1 && !tap->port[0].split[0] && !tap->port[0].split[1]);
    CHECK(!tap->port[0].ring[0].low[0] && !tap->port[0].ring[0].high[0] && !tap->port[0].ring[0].low[1] && !tap->port[0].ring[0].high[1]);
    return 0;
}
/* Audio threads that open their ports at the same moment. */
enum {ROUNDS=3000};
static _Atomic int arrived[ROUNDS];
static PoorDS4HapticTap opened[ROUNDS];
static float *shared;
static void *audio_thread(void *n){
    for(int round=0;round<ROUNDS;round++){
        arrived[round]++;
        for(int spins=0;arrived[round]<4;)if(++spins>200)sched_yield();
        const void *block=shared;Attribute a={0,0,(uint64_t)(uintptr_t)&block,8};
        poords4_haptic_call(&opened[round],0x60000u+(uint32_t)(uintptr_t)n,(uint64_t)(uintptr_t)&a,1);
    }
    return 0;
}
static int threads(void){
    shared=guarded(256);
    pthread_t t[4];
    for(uintptr_t i=0;i<4;i++)pthread_create(&t[i],0,audio_thread,(void*)(i+1));
    for(int i=0;i<4;i++)pthread_join(t[i],0);
    for(int round=0;round<ROUNDS;round++){
        unsigned found=0;
        for(int i=0;i<4;i++){CHECK(opened[round].port[i].blocks==1);found|=1u<<(opened[round].port[i].port&7);}
        CHECK(found==0x1e);
    }
    return 0;
}

/* ---- a game and the supervisor, in virtual time ---- */
typedef float (*Signal)(double seconds,unsigned side);
typedef struct {
    unsigned frames;                    /* the true length */
    int (*sends)(unsigned long block);  /* 0: the game skips this one */
    Signal signal;
    int neighbour;                      /* memory after a block can be read */
    unsigned poll_us,percent;           /* time between two looks */
    unsigned long block;double next_ms,now_ms,look_ms;float *buffer[4];
    HapPort port;unsigned most,told,refused;unsigned random;
} World;
static World w;
static void world(unsigned frames,Signal signal){
    install();memset(&w,0,sizeof w);w.frames=frames;w.signal=signal;w.poll_us=8500;w.percent=100;w.random=1;w.now_ms=w.look_ms=w.next_ms=5000;
    for(int i=0;i<4;i++)w.buffer[i]=guarded(frames);
}
static int copy(uint64_t from,void *to,size_t size){    /* wireless_ds4_haptic_copy */
    for(int i=0;i<4;i++){
        uint64_t start=(uint64_t)(uintptr_t)w.buffer[i],end=start+w.frames*8u;
        if(from<start || from>=end)continue;
        size_t have=(size_t)(end-from);
        if(size>have && !w.neighbour)return -1;
        memset(to,0,size);memcpy(to,(void*)(uintptr_t)from,size<have?size:have);return 0;
    }
    return -1;
}
static void look(void){                                 /* as ds4_rumble_haptics */
    static uint32_t samples[4096];
    uint64_t now=(uint64_t)w.now_ms;PoorDS4HapticPort *port=&tap->port[0];
    if(!port->port)return;
    uint32_t need=hap_length(&w.port,port,now);
    if(need){int r=copy(port->block,samples,need*8u);w.refused+=r!=0;hap_proof(&w.port,r?0:samples);}
    if(w.port.frames!=port->frames && (!w.neighbour || w.port.frames<=w.frames)){port->frames=w.port.frames;w.told++;}
    if(w.port.frames>w.most)w.most=w.port.frames;
    hap_convert(&w.port,port,now,w.percent);
}
static int peak[2],least[2];
static void run_ms(double ms){
    double end=w.now_ms+ms;peak[0]=peak[1]=0;least[0]=least[1]=255;
    while(w.now_ms<end){
        if(w.next_ms<=w.look_ms){
            w.now_ms=w.next_ms;w.next_ms+=w.frames/48.;
            unsigned long n=w.block++;
            if(w.sends && !w.sends(n))continue;
            float *b=w.buffer[n%4];
            for(unsigned i=0;i<w.frames;i++)for(unsigned s=0;s<2;s++)b[i*2+s]=w.signal((n*w.frames+i)/48000.,s);
            play(0x60002,b);
        } else {
            w.now_ms=w.look_ms;w.random=w.random*1103515245u+12345u;
            w.look_ms+=w.poll_us/1000.+(w.random>>16)%1500/1000.;
            look();
            for(int m=0;m<2;m++){if(w.port.values[m]>peak[m])peak[m]=w.port.values[m];if(w.port.values[m]<least[m])least[m]=w.port.values[m];}
        }
    }
}
static double level=1,hz=50;static unsigned sides=3;static double phase,from=0,until=1e9;
static float tone(double t,unsigned s){return t<from||t>=until||!(sides&(1u<<s))?0:(float)(level*sin(2*M_PI*hz*t+(s?phase:0)));}
static float broken(double t,unsigned s){(void)t;(void)s;uint32_t v=0x7f123456;float f;memcpy(&f,&v,4);return f;}
static float samples16(double t,unsigned s){(void)s;int16_t p[2]={(int16_t)(30000*sin(300*t)),(int16_t)(30000*cos(300*t))};float f;memcpy(&f,p,4);return f;}

/* The true length is found, by steps that are each proved first. */
static int lengths(void){
    for(unsigned frames=256;frames<=2048;frames+=256){
        world(frames,tone);run_ms(400);CHECK(w.port.frames==256);        /* soon, and always safe */
        run_ms(3200);CHECK(w.port.frames==frames && tap->port[0].frames==frames && w.most==frames && !w.refused);
        run_ms(20000);CHECK(w.port.frames==frames && w.most==frames && w.told==(frames==256?1u:2u) && !w.port.given_up);
    }
    return 0;
}
static int every_second(unsigned long n){return n%2==0;}
static int one_in_four(unsigned long n){return n%4==0;}
static int with_pauses(unsigned long n){return n%100<50;}
static int two_in_three(unsigned long n){return n%3!=2;}
static int slow_once(unsigned long n){return n<188 || n>=188+356 || n%2==0;}     /* for 1.9 s: one window at most */
static int at_random(unsigned long n){return (n*2654435761u>>13)%3==0;}
/* A game that does not send all the time looks as if its blocks were longer.
 * The copy from outside then ends the matter: the block before a closed page. */
static int gaps(void){
    int (*pattern[])(unsigned long)={every_second,one_in_four,with_pauses,at_random};
    for(unsigned p=0;p<4;p++)for(unsigned frames=256;frames<=1024;frames*=2){
        world(frames,tone);w.sends=pattern[p];run_ms(12000);
        CHECK(w.most<=frames);                          /* and nothing crashed */
    }
    /* Pauses alone are never taken for longer blocks, even where it could be read. */
    world(256,tone);w.sends=with_pauses;w.neighbour=1;run_ms(20000);CHECK(w.most==256);
    /* Nor is a rate that fits no length, or one that did not last. */
    world(256,tone);w.sends=two_in_three;w.neighbour=1;run_ms(9000);CHECK(w.most==256);
    for(int start=0;start<10;start++){
        world(256,tone);w.sends=slow_once;w.neighbour=1;w.next_ms+=start*100;run_ms(9000);CHECK(w.most==256);
    }
    /* Four good copies in a row, no less. */
    static const uint32_t silent[512];static uint32_t loud[512];loud[511]=0x7f800000;
    HapPort p={.wanted=256};
    for(int i=0;i<3;i++)hap_proof(&p,silent);
    CHECK(!p.frames);hap_proof(&p,0);for(int i=0;i<3;i++)hap_proof(&p,silent);
    CHECK(!p.frames);hap_proof(&p,loud);for(int i=0;i<3;i++)hap_proof(&p,silent);
    CHECK(!p.frames && p.bad==2);hap_proof(&p,silent);CHECK(p.frames==256);
    return 0;
}
static unsigned long faster_from;
static int halves(unsigned long n){return n>=faster_from || n%2==0;}
/* A wrong length is taken back as soon as blocks come faster. */
static int taken_back(void){
    world(256,tone);w.sends=halves;w.neighbour=1;faster_from=1000;     /* 5.3 s */
    run_ms(5200);CHECK(w.port.frames==512);
    run_ms(500);CHECK(w.port.frames==256);
    run_ms(9000);CHECK(w.port.frames==256);return 0;
}
static int not_audio(void){
    world(256,broken);run_ms(3000);CHECK(!w.port.frames && !w.most && w.port.given_up && !w.port.values[0]);
    /* 16-bit samples, first while they are silent. */
    world(256,samples16);w.signal=tone;level=0;run_ms(500);level=1;CHECK(w.port.frames==256);
    w.signal=samples16;run_ms(1000);CHECK(!w.port.frames && w.port.given_up && !w.port.values[0] && !w.port.values[1]);
    run_ms(3000);CHECK(!w.port.frames && !tap->port[0].frames);
    /* One stray block does not end it. */
    world(256,tone);run_ms(500);w.signal=broken;run_ms(10);w.signal=tone;run_ms(500);CHECK(w.port.frames==256 && w.port.values[0]);
    return 0;
}

/* A tone from rest: the most of its first 0.3 s, and what is left after 2.3 s. */
static int first[2],later[2],wobble;
static void effect(unsigned percent){
    from=1e9;world(256,tone);w.percent=percent;run_ms(400);from=w.block*w.frames/48000.+.01;
    run_ms(300);first[0]=peak[0];first[1]=peak[1];
    run_ms(2000);run_ms(300);later[0]=least[0];later[1]=least[1];
    wobble=peak[0]-least[0]>peak[1]-least[1]?peak[0]-least[0]:peak[1]-least[1];from=0;
}
static int feel(void){
    hz=50;level=.8;effect(100);int low_first=first[0],low_later=later[0];
    CHECK(first[0]>200 && later[0]>65 && later[0]<90 && first[1]<first[0] && later[1]<later[0]);
    hz=600;effect(100);CHECK(first[1]>200 && later[1]>65 && later[1]<90 && first[0]<first[1] && later[0]<later[1]);
    /* High or low, the same level gives the same value. */
    CHECK(abs(first[1]-low_first)<15 && abs(later[1]-low_later)<=3);
    /* Quiet: below the gate nothing moves. */
    hz=50;level=.07;effect(100);CHECK(!first[0] && !first[1] && !later[0]);
    level=.05;effect(100);CHECK(!first[0] && w.port.strongest>1500 && w.port.strongest<1700 && w.port.recent==w.port.strongest);
    /* Stronger audio, stronger motors. */
    int before[2]={0,0};
    for(int i=2;i<=10;i++){level=i/10.;effect(100);CHECK((first[0]>before[0] || first[0]==255) && later[0]>before[1]);before[0]=first[0];before[1]=later[0];}
    CHECK(before[0]>=250 && before[1]>80 && before[1]<100);
    /* The setting: a hit is weaker with each lower number. What lasts is not
     * even there at 5 when it is of middle strength, and nothing is at 0. */
    static const unsigned setting[]={100,75,50,35,25,15,10,5,0};
    for(int i=3;i<=10;i++)for(int s=1;s<=3;s++){
        int m=s==2,last[2]={256,256};level=i/10.;sides=(unsigned)s;hz=50;
        for(unsigned k=0;k<9;k++){
            effect(setting[k]);
            CHECK((first[m]<last[0] || (first[m]==255 && last[0]==255)) && later[m]<=last[1] && (later[m]<last[1] || !later[m]));
            CHECK((first[m]>0)==(setting[k]>0) && later[m]<=first[m]);
            if(setting[k]==25)CHECK(first[m]<=HAP_START+(25+13)*230/100 && later[m]>HAP_START && later[m]<50);
            if(setting[k]==5)CHECK(first[m]<=HAP_START+(5+5)*230/100+1 && (i>4 || !later[m]));
            last[0]=first[m];last[1]=later[m];
        }
    }
    sides=3;hz=50;
    /* One motor by itself, level by level. */
    for(int32_t want=2000;want<=65000;want+=1000){
        HapMotor m={0};int now=hap_motor(&m,(uint32_t)want,100),most=now;
        int32_t speed=m.speed,top=want+(want>HAP_PUSH?HAP_PUSH:want);
        CHECK(now<=hap_value(top>65535?65535u:(uint32_t)top) && now>=hap_value((uint32_t)want*98/100) && speed>0);
        for(int k=1;k<14;k++){now=hap_motor(&m,(uint32_t)want,100);if(now>most)most=now;}
        CHECK(m.speed>want/2 && most<=hap_value(top>65535?65535u:(uint32_t)top));
        for(int k=0;k<1500;k++)now=hap_motor(&m,(uint32_t)want,100);
        CHECK(abs(now-hap_value((uint32_t)want*HAP_KEPT/100))<=1 && abs(m.lasting-want)<=80);
        /* It is used to that now. Half of it is not less than its part, twice as much is a hit. */
        int half=hap_motor(&m,(uint32_t)want/2,100);CHECK(half<now && (half>0 || want<6000) && hap_motor(&m,0,100)==0 && !m.on);
        if(want<=30000){for(int k=0;k<1500;k++)hap_motor(&m,(uint32_t)want,100);CHECK(hap_motor(&m,2u*(uint32_t)want,100)>=hap_value((uint32_t)want*12/10));}
    }
    /* It does not go on and off all the time at the least level. */
    HapMotor m={0};
    CHECK(!hap_motor(&m,HAP_LEAST-1,100) && !m.on);m=(HapMotor){0};
    CHECK(hap_motor(&m,HAP_LEAST+15,100) && m.on && hap_motor(&m,HAP_LEAST_ON+20,100) && m.on && !hap_motor(&m,HAP_LEAST_ON-20,100) && !m.on && !hap_motor(&m,HAP_LEAST-20,100));
    /* A high tone on both sides, of which the left one lasts longer: it does
     * not jump to the large motor. After a rest the left one alone does. */
    hz=600;level=.6;sides=3;world(256,tone);run_ms(600);run_ms(100);
    int deep=peak[0],before_small=least[1];CHECK(before_small>deep);
    sides=1;run_ms(300);CHECK(peak[0]<=deep+2 && least[1]);
    level=0;run_ms(1500);CHECK(!w.port.values[0] && !w.port.values[1] && !w.port.both);
    level=.6;run_ms(100);CHECK(peak[0]>before_small && !peak[1]);sides=3;hz=50;
    /* The game's ordinary vibration: GTA VI asks for 50 to 60 when a gear is changed. */
    CHECK(!hap_plain(0,100) && !hap_plain(255,0) && hap_plain(255,100)==255 && hap_plain(1,100)>=HAP_START);
    for(int v=2;v<=255;v++)CHECK(hap_plain((uint8_t)v,100)>=hap_plain((uint8_t)(v-1),100) && hap_plain((uint8_t)v,25)<=83 && hap_plain((uint8_t)v,5)>=HAP_START);
    CHECK(hap_plain(57,25)>45 && hap_plain(57,25)<58 && hap_plain(57,100)>120 && hap_plain(128,50)==hap_plain(255,50));
    /* The classes of the log. */
    CHECK(hap_class(HAP_GATE)==1 && hap_class(HAP_GATE+1)==2);
    static const unsigned border[]={0,2,4,8,10,19,21,39,41,69,71,100};
    for(unsigned i=0;i<12;i++)CHECK(hap_class(border[i]*32767u/100u+(i&1?0:1))==i/2);
    level=.3;world(256,tone);run_ms(1000);CHECK(w.port.levels[3]>150 && !w.port.levels[4] && !w.port.levels[5]);
    uint32_t n=w.port.levels[0]+w.port.levels[3];
    CHECK(w.port.band_sum[0]/n>.25*32767 && w.port.band_sum[0]/n<.3*32767 && w.port.band_sum[1]<w.port.band_sum[0] && w.port.band_sum[1]);
    CHECK(w.port.value_sum[0]/n>HAP_START && w.port.value_sum[0]/n<150);
    /* A slow wave is one effect, not a new value every few ms. */
    level=.6;for(hz=35;hz<300;hz*=1.4){effect(100);CHECK(wobble<12);}
    hz=50;
    /* The two sides in opposite phase are as strong as in the same. */
    level=.8;phase=M_PI;effect(100);CHECK(abs(first[0]-low_first)<=3 && abs(later[0]-low_later)<=2);phase=0;
    /* One side alone: that side's motor alone. */
    sides=1;effect(100);CHECK(first[0]>200 && later[0]>65 && !first[1] && !later[1]);
    sides=2;effect(100);CHECK(first[1]>200 && later[1]>65 && !first[0] && !later[0]);
    sides=3;return 0;
}
/* A knock of 5 ms, at any place in a block and between two looks. */
static int hits(void){
    static const unsigned length[]={256,512,1024,2048};
    level=1;hz=200;
    for(unsigned l=0;l<4;l++)for(int at=0;at<40;at++){
        world(length[l],tone);from=4.03+at*.0021;until=from+.005;
        run_ms(4000);CHECK(!peak[0] && !peak[1]);
        double t=w.now_ms,first=0,last=0;
        while(w.now_ms<t+700){run_ms(4);if(w.port.values[0] || w.port.values[1]){if(!first)first=w.now_ms;last=w.now_ms;}}
        /* Before it is over in the audio, or one look later; it can be felt; and it ends. */
        double heard=5000+from*1000;
        CHECK(first && first<heard+30 && last-first>=40 && last<heard+120);
    }
    from=0;until=1e9;return 0;
}
/* The game stops sending, or is suspended in the middle of an effect. */
static int limit;static int stops_at(unsigned long n){return (int)n<limit;}
static int stops(void){
    static const unsigned length[]={256,512,1024,2048};
    level=1;hz=50;
    for(unsigned l=0;l<4;l++){
        world(length[l],tone);w.sends=stops_at;limit=(int)(4000*48/length[l]);
        run_ms(4000);CHECK(w.port.values[0]>75);
        run_ms(140);CHECK(!w.port.values[0] && !w.port.values[1] && !w.port.motor[0].speed && !w.port.motor[1].speed && !w.port.motor[0].lasting);
        for(int i=0;i<HAP_HOLD*HAP_PEAKS;i++)CHECK(!w.port.peak[i/HAP_PEAKS][i%HAP_PEAKS]);
        run_ms(1000);CHECK(!peak[0] && !peak[1]);
        limit=1<<30;run_ms(150);CHECK(w.port.values[0]>190);     /* and goes on */
    }
    /* The supervisor was held up: it goes on with what is new. */
    world(256,tone);run_ms(1000);w.look_ms+=2000;run_ms(2100);CHECK(w.port.values[0]>75);
    /* A count that went back is no reason to go round the ring for minutes. */
    w.port.head=tap->port[0].head+5;run_ms(300);CHECK(w.port.values[0]>75);
    /* A new session finds the length that the last one set. */
    w.port=(HapPort){0};run_ms(200);CHECK(w.port.frames==256 && w.port.values[0]>170);
    return 0;
}
/* What motors would make of it: values are written 16 ms apart at least, and
 * the speed follows with that lag. Nobody has measured a DualShock 4's motors.
 * The value 25 was felt with one, so they turn from 10, 18 or 25 on here, need
 * 40 to 110 ms, and in one half of them the speed grows less at the top. */
#define MOTORS 18
static double speeds[MOTORS][2],most[MOTORS],mean[MOTORS],on_time;
static void motors_play(double ms){
    static const double from_value[]={10,18,25},lag[]={40,70,110};
    static int now_at[2];static double wrote;double start=w.now_ms;
    memset(most,0,sizeof most);memset(mean,0,sizeof mean);on_time=0;
    if(wrote>w.now_ms || w.now_ms-wrote>1000){wrote=0;now_at[0]=now_at[1]=0;memset(speeds,0,sizeof speeds);}
    for(int t=0;t<ms;t++){
        if(w.now_ms<start+t)run_ms(start+t-w.now_ms);       /* it goes on by whole events */
        int step=0,*v=w.port.values;double now=start+t;
        for(int m=0;m<2;m++)step|=!v[m]!=!now_at[m] || abs(v[m]-now_at[m])>=12;
        if((step && now-wrote>=16) || now-wrote>=200){wrote=now;now_at[0]=v[0];now_at[1]=v[1];}
        on_time+=(now_at[0] || now_at[1])/ms;
        for(int k=0;k<MOTORS;k++){
            for(int m=0;m<2;m++){
                double u=(now_at[m]-from_value[k%3])/(255-from_value[k%3]);if(u<0)u=0;
                if(k>=9)u=1.35*u/(1+.35*u);
                speeds[k][m]+=(u-speeds[k][m])/lag[k/3%3];
            }
            double both=hypot(speeds[k][0],speeds[k][1]);
            if(both>most[k])most[k]=both;
            mean[k]+=both/ms;
        }
    }
}
/* Hits of 8 to 150 ms, low and high, on one side and on both: twice as strong
 * in the audio makes the motors about twice as fast, and they are alike. */
static int proportion(void){
    static const double tones[]={50,160,400},length[]={8,40,150},loud[]={.2,.3,.45,.65,1};
    double x[135],y[MOTORS][135];int n=0;
    for(int h=0;h<3;h++)for(int l=0;l<3;l++)for(int s=1;s<=3;s++)for(int a=0;a<5;a++){
        hz=tones[h];sides=(unsigned)s;level=loud[a];from=1e9;world(256,tone);w.percent=50;
        run_ms(400);from=w.block*w.frames/48000.+.01;until=from+length[l]/1000;
        memset(speeds,0,sizeof speeds);motors_play(length[l]+300);from=0;until=1e9;
        x[n]=log10(level);for(int k=0;k<MOTORS;k++)y[k][n]=log10(most[k]>1e-4?most[k]:1e-4);
        n++;
    }
    for(int k=0;k<MOTORS;k++){
        double mx=0,my=0,xy=0,xx=0,off=0;
        for(int i=0;i<n;i++){mx+=x[i]/n;my+=y[k][i]/n;}
        for(int i=0;i<n;i++){xy+=(x[i]-mx)*(y[k][i]-my);xx+=(x[i]-mx)*(x[i]-mx);off+=pow(y[k][i]-my-(x[i]-mx),2);}
        off=20*sqrt(off/n);
        if(getenv("SHOW"))fprintf(stderr,"motor %d: power %.2f, %.1f dB apart\n",k,xy/xx,off);
        if(!(xy/xx>.6 && xy/xx<1.6 && off<5.)){fprintf(stderr,"motor %d: power %.2f, %.1f dB apart\n",k,xy/xx,off);return 1;}
    }
    return 0;
}
/* At the wheel in GTA VI: how often the audio was how strong, from a console's
 * log. A level lasts 0.2 s here, on average. */
static float road(double t,unsigned s){
    static const double share[]={6.8,20.2,25.5,25.5,10.4,11.6},upto[]={0,.03,.09,.2,.4,.7,1};
    (void)s;uint32_t slot=(uint32_t)(t*5),r=slot*2654435761u;r^=r>>15;r*=2246822519u;r^=r>>13;
    double at=(r%10000)/100.;int k=0;while(k<5 && at>=share[k])at-=share[k++];
    double loud=upto[k]+(upto[k+1]-upto[k])*at/share[k];
    return (float)(loud*(sin(2*M_PI*90*t)*.6+sin(2*M_PI*310*t)*.4));
}
static int wheel(void){
    double back[MOTORS],on25=0;
    static const unsigned setting[]={25,5};
    for(int i=0;i<2;i++){
        world(256,road);w.percent=setting[i];run_ms(2000);memset(speeds,0,sizeof speeds);motors_play(20000);
        double on=on_time;memcpy(back,mean,sizeof back);
        hz=60;level=.9;sides=3;from=1e9;world(256,tone);w.percent=setting[i];run_ms(400);from=w.block*w.frames/48000.+.01;until=from+.08;
        memset(speeds,0,sizeof speeds);motors_play(400);from=0;until=1e9;
        if(getenv("SHOW"))for(int k=0;k<MOTORS;k++)fprintf(stderr,"strength %u motor %d: motors on %.0f%%, road %.3f, hit %.3f, %.1f times\n",setting[i],k,on*100,back[k],most[k],most[k]/back[k]);
        /* On the road the motors rest for half of the time, at 5 for more
         * than two thirds. A hit is at least twice as fast, with every motor. */
        if(!i){on25=on;CHECK(on>.2 && on<.6);for(int k=0;k<MOTORS;k++)CHECK(most[k]>2*back[k] && most[k]>.1);}
        else {CHECK(on<.6*on25 && on<.33);for(int k=0;k<MOTORS;k++)CHECK(most[k]>2*back[k] && most[k]>.015);}
    }
    return 0;
}
static const struct {const char *name;int (*run)(void);} all[]={{"passes_on",passes_on},{"answers",answers},{"reads_only_that",reads_only_that},
    {"measures",measures},{"threads",threads},{"lengths",lengths},{"gaps",gaps},{"taken_back",taken_back},{"not_audio",not_audio},
    {"feel",feel},{"proportion",proportion},{"wheel",wheel},{"hits",hits},{"stops",stops}};
int main(int argc,char **argv){
    alarm(40);
    for(unsigned i=0;argc>1 && i<sizeof all/sizeof all[0];i++)
        if(!strcmp(all[i].name,argv[1])){scenario=argv[1];return all[i].run();}
    for(unsigned i=0;i<sizeof all/sizeof all[0];i++)puts(all[i].name);
    return argc>1;
}
'''

# The import is optional: whatever is odd about it, the pad's hooks stay.
SCAN = r'''
int main(void){
    GameBridgeImportHook hooks[POORDS4_GAME_BRIDGE_MAX_IMPORT_HOOKS];uint32_t count=0;
    const char *names[]={"sceAudioOut2PortSetAttributes","8XTArSPyWHk","8XTArSPyWHk#K#K","sceAudioOut2PortGetState","gatEUKG+Ea4","gatEUKG+Ea4#K#K"};
    static Elf64_Sym two[2];static char both[64];
    for(unsigned n=0;n<6;n++)for(unsigned variant=0;variant<6;variant++){
        const unsigned kind=n<3?12:13;
        prepare(names[n]);
        /* The game's table: scePadReadState, then the audio function. */
        int first=snprintf(both,sizeof both,"scePadReadState")+1;strcpy(both+first,names[n]);
        two[0]=(Elf64_Sym){.st_info=STT_FUNC};two[1]=(Elf64_Sym){.st_name=(uint32_t)first,.st_info=STT_FUNC};
        section.symtab=(uintptr_t)two;section.symtab_size=sizeof two;
        memcpy(table,both,sizeof both);section.strtab_size=(uint64_t)first+strlen(names[n])+1;
        ordinary[0]=(Elf64_Rela){.r_offset=0,.r_info=ELF64_R_INFO(0,R_X86_64_GLOB_DAT)};
        ordinary[1]=(Elf64_Rela){.r_offset=8,.r_info=ELF64_R_INFO(1,R_X86_64_GLOB_DAT)};
        section.plt_rela=section.plt_rela_size=0;section.rela=(uintptr_t)ordinary;section.rela_size=2*sizeof ordinary[0];
        slots[0]=(uint64_t)originals[0];slots[1]=(uint64_t)originals[kind];
        if(variant==1)originals[kind]=0;                  /* switched off or not there */
        if(variant==2)slots[1]=0x7777000;               /* somebody else's */
        if(variant==3)slots[1]=0x7777000;               /* the same while an old bridge is looked for */
        if(variant==4)slots[0]=0x7777000;               /* the pad's own import is still strict */
        if(variant==5)slots[1]=(uintptr_t)slots;        /* in another module, while an old bridge is looked for */
        int result=scan(variant==3 || variant==5,&count,hooks);
        if(variant==0)CHECK(!result && count==2 && hooks[0].kind==0 && hooks[1].kind==kind);
        if(variant==1 || variant==2 || variant==5)CHECK(!result && count==1 && hooks[0].kind==0);
        if(variant==3)CHECK(!result && count==2 && hooks[1].kind==kind && hooks[1].original==originals[kind]);
        if(variant==4)CHECK(result!=0);
    }
    /* A game with this import alone has no pad to serve. */
    for(unsigned kind=12;kind<14;kind++){
        prepare(names[kind==12?0:3]);symbol.st_info=STT_FUNC;slots[0]=(uint64_t)originals[kind];
        CHECK(scan(0,&count,hooks)!=0 && !count);
    }
    return 0;
}
'''

with tempfile.TemporaryDirectory(prefix="poords4-ds4-haptics-") as temporary:
    root = Path(temporary)
    code, entry = copied_code(options.elf) if options.elf else (b"\0", [0, 0])
    (root / "code.h").write_text(
        "#define CODE_ENTRY %d\n#define STATE_ENTRY %d\n#define REGISTER %d\n#define STATE_REGISTER %d\nstatic const uint8_t code[]={%s};\n"
        % (*entry, registers[12], registers[13], ",".join(map(str, code))))
    (root / "check.c").write_text(PROGRAM, encoding="utf-8")
    (root / "scan.c").write_text("#define mdbg_copyout remote_reader_copyout\n" + scanner_program(source, SCAN), encoding="utf-8")
    cc = os.environ.get("POORDS4_HOST_CC", "gcc")
    extra = os.environ.get("POORDS4_RUMBLE_TEST_CFLAGS", "").split()
    build_error = ""
    for name in ("check", "scan"):
        built = subprocess.run([cc, "-std=gnu11", "-O2", "-Wall", "-Wextra", *extra, "-I", str(root), "-I", str(payload),
                                str(root / (name + ".c")), "-o", str(root / name), "-lpthread", "-lm"],
                               capture_output=True, text=True)
        build_error += built.stderr if built.returncode else ""
    groups = {}
    if not build_error:
        names = subprocess.run([str(root / "check")], capture_output=True, text=True, check=True).stdout.split()
        runs = {n: subprocess.Popen([str(root / "check"), n], text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for n in names}
        runs["import"] = subprocess.Popen([str(root / "scan")], text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        for n, process in runs.items():
            out, err = process.communicate(timeout=60)
            groups[n] = {"compiled": True, "passed": process.returncode == 0,
                         "error": err[-3000:] or ("exit %d" % process.returncode if process.returncode else "")}
    passed = bool(groups) and all(g["passed"] for g in groups.values())
    print(json.dumps({"compiled": not build_error, "passed": passed, "groups": groups, "error": build_error[-4000:],
                      "hook": "machine code of the payload" if options.elf else "host build",
                      "sources": {n: hashlib.sha256((payload / n).read_bytes()).hexdigest()
                                  for n in ("haptic_tap_game.h", "ds4_haptics.h", "wireless_ds4.c")},
                      "console_contacted": False, "physical_rumble_verified": False}, indent=2))
sys.exit(0 if passed else 1)
