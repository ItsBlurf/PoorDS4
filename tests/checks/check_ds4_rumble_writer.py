# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional DualShock 4 rumble: scePadSetVibration relay -> writer -> chip.

The relay, the supervisor's side and the writer's thread are the production
code, in real time. The Bluetooth chip, the reader and the game are models:
the chip answers the USB_FS_* requests the writer makes and records every
report. This shows what would be written and when, not that a pad moves.

A cancelled transfer hangs the console's Bluetooth until a restart, so every
case fails when the writer cancels one or closes the chip while one is pending.
"""
import argparse, hashlib, json, os, subprocess, sys, tempfile, zlib
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--payload", type=Path, default=Path(__file__).resolve().parents[2] / "payload")
payload = parser.parse_args().payload.resolve()

# The session loop's own code for a pad that has fallen silent.
main = (payload / "game_pad_bridge_main.c").read_text(encoding="utf-8")
RELEASE = ""
for name in ("make_neutral_connected_pad", "release_ended_input"):
    start = main.index("static void\n%s(" % name)
    RELEASE += main[start:main.index("\n}\n", start) + 3]

USB_HEADER = r'''
#pragma once
#include <stdint.h>
struct usb_gen_descriptor {void *ugd_data;uint16_t ugd_maxlen,ugd_actlen;uint8_t ugd_config_index;};
struct usb_device_descriptor {uint8_t bytes[18];};
struct usb_fs_endpoint {void **ppBuffer;uint32_t *pLength;uint32_t nFrames,aFrames;uint16_t flags,timeout,isoc_time_complete;int status;};
struct usb_fs_init {struct usb_fs_endpoint *pEndpoints;uint8_t ep_index_max;};
struct usb_fs_uninit {uint8_t dummy;};
struct usb_fs_open {uint32_t max_bufsize,max_frames;uint16_t max_packet_length;uint8_t dev_index,ep_index,ep_no;};
struct usb_fs_start {uint8_t ep_index;};
struct usb_fs_stop {uint8_t ep_index;};
struct usb_fs_complete {uint8_t ep_index;};
#define USB_FS_FLAG_SINGLE_SHORT_OK 1
#define USB_FS_FLAG_FORCE_SHORT 4
enum {USB_FS_START=1000,USB_FS_STOP,USB_FS_COMPLETE,USB_FS_INIT,USB_FS_UNINIT,USB_FS_OPEN,USB_GET_FULL_DESC,USB_GET_DEVICE_DESC};
'''

PROGRAM = r'''
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include "wireless_ds4.h"
#include "dev/usb/usb_ioctl.h"
#define CHECK(x) do{if(!(x)){fprintf(stderr,"%s line %d: %s\n",scenario,__LINE__,#x);dump();return 1;}}while(0)

static const char *scenario="";
static long now_ms(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000L+t.tv_nsec/1000000;}
static uint64_t now_ns(void){struct timespec t;clock_gettime(4,&t);return (uint64_t)t.tv_sec*1000000000u+(uint64_t)t.tv_nsec;}

/* ---- supervisor ---- */
static char logs[200][256],screens[16][100];
static int n_logs,n_screens;
static void poords4_log(const char *f,...){va_list a;va_start(a,f);if(n_logs<200)vsnprintf(logs[n_logs++],256,f,a);va_end(a);}
static _Atomic int test_over;
static void game_bridge_notify(const char *m){if(strstr(m,"rumble is ready") || strstr(m,"How many vibrations in a row"))test_over=1;if(n_screens<16)snprintf(screens[n_screens++],100,"%s",m);}
static int logged(const char *t){for(int i=0;i<n_logs;i++)if(strstr(logs[i],t))return 1;return 0;}
static int times(const char *t){int n=0;for(int i=0;i<n_logs;i++)n+=!!strstr(logs[i],t);return n;}
static int shown(const char *t){int n=0;for(int i=0;i<n_screens;i++)n+=!!strstr(screens[i],t);return n;}
static int over(void){return shown("rumble is ready")+shown("How many vibrations in a row");}
static int asking(void);

/* ---- the chip ---- */
typedef struct {long at;unsigned handle,channel;uint8_t large,small,flags,control,header,mode,more,volume;int ended;} Report;
static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static struct {
    int opens,closes,inits,uninits,open_error,gone,stuck,refuse,reads_started,cancels,no_id,wrong_channel;
    int pending[2];
    unsigned vendor,product;
    unsigned link;uint8_t input_id;unsigned other_link,old_link;
    const uint8_t *descriptor;int descriptor_size;
    struct usb_fs_endpoint *ep;
    Report report[2000];int reports;             /* a game's values and stops */
    Report test[2000];int tests;                 /* the questions and the start-up test */
    Report *last_out;int echoes,sent;
    /* the pad's control channel, what it answers there, and on which channels
     * the console gets that and the pad's input */
    unsigned control,input_channel;uint8_t code,code_ps4;int deaf,no_echo,others,stray,rejects;
    struct {uint64_t due;uint8_t bytes[4];int length,sure;unsigned channel;} answer[8];
    unsigned answers_in,answers_out,answer_ms;uint64_t other_due,input_due;
    int ahead,arrived;                           /* packets that go to the system before the writer's read; its length */
    /* the console has turned the pad's microphone on or off */
    long mode_since;int sound_bit,harm,harmless,ends_input;
    uint8_t raw[87];int raw_size,out_ep,command_writes;
} chip;
#define IFACE(n,alt,c,s,p) 9,4,n,alt,0,c,s,p,0
#define EP(addr,kind) 7,5,addr,kind,0,2,0
static const uint8_t descriptor[]={9,2,0,0,1,1,0,0xe0,50,IFACE(0,0,0xe0,1,1),EP(0x81,3),EP(0x01,2),EP(0x82,2),EP(0x02,2),
    IFACE(1,0,0xe0,1,1),EP(0x83,1),EP(0x03,1)};
/* 1286:2059 and 0e8d:3605, as published: the first two or four interfaces. */
static const uint8_t marvell[]={9,2,0,0,4,1,0,0xa0,250,IFACE(0,0,0xe0,1,1),EP(0x81,2),EP(0x01,2),EP(0x82,3),EP(0x02,2),
    IFACE(1,0,0xe0,1,1),EP(0x83,1),EP(0x03,1),IFACE(2,0,0xe0,1,1),EP(0x84,2),EP(0x04,2),EP(0x85,3),EP(0x05,2)};
static const uint8_t command_only[]={9,2,0,0,1,1,0,0xe0,50,IFACE(0,0,0xe0,1,1),EP(0x81,3),EP(0x01,2),EP(0x82,2)};

static int fake_open(const char *path,int flags,...){
    (void)flags;int fd=-1;
    pthread_mutex_lock(&lock);
    if(chip.open_error)errno=chip.open_error;
    else if(strcmp(path,"/dev/ugen0.2"))errno=ENOENT;
    else {chip.opens++;fd=77;memset(chip.pending,0,sizeof chip.pending);}
    pthread_mutex_unlock(&lock);return fd;
}
static int fake_close(int fd){(void)fd;pthread_mutex_lock(&lock);chip.closes++;if(!chip.gone)chip.cancels+=chip.pending[0]+chip.pending[1];pthread_mutex_unlock(&lock);return 0;}
static _Atomic int input_stopped;                /* the pad sends nothing */
static int input_length;                          /* HID header and report; 0: as the pad sends it */
static const int pad_length[]={79,143,207,271,335,399,463,527,548};      /* 0x11 to 0x19 */
static int sound_between;                         /* every second report holds sound and no buttons */
/* The pad's counter and clock: one report every input_every us. The chip gives
 * its packets to the reads in the order they were started, and the system always
 * has one or more waiting: the next packet after the start of a read here goes to
 * the system, and input_taken more. */
static unsigned input_every=4000,input_taken,input_count=60,input_clock=65000*16/3;
static int input(uint8_t *p,unsigned handle,uint8_t id){
    static int turn;int full=id>=0x11 && id<=0x19,n=input_length?input_length:full?pad_length[id-0x11]:79;
    uint8_t head[]={(uint8_t)handle,(uint8_t)(0x20u|handle>>8),(uint8_t)(n+4),(uint8_t)((n+4)>>8),(uint8_t)n,(uint8_t)(n>>8),(uint8_t)chip.input_channel,0,0xA1,id,0xC0,(id>0x11 && full) || chip.sound_bit?0x80:0};
    memset(p,0,(size_t)n+8);memcpy(p,head,(size_t)n+8<sizeof head?(size_t)n+8:sizeof head);
    if(full && sound_between && (turn^=1)){
        p[10]=0x40;for(int i=12;i<n+8;i++)p[i]=(uint8_t)(i*37+turn+input_count);
        input_clock+=input_every;
    } else if(full && n>=14){
        input_count++;input_clock+=input_every;
        unsigned clock=(unsigned)((uint64_t)input_clock*3/16);
        p[18]=(uint8_t)(input_count<<2|3);p[21]=(uint8_t)clock;p[22]=(uint8_t)(clock>>8);
    }
    return n+8;
}
/* An answer of the pad. */
static void answers(unsigned channel,int length,const void *bytes,int sure){
    unsigned i=chip.answers_in++%8;
    chip.answer[i].due=now_ns()+(sure?0:chip.answer_ms*UINT64_C(1000000));chip.answer[i].sure=sure;
    chip.answer[i].length=length;chip.answer[i].channel=channel;memcpy(chip.answer[i].bytes,bytes,(size_t)length);
}
/* What the pad has sent until now, packet by packet: to the system, or here. */
static void packets(void){
    static uint8_t p[1400];uint64_t now=now_ns();
    if(!chip.link || input_stopped){chip.input_due=0;chip.answers_out=chip.answers_in;return;}
    if(!chip.input_due)chip.input_due=now;
    if(chip.others && now>=chip.other_due){                  /* the pad answers the system */
        static const uint8_t zero;chip.other_due=now+chip.others*UINT64_C(1000000);answers(chip.input_channel-1,1,&zero,1);
    }
    for(;;){
        unsigned a=chip.answers_out%8;int n=0,sure=0;
        if(chip.answers_out!=chip.answers_in && chip.answer[a].due<=(chip.input_due<now?chip.input_due:now)){
            int l=chip.answer[a].length;uint8_t head[]={(uint8_t)chip.link,(uint8_t)(0x20u|chip.link>>8),(uint8_t)(l+4),0,(uint8_t)l,0,(uint8_t)chip.answer[a].channel,0};
            memcpy(p,head,8);memcpy(p+8,chip.answer[a].bytes,(size_t)l);n=l+8;sure=chip.answer[a].sure;chip.answers_out++;
        } else if(chip.input_due<=now){
            if(chip.other_link)n+=input(p+n,chip.other_link,0x11);
            n+=input(p+n,chip.link,chip.input_id);chip.input_due+=input_every*UINT64_C(1000);
        } else return;
        if(!chip.pending[0] || chip.arrived)continue;
        if(!sure && chip.ahead){chip.ahead--;continue;}
        memcpy(*chip.ep[0].ppBuffer,p,(size_t)n);chip.arrived=n;
    }
}
static void sent(const uint8_t *p,int size){
    unsigned channel=(unsigned)p[6]|(unsigned)p[7]<<8,handle=(p[0]|p[1]<<8)&0xfffu;int ours=handle==chip.link;
    chip.sent++;chip.last_out=NULL;
    if((p[1]&0xf0)!=0x20 || p[2]+4!=size || p[3] || p[4]+8!=size || p[5])chip.command_writes++;
    if(channel==1){
        if(size!=12 || p[8]!=8 || p[10] || p[11])chip.command_writes++;
        chip.echoes++;uint8_t reply[]={9,p[9],0,0};if(ours && !chip.no_echo)answers(1,4,reply,0);
        return;
    }
    if((p[8]!=0x52 && p[8]!=0xA2) || p[9]!=0x11 || size!=87)chip.command_writes++;
    Report r={now_ms(),handle,channel,p[16],p[15],p[12],p[10],p[8],p[11],p[13],p[30],0};
    int test=asking() || !test_over;
    /* The microphone's mode. A report that turns it off ends the pad's input,
     * as it did on the console. The writer may be late, but only a little. */
    int sound=chip.input_id!=0x11 || chip.sound_bit;long known=now_ms()-chip.mode_since;
    if(r.mode!=0x20 && r.mode!=0xA1)chip.command_writes++;
    if(ours && sound && r.mode==0x20){if(known>130)chip.harm++;else chip.harmless++;if(chip.ends_input)input_stopped=1;}
    if(ours && !sound && r.mode==0xA1 && known>600)chip.harm++;
    /* The light bar is the console's: not set, not blinked, no colour sent. */
    if((p[12]&~0xF0u)!=0x01 || p[17] || p[18] || p[19] || p[20] || p[21])chip.command_writes++;
    if(test && chip.tests<2000){chip.test[chip.tests]=r;chip.last_out=&chip.test[chip.tests++];}
    if(!test && chip.reports<2000){
        memcpy(chip.raw,p,87);chip.raw_size=size;chip.report[chip.reports]=r;chip.last_out=&chip.report[chip.reports++];
        if(r.header==0xA2?channel!=chip.control+1 || !(chip.deaf || (chip.code && chip.code_ps4)):channel!=chip.control || r.header!=0x52)chip.wrong_channel++;
    }
    if(ours && chip.stray && channel!=chip.control && !(chip.stray>>(channel-0x40)&1)){     /* the system asked at that moment, once per channel */
        static const uint8_t zero;chip.stray|=1<<(channel-0x40);answers(chip.input_channel-1,1,&zero,1);
    }
    if(ours && channel==chip.control && r.header==0x52 && !chip.deaf)answers(chip.input_channel-1,1,r.flags==0xF1?&chip.code_ps4:&chip.code,0);
    else if(ours && channel!=chip.control && channel!=chip.control+1 && chip.rejects){uint8_t reply[]={1,1,0,0};answers(1,4,reply,0);}
}
static int fake_request(unsigned long request,void *arg){
    if(chip.gone){errno=ENXIO;return -1;}
    if(request==USB_GET_FULL_DESC){struct usb_gen_descriptor *d=arg;memcpy(d->ugd_data,chip.descriptor,(size_t)chip.descriptor_size);d->ugd_actlen=(uint16_t)chip.descriptor_size;return 0;}
    if(request==USB_GET_DEVICE_DESC){
        if(chip.no_id){errno=EPERM;return -1;}
        uint8_t id[18]={18,1,0,2,0xe0,1,1,64,(uint8_t)chip.vendor,(uint8_t)(chip.vendor>>8),(uint8_t)chip.product,(uint8_t)(chip.product>>8)};
        memcpy(arg,id,sizeof id);return 0;
    }
    if(request==USB_FS_INIT){chip.ep=((struct usb_fs_init*)arg)->pEndpoints;chip.inits++;return 0;}
    if(request==USB_FS_UNINIT){chip.uninits++;chip.cancels+=chip.pending[0]+chip.pending[1];return 0;}
    if(request==USB_FS_OPEN){struct usb_fs_open *o=arg;if(o->ep_index==1)chip.out_ep=o->ep_no;return 0;}
    if(request==USB_FS_STOP){chip.cancels+=chip.pending[((struct usb_fs_stop*)arg)->ep_index];return 0;}
    if(request==USB_FS_START){
        int x=((struct usb_fs_start*)arg)->ep_index;
        if(chip.pending[x]){errno=EBUSY;return -1;}
        if(x==1 && chip.refuse){errno=EINVAL;return -1;}
        chip.pending[x]=1;
        if(x==0){packets();chip.reads_started++;chip.arrived=0;chip.ahead=1+(int)input_taken;}
        else sent(*chip.ep[x].ppBuffer,(int)*chip.ep[x].pLength);
        return 0;
    }
    if(request==USB_FS_COMPLETE){
        for(int x=0;x<2;x++){
            if(!chip.pending[x])continue;
            if(x==1){if(chip.stuck)continue;if(chip.last_out)chip.last_out->ended=1;}
            else if(chip.old_link){
                *chip.ep[x].pLength=(uint32_t)input(*chip.ep[x].ppBuffer,chip.old_link,0x11);chip.ep[x].aFrames=1;chip.old_link=0;
            } else {
                packets();
                if(!chip.arrived)continue;
                *chip.ep[x].pLength=(uint32_t)chip.arrived;chip.ep[x].aFrames=1;chip.arrived=0;
            }
            chip.pending[x]=0;((struct usb_fs_complete*)arg)->ep_index=(uint8_t)x;return 0;
        }
        errno=EBUSY;return -1;
    }
    errno=ENOTTY;return -1;
}
static int fake_ioctl(int fd,unsigned long request,...){
    va_list a;va_start(a,request);void *arg=va_arg(a,void*);va_end(a);
    if(fd!=77){errno=EBADF;return -1;}
    pthread_mutex_lock(&lock);int result=fake_request(request,arg);int e=errno;pthread_mutex_unlock(&lock);
    errno=e;return result;
}
#define open fake_open
#define close fake_close
#define ioctl fake_ioctl
#define POORDS4_DS4_RUMBLE_TEST 1
#include "ds4_rumble.h"
#undef open
#undef close
#undef ioctl
static int asking(void){return g_btw_chip.seen!=NULL;}      /* on the writer's thread */

@RELEASE@
/* ---- the reader and the game ---- */
static struct {int present,dualsense,rejects;uint8_t count;PoorDS4RumbleStatus s;long ack_at;uint64_t to;} pad[4];
static int refusals;                             /* commands sent while one was unanswered */
static int input_unreadable,input_constant,game_unreadable,feeding;
static pthread_mutex_t game_lock=PTHREAD_MUTEX_INITIALIZER;
static uint64_t input_time;
static long ack_delay=5;
static struct {uint64_t generation;int enabled;PoorDS4GameOutputCommand command;uint64_t published;} game[4];
int wireless_ds4_reader_rumble_status_slot(pid_t p,intptr_t a,unsigned slot,PoorDS4RumbleStatus *out){
    (void)p;(void)a;if(!pad[slot].present)return -1;
    if(pad[slot].s.observed<pad[slot].s.published && now_ms()>=pad[slot].ack_at){
        pad[slot].s.observed=pad[slot].s.published;
        pad[slot].s.rejection=pad[slot].to!=pad[slot].s.epoch || pad[slot].rejects?1:pad[slot].dualsense?2:0;
        if(!pad[slot].s.rejection)pad[slot].s.applied=pad[slot].s.published;
    }
    *out=pad[slot].s;return 0;
}
int wireless_ds4_remote_reader_read_slot(pid_t p,intptr_t a,unsigned slot,void *out,uint32_t size,uint32_t *seq){
    (void)p;(void)a;ScePadData d;memset(&d,0,sizeof d);if(input_unreadable || !pad[slot].present)return -1;
    if(!input_stopped)input_time=now_ns()/1000;
    d.connected=(uint8_t)pad[slot].s.connected;d.count=pad[slot].count;d.timestamp=input_constant?0:input_time;*seq=1;
    memcpy(out,&d,size<sizeof d?size:sizeof d);return 0;
}
int wireless_ds4_reader_rumble_submit_slot(pid_t p,intptr_t a,unsigned slot,uint8_t large,uint8_t small,const PoorDS4RumbleStatus *b,uint64_t *seq){
    (void)p;(void)a;if(pad[slot].s.quarantined)return -1;
    if(pad[slot].s.observed<pad[slot].s.published){refusals++;return -1;}
    if(b->epoch!=pad[slot].s.epoch)return -4;
    pad[slot].to=b->epoch;*seq=++pad[slot].s.published;pad[slot].ack_at=now_ms()+ack_delay;pad[slot].s.effect_active=large || small;return 0;
}
int wireless_ds4_game_rumble_route(pid_t p,intptr_t a,unsigned slot,uint64_t generation,const PoorDS4RumbleStatus *s,int enabled){
    (void)p;(void)a;(void)s;game[slot].generation=generation;game[slot].enabled=enabled;return 0;
}
int wireless_ds4_game_rumble_request(pid_t p,intptr_t a,unsigned slot,PoorDS4GameOutputCommand *c,uint64_t *published){
    (void)p;(void)a;if(game_unreadable && feeding)return -1;
    pthread_mutex_lock(&game_lock);*c=game[slot].command;*published=game[slot].published;pthread_mutex_unlock(&game_lock);return 0;
}
static void connect_pad(unsigned slot,int on){pad[slot].present=1;pad[slot].s.session=9;pad[slot].s.epoch++;pad[slot].count++;
    pad[slot].s.connected=(uint32_t)on;pad[slot].s.effect_active=0;pad[slot].s.handle=40+(int)slot;pad[slot].s.user=1+(int)slot;}
static void vibrate(unsigned slot,uint8_t large,uint8_t small){
    PoorDS4RumbleStatus *s=&pad[slot].s;
    pthread_mutex_lock(&game_lock);
    game[slot].command=(PoorDS4GameOutputCommand){.generation=game[slot].generation,.session=s->session,.epoch=s->epoch,
        .sequence=++game[slot].published,.created_at=now_ns(),.handle=s->handle,.user=s->user,.vibration={large,small}};
    pthread_mutex_unlock(&game_lock);
}
/* On for a moment and off again, then more zeros: what the stub in the game
 * leaves behind (game_bridge_publish_rumble). */
static void pulse(unsigned slot,uint8_t large,uint8_t small,unsigned zeros){
    vibrate(slot,large,small);
    for(unsigned i=1;i<=zeros;i++){vibrate(slot,0,0);game[slot].command.pulse=(PoorDS4Vibration){large,small};
        game[slot].command.pulse_age_ms=2;game[slot].command.pulse_back=(uint16_t)i;}
}
/* The game's haptic audio: the hook's own code on a tone, block by block. */
static PoorDS4HapticTap tap={.magic=POORDS4_HAPTIC_MAGIC,.hooks=1};
static float sound[512];
static int haptic_on,playing,haptic_reads,haptic_unreadable;
/* A game that asks first, as GTA VI does: silence for a pad without haptics.
 * console_output: what the console says is on that port, 4 for a DualSense. */
static int asks_first,console_output,haptics_wanted=1,connect_fails,connects;static float loudness=.9f;
static void ask(void){
    uint32_t state[2]={(uint32_t)console_output|2u<<16,0x5ffff};
    poords4_haptic_state(&tap,0x60002,(uint64_t)(uintptr_t)state,0);
    haptics_wanted=(state[0]&4) && state[1]&0xffff;
}
static void play(void){
    static long due;static unsigned wave;
    if(due<now_ms()-100)due=now_ms();
    for(;playing && due<=now_ms();due+=5){
        if(asks_first)ask();
        for(int i=0;i<256;i++)sound[i*2]=sound[i*2+1]=!haptics_wanted?0:((wave++/480)&1)?loudness:-loudness;     /* 50 Hz */
        const void *block=sound;struct {uint32_t id,reserved;uint64_t value,size;} list={0,0,(uint64_t)(uintptr_t)&block,8};
        poords4_haptic_call(&tap,0x60002,(uint64_t)(uintptr_t)&list,1);
    }
}
void wireless_ds4_haptic_enable(int on){haptic_on=on;}
int wireless_ds4_haptic_read(pid_t p,intptr_t a,PoorDS4HapticTap *out){
    haptic_reads++;if(!haptic_on || haptic_unreadable || p!=59 || a!=0x2000)return -1;
    memcpy(out,&tap,sizeof tap);return 0;
}
int wireless_ds4_haptic_frames(pid_t p,intptr_t a,unsigned port,uint32_t frames){(void)p;(void)a;tap.port[port].frames=frames;return 0;}
int wireless_ds4_haptic_connect(pid_t p,intptr_t a,uint32_t connect){
    if(!haptic_on || p!=59 || a!=0x2000)return -1;
    connects++;if(connect_fails)return -1;
    tap.connect=connect;return 0;
}
int wireless_ds4_haptic_copy(pid_t p,intptr_t a,uint64_t from,void *to,size_t size){
    (void)p;(void)a;if(from!=(uint64_t)(uintptr_t)sound || size>sizeof sound)return -1;
    memcpy(to,sound,size);return 0;
}
static PoorDS4GameBridgeStatus status={.slots={{.active=1}}};
static PoorDS4GameRumbleRelay routes[4];
static int in_game;
static long slowest;
static void run_for(long ms){                    /* the supervisor's loop */
    static long tick;
    for(long end=now_ms()+ms;now_ms()<end;usleep(8000)){
        long before=now_ms();
        ds4_rumble_service(99,0x1000,now_ns()/1000000);
        if(in_game && before-tick>=33 && !ds4_rumble_holds_relay(now_ns())){
            tick=before;
            for(int i=0;i<4;i++)poords4_game_rumble_tick(&routes[i],now_ns(),1,0);
        }
        play();
        if(in_game){feeding=1;ds4_rumble_feed(routes,&status,now_ns());feeding=0;}
        if(now_ms()-before>slowest)slowest=now_ms()-before;
    }
}
static void game_begins(unsigned slots){
    for(unsigned i=0;i<4;i++)poords4_game_rumble_open_slot(&routes[i],99,0x1000,59,0x2000,i,i,(slots&(1u<<i))?1:0);
    in_game=1;
}
static Report last(void){pthread_mutex_lock(&lock);Report r=chip.reports?chip.report[chip.reports-1]:(Report){0};pthread_mutex_unlock(&lock);return r;}
/* The reports so far, for a look at them while the writer goes on. */
static Report seen[2000];
static int copy_reports(void){pthread_mutex_lock(&lock);int n=chip.reports;memcpy(seen,chip.report,sizeof seen);pthread_mutex_unlock(&lock);return n;}
static int count(void){pthread_mutex_lock(&lock);int n=chip.reports;pthread_mutex_unlock(&lock);return n;}
/* Everything written, of any kind. */
static int writes(void){pthread_mutex_lock(&lock);int n=chip.sent;pthread_mutex_unlock(&lock);return n;}
/* The pulses that the pad felt in the start-up test: how many in a row, one
 * digit per row. */
static int felt(void){
    int rows=0,row=0;long off=0;uint8_t on=0;
    pthread_mutex_lock(&lock);
    for(int i=0;i<chip.tests;i++){
        Report *t=&chip.test[i];
        if(t->channel!=chip.control+(t->header==0xA2))continue;
        if(t->large && !on){if(row && t->at-off>1000){rows=rows*10+row;row=0;}row++;}
        if(!t->large && on)off=t->at;
        on=t->large;
    }
    pthread_mutex_unlock(&lock);
    return row?rows*10+row:rows;
}
static int reads_begun(void){pthread_mutex_lock(&lock);int n=chip.reads_started;pthread_mutex_unlock(&lock);return n;}
static int harmless(void){pthread_mutex_lock(&lock);int n=chip.harmless;pthread_mutex_unlock(&lock);return n;}
static int asked_for(void){pthread_mutex_lock(&lock);int n=chip.tests;pthread_mutex_unlock(&lock);return n;}
static int reading(void){pthread_mutex_lock(&lock);int n=chip.pending[0];pthread_mutex_unlock(&lock);return n;}
static void set_int(int *field,int value){pthread_mutex_lock(&lock);*field=value;pthread_mutex_unlock(&lock);}
static void set_link(unsigned link,uint8_t id,unsigned other){pthread_mutex_lock(&lock);
    if((id==0x11)!=(chip.input_id==0x11) || link!=chip.link)chip.mode_since=now_ms();
    chip.link=link;chip.input_id=id;chip.other_link=other;pthread_mutex_unlock(&lock);}
static void dump(void){
    for(int i=0;i<n_logs;i++)fputs(logs[i],stderr);
    for(int i=0;i<n_screens;i++)fprintf(stderr,"screen: %s\n",screens[i]);
    pthread_mutex_lock(&lock);
    fprintf(stderr,"opens=%d closes=%d cancels=%d reads=%d reports=%d slowest=%ld\n",chip.opens,chip.closes,chip.cancels,chip.reads_started,chip.reports,slowest);
    for(int i=chip.reports>12?chip.reports-12:0;i<chip.reports;i++)fprintf(stderr," %ld link=%x %u/%u\n",chip.report[i].at%100000,chip.report[i].handle,chip.report[i].large,chip.report[i].small);
    pthread_mutex_unlock(&lock);
}
/* Reads, a pause, the search for the pad's control channel, a pause, the
 * start-up vibration, once, and a pause. */
static uint8_t pad_id=0x11;
static int ready_with(unsigned link,int groups){
    set_link(link,pad_id,0);connect_pad(0,1);ds4_rumble_start();run_for(2000);
    pthread_mutex_lock(&lock);int opened=chip.opens,reads=chip.reads_started;pthread_mutex_unlock(&lock);
    CHECK(opened==1 && !writes() && !reading() && reads>=2 && reads<=(sound_between?9:5));
    for(int i=0;i<500 && !logged("RUMBLE control=");i++)run_for(20);
    pthread_mutex_lock(&lock);int moving=0;for(int i=0;i<chip.tests;i++)moving+=chip.test[i].large || chip.test[i].small;pthread_mutex_unlock(&lock);
    CHECK(!moving && !count() && !reading() && logged("the pad goes on after the reads"));
    int asked=writes();run_for(800);CHECK(writes()==asked && !logged("test vibration"));
    for(int i=0;i<1000 && !over();i++)run_for(20);
    CHECK(chip.out_ep==(chip.vendor==0x1286?0x01:0x02) && !chip.command_writes);
    CHECK(over()==1 && !reading() && felt()==groups);
    CHECK(!count() && !chip.test[chip.tests-1].large && now_ms()-chip.test[chip.tests-1].at>=1900);
    unsigned us=input_every,every=pad_id!=0x11?0:us>62500?8:us<1000?1:(us+500)/1000;     /* 0: left as it is */
    for(int i=0;i<chip.tests;i++){
        Report *t=&chip.test[i];
        /* The pad goes on sending input as often as before. */
        CHECK(t->control==(0xC0|every) && t->handle==link && (t->large==255 || !t->large) && t->large==t->small);
        CHECK(t->flags==1?t->more==4 && !t->volume && t->mode==(pad_id==0x11?0x20:0xA1):t->flags==0xF1 && t->more==0x44 && t->volume==0x43 && t->mode==(pad_id==0x11?0x20:0xA1));
    }
    (void)count();                   /* what was read here without the lock was read before what comes */
    return 0;
}
static int ready(unsigned link){return ready_with(link,1);}
/* The pad has come back: it is found, and asked, and vibrates for a moment. */
static void back(void){int n=times("RUMBLE control=");for(int i=0;i<400 && times("RUMBLE control=")==n;i++)run_for(20);run_for(700);}
/* That vibration and its end, all of it on the new link. */
static int felt_again(int from,unsigned link){
    int n=copy_reports(),edges=0;
    for(int i=from;i<n;i++){edges+=seen[i].large && (i==from || !seen[i-1].large);if(seen[i].handle!=link || (seen[i].large && seen[i].large!=200) || seen[i].small)return 0;}
    return edges==1 && n>=from+4 && !seen[n-1].large && !seen[n-3].large && seen[n-4].large;
}
/* A report has just gone out, so the next one is some time away. */
static void after_report(void){int n=count();while(count()==n)run_for(2);}
static void set_input(unsigned link,uint8_t id,unsigned every){set_link(link,id,0);set_int((int*)&input_every,(int)every);}
static void until_over(void){for(int i=0;i<1000 && !over();i++)run_for(20);}
/* The second switch: haptic audio moves the motors, by the same rules. */
static int haptics(void){
    CHECK(!ready(0x045));CHECK(haptic_on && logged("DS4 HAPTICS strength=80 file=ds4-haptics files=1") && shown("DS4 rumble strength 80 of 100")==1);
    playing=1;run_for(200);CHECK(!last().large && !tap.port[0].frames);     /* no session yet */
    game_begins(1);run_for(300);
    CHECK(tap.port[0].frames==256 && last().large>65 && logged("HAPTICS ready"));
    /* A steady effect is written as seldom as a steady vibration. */
    int steady=count();run_for(1000);CHECK(count()-steady<=23);
    /* The stronger of both, each motor for itself. */
    loudness=.2f;run_for(600);int quiet=last().large,quiet_small=last().small;CHECK(quiet>27 && quiet<40 && quiet_small<60);
    vibrate(0,255,0);run_for(100);CHECK(last().large==hap_plain(255,80) && last().small<60);
    vibrate(0,1,250);run_for(150);CHECK(last().small==hap_plain(250,80) && abs(last().large-quiet)<6);
    vibrate(0,0,0);run_for(150);CHECK(abs(last().large-quiet)<6 && abs(last().small-quiet_small)<12);
    loudness=.9f;run_for(200);
    /* The menu in front, while the game's audio goes on behind it. */
    for(int i=0;i<4;i++)routes[i].muted=1;
    run_for(120);CHECK(!last().large && !last().small);run_for(500);int before=count();run_for(300);CHECK(count()==before);
    for(int i=0;i<4;i++){routes[i].muted=0;routes[i].resume_after=now_ns();}
    run_for(100);CHECK(last().large>65);
    /* The console's own vibration call fails: the writer does not need it. */
    poords4_game_rumble_fail(&routes[0],1);run_for(400);CHECK(last().large>65 && !routes[0].enabled);
    /* A second player: whose audio it is cannot be told. */
    status.slots[1].active=1;run_for(120);CHECK(!last().large && logged("not the game's only pad"));
    int reads=haptic_reads;run_for(100);CHECK(haptic_reads==reads);
    status.slots[1].active=0;run_for(120);CHECK(last().large>65);
    /* The pad drops off; the game cannot be read; it stops playing. */
    input_stopped=1;run_for(400);before=count();run_for(200);CHECK(count()==before);input_stopped=0;run_for(200);CHECK(last().large>65);
    haptic_unreadable=1;run_for(120);CHECK(!last().large);haptic_unreadable=0;run_for(120);CHECK(last().large>65);
    playing=0;run_for(250);CHECK(!last().large && !last().small);
    playing=1;run_for(100);CHECK(last().large>65);
    /* The end of the session, and the next one. */
    in_game=0;ds4_rumble_feed(NULL,NULL,now_ns());run_for(100);CHECK(!last().large);
    CHECK(logged("HAPTICS session port=0x60002 frames=256") && !g_ds4_rumble.port[0].handle);
    game_begins(1);run_for(300);CHECK(last().large>65);
    ds4_rumble_stop();CHECK(!last().large && last().ended);return 0;
}
/* GTA VI: the port is there and blocks come, but all of them are silent when
 * the console says that nothing is on it. */
static int asks(void){
    asks_first=1;CHECK(!ready(0x045));
    /* With the first hook alone: it listens, and there is nothing to hear. */
    playing=1;game_begins(1);run_for(600);
    CHECK(tap.port[0].frames==256 && !last().large && !tap.connect && !connects && logged("HAPTICS ready"));
    in_game=0;ds4_rumble_feed(NULL,NULL,now_ns());run_for(100);
    /* With the second hook the game is told, once, and plays. */
    tap.state_hooks=1;game_begins(1);run_for(600);
    CHECK(tap.connect==1 && connects==1 && last().large>65 && logged("the game can ask") && logged("told that its pad has haptics"));
    /* Behind the menu it stays so: nothing moves, and no new question of what is there. */
    for(int i=0;i<4;i++)routes[i].muted=1;
    run_for(300);CHECK(!last().large && tap.connect && connects==1);
    for(int i=0;i<4;i++){routes[i].muted=0;routes[i].resume_after=now_ns();}
    run_for(150);CHECK(last().large>65);
    /* A second player: the console's own answer, until the DS4 is alone again. */
    status.slots[1].active=1;run_for(200);CHECK(!tap.connect && !last().large && connects==2 && logged("told what the console says"));
    status.slots[1].active=0;run_for(300);CHECK(tap.connect && last().large>65 && connects==3);
    /* The DS4 goes. A DualSense comes in its place: the console knows that one. */
    connect_pad(0,0);run_for(500);CHECK(!tap.connect && !haptics_wanted);
    set_link(0,0x11,0);pad[0].dualsense=1;connect_pad(0,1);run_for(1500);
    CHECK(!tap.connect && !haptics_wanted && logged("another controller"));
    /* Even when the relay's route is already that of the DualSense. */
    PoorDS4GameRumbleRelay was=routes[0];
    for(int i=0;i<20;i++){routes[0].source_slot=0;routes[0].generation=was.generation?was.generation:1;routes[0].session=g_ds4_rumble.session;routes[0].epoch=g_ds4_rumble.epoch;
        CHECK(g_ds4_rumble.slot==0 && ds4_rumble_haptic_route(&g_ds4_rumble,routes));ds4_rumble_feed(routes,&status,now_ns());CHECK(!tap.connect);usleep(5000);}
    routes[0]=was;
    console_output=4;run_for(100);CHECK(haptics_wanted && !tap.connect);
    /* And back, in the same session. */
    console_output=0;pad[0].dualsense=0;set_link(0x046,0x11,0);connect_pad(0,1);back();run_for(500);
    CHECK(tap.connect && last().large>65 && last().handle==0x046);
    /* A game that cannot be written to is tried again, without a word each time. */
    status.slots[1].active=1;run_for(200);connect_fails=1;status.slots[1].active=0;
    int lines=n_logs,before=connects;run_for(500);CHECK(!tap.connect && connects>before+10 && n_logs<=lines+2);
    connect_fails=0;run_for(300);CHECK(tap.connect && last().large>65);
    /* The end of the session: the game may go on without PoorDS4. */
    in_game=0;ds4_rumble_feed(NULL,NULL,now_ns());run_for(100);CHECK(!tap.connect && !last().large && !g_ds4_rumble.told_pid);
    ds4_rumble_stop();return 0;
}
/* How strong the audio is stands in the log while the game runs, not only at its end. */
static int haptics_logged(void){
    CHECK(!ready(0x045));tap.state_hooks=1;asks_first=1;loudness=.25f;playing=1;game_begins(1);
    run_for(500);vibrate(0,100,57);run_for(100);vibrate(0,0,0);run_for(8400);CHECK(!logged("HAPTICS audio"));
    run_for(2000);CHECK(times("HAPTICS audio")==1);
    unsigned blocks=0,large=0,asked=0,changed=0,at[6]={0},band[2]={0},average[2]={0};float strongest=0;
    for(int i=0;i<n_logs;i++){const char *l=strstr(logs[i],"HAPTICS audio");
        if(l)CHECK(sscanf(l,"HAPTICS audio blocks=%u strongest=%f%% levels=%u,%u,%u,%u,%u,%u bands=%u/%u%% strength=80 motors=%u/%*u average=%u/%u vibration=100/57 asked=%u said=0x0/2/-1 result=0x0 changed=%u",&blocks,&strongest,&at[0],&at[1],&at[2],&at[3],&at[4],&at[5],&band[0],&band[1],&large,&average[0],&average[1],&asked,&changed)==15);}
    /* At an edge of a square wave the lows are still at 25 % and the highs jump to twice that: 56 % together. */
    CHECK(blocks>=1800 && blocks<=2150 && strongest>=25 && strongest<=56 && large>75 && large<=140 && asked>=1800 && changed>=1700 && changed<=asked);
    /* Every entry is in one class: 20 to 70 %, depending on where in the wave
     * it falls, or silent in the beginning. */
    CHECK(at[3]>500 && at[4]>500 && !at[5] && at[0]+at[1]+at[2]<100 && at[3]+at[4]+at[0]<=blocks && at[3]+at[4]+100>=blocks);
    /* On average: the lows at 25 %, and the motors far below their most. */
    CHECK(band[0]>=20 && band[0]<=27 && band[1]>=5 && band[1]<=40 && average[0]>28 && average[0]<42 && average[1]>average[0] && average[1]<=average[0]+25);
    /* Each line is about the time since the last one. */
    playing=0;run_for(200);g_ds4_rumble.haptics_log=1;run_for(100);CHECK(times("HAPTICS audio")==2 && !logged("strongest=0.0%"));
    g_ds4_rumble.haptics_log=1;run_for(100);CHECK(times("HAPTICS audio")==3 && logged("blocks=0 strongest=0.0% levels=0,0,0,0,0,0 bands=0/0% strength=80 motors=0/0 average=0/0 vibration=0/0"));
    /* A new session starts its own time. */
    g_ds4_rumble.haptics_log=(uint64_t)now_ms()+200;in_game=0;ds4_rumble_feed(NULL,NULL,now_ns());
    game_begins(1);run_for(500);CHECK(times("HAPTICS audio")==3);
    ds4_rumble_stop();return 0;
}
static void write_strength(const char *name,const char *text,size_t size){
    char path[300];snprintf(path,sizeof path,"%s/%s",POORDS4_DATA_DIR,name);FILE *f=fopen(path,"w");fwrite(text,1,size,f);fclose(f);
}
#define FILE_SAYS(name,text) write_strength(name,text,sizeof text-1)
/* What a lasting tone of that loudness makes of the large motor. */
static int about(int value,unsigned percent){return abs(value-(int)(25+230*(.9-.09)/.91*.3*percent/100))<=3;}
/* The strength is changed at any time, and what counts is on the screen. */
static int strength(void){
    FILE_SAYS("ds4-haptics","");CHECK(!ready(0x045));
    CHECK(g_ds4_rumble.strength==25 && haptic_on && shown("DS4 rumble strength 25 of 100, no number in the file")==1);
    playing=1;game_begins(1);run_for(1500);CHECK(about(last().large,25));
    /* 5 means 5, and more than 100 means 100. */
    FILE_SAYS("ds4-haptics","5\n");run_for(2500);
    CHECK(g_ds4_rumble.strength==5 && shown("strength 5 of 100 from now on")==1 && about(last().large,5));
    FILE_SAYS("ds4-haptics","400");run_for(2500);CHECK(g_ds4_rumble.strength==100 && shown("strength 100 of 100")==1 && about(last().large,100));
    /* No number or no file: nothing changes. */
    FILE_SAYS("ds4-haptics","");run_for(2300);FILE_SAYS("ds4-haptics","x\n");run_for(2300);
    remove(POORDS4_DATA_DIR "/ds4-haptics");run_for(2300);
    CHECK(g_ds4_rumble.strength==100 && about(last().large,100) && n_screens==4);
    /* Two files of nearly the same name: the newer one. */
    FILE_SAYS("ds4-haptics","70");run_for(50);FILE_SAYS("DS4 Haptics.txt","40");run_for(2500);
    CHECK(g_ds4_rumble.strength==40 && logged("file=DS4 Haptics.txt files=2") && !shown("strength 70"));
    FILE_SAYS("ds4-haptics","30");run_for(2500);CHECK(g_ds4_rumble.strength==30 && logged("file=ds4-haptics files=2"));
    FILE_SAYS("ds4-haptics-old","90");FILE_SAYS("my ds4-haptics","91");mkdir(POORDS4_DATA_DIR "/ds4haptics",0700);run_for(2300);CHECK(g_ds4_rumble.strength==30);
    /* What is there for only one look does not count. */
    FILE_SAYS("ds4-haptics","4");for(int i=0;i<200 && g_ds4_rumble.strength_seen!=4;i++)run_for(10);
    CHECK(g_ds4_rumble.strength_seen==4);FILE_SAYS("ds4-haptics","45");run_for(700);CHECK(g_ds4_rumble.strength==30);
    run_for(1800);CHECK(g_ds4_rumble.strength==45 && !shown("strength 4 of") && logged("strength=45 from now on file=ds4-haptics files=2"));
    /* 0: nothing at all, ordinary vibration included. */
    FILE_SAYS("ds4-haptics","0");run_for(2500);vibrate(0,200,200);run_for(100);
    CHECK(shown("strength 0 of 100") && !last().large && !last().small);vibrate(0,0,0);
    /* In a quiet moment a new strength is felt once. */
    playing=0;run_for(300);int from=copy_reports();FILE_SAYS("ds4-haptics","60");run_for(3000);
    int n=copy_reports(),edges=0;long on=0,off=0;
    for(int i=from;i<n;i++){
        if(seen[i].large && !on){on=seen[i].at;edges++;}
        if(!seen[i].large && on && !off)off=seen[i].at;
        CHECK((!seen[i].large || seen[i].large==hap_plain(255,60)) && seen[i].small==seen[i].large && (!off || !seen[i].large));
    }
    CHECK(edges==1 && off-on>=250 && off-on<=400);
    /* Ordinary vibration follows it too. */
    vibrate(0,57,203);run_for(100);CHECK(last().large==hap_plain(57,60) && last().small==hap_plain(203,60));
    /* It is taken over between games as well, and the motors rest. */
    in_game=0;ds4_rumble_feed(NULL,NULL,now_ns());run_for(300);int before=writes();
    FILE_SAYS("ds4-haptics","50");run_for(2500);CHECK(g_ds4_rumble.strength==50 && !last().large && writes()<=before+3);
    ds4_rumble_stop();return 0;
}
/* The word test instead of a number: both motors, one after the other. */
static int motors(void){
    FILE_SAYS("ds4-haptics","Test\r\n");CHECK(!ready(0x045));
    CHECK(g_ds4_rumble.strength==25 && shown("strength 25 of 100, motor test follows in a game")==1);
    run_for(2300);CHECK(!last().large && !shown("motor test 1"));
    /* Time to read first. The game goes on, and is not felt. */
    playing=1;game_begins(1);run_for(2500);vibrate(0,200,200);
    CHECK(shown("motor test 1 of 2")==1 && !last().large && !last().small);
    run_for(1100);CHECK(last().large==5 && !last().small);
    run_for(1300);CHECK(!last().large && !last().small);
    run_for(700);CHECK(last().large==10 && !last().small);
    run_for(2000);CHECK(last().large==15 && !last().small);
    run_for(1300);
    /* The pad goes: it ends, and does not begin again by itself. */
    connect_pad(0,0);run_for(500);CHECK(shown("motor test stopped")==1 && logged("test ended at step 3"));
    connect_pad(0,1);back();run_for(3000);CHECK(shown("motor test 1 of 2")==1 && last().large);
    /* A number first, then once more. */
    vibrate(0,0,0);FILE_SAYS("ds4-haptics","30");run_for(2500);CHECK(g_ds4_rumble.strength==30);
    FILE_SAYS("ds4-haptics","test");run_for(2300);CHECK(shown("motor test 1 of 2")==2 && g_ds4_rumble.strength==30);
    /* Asked for while the pad is away: it waits until reports are written again. */
    connect_pad(0,0);run_for(300);FILE_SAYS("ds4-haptics","20");run_for(1200);FILE_SAYS("ds4-haptics","test");run_for(1200);
    CHECK(shown("motor test stopped")==2 && shown("motor test 1 of 2")==2);
    connect_pad(0,1);int waited=0;for(;waited<1000 && !g_ds4_rumble.motors.step;waited++)run_for(8);
    CHECK(waited>10 && shown("motor test 1 of 2")==3 && g_btw.serving);
    /* The end of the session ends it. */
    in_game=0;ds4_rumble_feed(NULL,NULL,now_ns());run_for(200);CHECK(shown("motor test stopped")==3 && !last().large);
    ds4_rumble_stop();
    /* All of it, on a clock of its own. */
    static const uint8_t want[]={5,10,15,20,25,35,60,120,255};
    Ds4Motors m={.wanted=1};uint8_t v[2]={9,9};int screens=n_screens,logs_before=n_logs,on=0,steps=0;
    CHECK(!ds4_motors_turn(&m,0,999,v) && v[0]==9);
    uint64_t t=1000,end=0,first=0;
    for(;t<100000 && !end;t+=4){
        int runs=ds4_motors_turn(&m,1,t,v);if(!runs){end=t;break;}
        CHECK(!v[0] || !v[1]);int now=v[0]+v[1];
        if(now && !on){if(!first)first=t;CHECK(now==want[steps%9] && (steps<9)==!!v[0]);steps++;}
        on=now;
    }
    CHECK(steps==18 && first>=4000 && first<4010 && end>=1000+2*3000+18*2000 && end<1000+2*3000+18*2000+200 && !m.step && m.done && !m.wanted && !v[0] && !v[1]);
    CHECK(n_screens==screens+3 && shown("motor test 2 of 2")==1 && shown("motor test over")==1 && n_logs==logs_before+1 && logged("MOTORS test done"));
    return 0;
}
/* Without the second switch the game's audio is not even looked at. */
static int haptics_off(void){
    CHECK(!ready(0x045));CHECK(!haptic_on && logged("DS4 HAPTICS off") && !shown("strength"));
    tap.state_hooks=1;playing=1;game_begins(1);run_for(400);CHECK(!haptic_reads && !last().large && !tap.port[0].frames && !connects);
    vibrate(0,100,57);run_for(100);CHECK(last().large==100 && last().small==57);vibrate(0,0,0);     /* as the game wants it */
#define TEXT(t) t,sizeof t-1
    static const struct {const char *text;size_t size;int number;} file[]={{TEXT(""),-1},{TEXT("60\n"),60},{TEXT(" 15"),15},{TEXT("400"),100},{TEXT("5"),5},{TEXT("0"),0},
        {TEXT("99999999999999999999"),100},{TEXT("x"),-1},{TEXT("25%\r\n"),25},{TEXT("strength = 30 of 100"),30},{TEXT("007"),7},
        {TEXT("test"),DS4_HAPTICS_TEST},{TEXT("TEST\r\n"),DS4_HAPTICS_TEST},{TEXT("tetest 50"),DS4_HAPTICS_TEST},{TEXT("\xff\xfe" "t\0" "e\0" "s\0" "t\0"),DS4_HAPTICS_TEST},
        {TEXT("tes 20"),20},{TEXT("tst"),-1},{TEXT("\xef\xbb\xbf" "25"),25},{TEXT("\xff\xfe" "2\0" "5\0" "\r\0\n\0"),25}};
    for(unsigned i=0;i<sizeof file/sizeof file[0];i++)CHECK(ds4_rumble_number(file[i].text,file[i].size)==file[i].number);
    static const char *const good[]={"ds4-haptics","ds4-haptics.txt","DS4-Haptics","ds4 haptics","ds4_haptics","ds4haptics","ds4-haptics ","DS4 HAPTICS.TXT"};
    static const char *const bad[]={"","ds4","ds4-rumble","ds4-haptic","ds4-haptics-off","ds4-haptics.bak","ds4-haptics.txt.old",".ds4-haptics.swp","no-ds4-haptics","ds4-haptics2"};
    for(unsigned i=0;i<8;i++)CHECK(ds4_rumble_haptics_name(good[i]));
    for(unsigned i=0;i<10;i++)CHECK(!ds4_rumble_haptics_name(bad[i]));
    ds4_rumble_stop();return 0;
}
/* Two reports in a row across the wrap of counter and clock, and what counts
 * as a change that cannot wait. */
static int units(void){
    BtwSeen at={.full=-1};uint8_t report[78]={0};
    report[9]=63<<2;report[12]=0xF0;report[13]=0xFF;btw_time(&at,report);CHECK(!at.pairs && !btw_interval(&at));
    unsigned clock=0xFFF0u+750u;                     /* 4 ms later */
    report[9]=0;report[12]=(uint8_t)clock;report[13]=(uint8_t)(clock>>8);btw_time(&at,report);
    CHECK(at.pairs==1 && at.interval_us==4000 && btw_interval(&at)==4);
    clock+=3*750;report[9]=3<<2;report[12]=(uint8_t)clock;report[13]=(uint8_t)(clock>>8);btw_time(&at,report);
    CHECK(at.pairs==2 && at.interval_us==4000);       /* two reports in between went to the system */
    btw_time(&at,report);CHECK(at.pairs==2);
    clock+=64*750;report[12]=(uint8_t)clock;report[13]=(uint8_t)(clock>>8);btw_time(&at,report);
    CHECK(at.pairs==2 && at.interval_us==4000);       /* exactly one turn of the counter: unknown */
    CHECK(btw_known_chip(0x0e8d,0x3603,0x82,0x02) && btw_known_chip(0x1286,0x2059,0x81,0x01));
    CHECK(!btw_known_chip(0x1286,0x2059,0x82,0x02) && !btw_known_chip(0x0e8d,0x3603,0x82,0x01) && !btw_known_chip(0x0e8d,0x3605,0x82,0x02) && !btw_known_chip(0,0,0x81,0x01));
    BtwMotors m={.large=100,.wrote=1000};
    CHECK(!btw_due(&m,100,0,1199) && btw_due(&m,100,0,1200) && !btw_due(&m,105,0,1199));
    CHECK(btw_due(&m,112,0,1016) && btw_due(&m,88,0,1016) && btw_due(&m,100,1,1016) && !btw_due(&m,0,0,1015));
    m.large=5;CHECK(btw_due(&m,0,0,1016));            /* a weak motor stops at once too */
    m.large=0;CHECK(btw_due(&m,5,0,1016) && !btw_due(&m,0,0,5000));
    return 0;
}
/* The interval is measured, whatever it is, also across the wrap of the
 * counter (after 3 reports) and of the clock. */
static int interval_1(void){input_every=1250;CHECK(!ready(0x045));CHECK(logged("interval_us=12") && logged("interval_sent=1"));ds4_rumble_stop();return 0;}
static int interval_16(void){input_every=16000;CHECK(!ready(0x045));CHECK(logged("interval_sent=16"));ds4_rumble_stop();return 0;}
/* The system gets two of three reports: never two in a row here. */
static int interval_gaps(void){input_taken=2;CHECK(!ready(0x045));CHECK(logged("pairs=3 interval_sent=4"));ds4_rumble_stop();return 0;}
/* A pad that hardly sends must not be told to stop altogether (63). */
static int interval_long(void){input_every=63000;CHECK(!ready(0x045));CHECK(logged("interval_sent=8"));ds4_rumble_stop();return 0;}

/* Every input report of a DualShock 4 by its id and length, and nothing else. */
static int lengths(void){
    static uint8_t p[700];
    for(int id=0;id<256;id++)for(int off=-1;off<=1;off++){
        int full=id>=0x11 && id<=0x19;
        input_length=(full?pad_length[id-0x11]:79)+off;input(p,0x045,(uint8_t)id);
        BtwSeen at={.full=-1,.minimal=-1};btw_look(&at,p,input_length+8);
        CHECK(btw_link(&at)==(full && !off?0x045:-1) && at.microphone==(full && !off && id>0x11));
        CHECK(at.id==id && (int)at.length==input_length && (int)at.other==(id!=1 && !(full && !off)));
    }
    for(int id=0x12;id<0x20;id++){                    /* the lengths do not go on after 0x19 */
        input_length=id<0x1A?0:79+64*(id<0x1B?id-0x11:0);input(p,0x045,(uint8_t)id);
        BtwSeen at={.full=-1,.minimal=-1};btw_look(&at,p,(id<0x1A?pad_length[id-0x11]:input_length)+8);
        CHECK(btw_link(&at)==(id<0x1A?0x045:-1));
    }
    input_length=0;input(p,0x045,0x13);
    for(int n=0;n<215;n++){BtwSeen at={.full=-1,.minimal=-1};btw_look(&at,p,n);CHECK(at.timed==(n>=87));}
    /* Sound alone in between is not taken for the counter and the clock. */
    BtwSeen at={.full=-1,.minimal=-1};sound_between=1;
    for(int i=0;i<9;i++){input(p,0x045,0x13);btw_look(&at,p,215);}
    CHECK(at.reports==9 && at.microphone && at.pairs>=3 && at.pairs<=4 && at.interval_us==8000);
    return 0;
}
/* Seen on 13.60: the pad sends 0x13, with sound from its microphone behind the
 * buttons. It is found, and its microphone stays on. */
static int microphone(void){
    chip.descriptor=marvell;chip.descriptor_size=sizeof marvell;chip.vendor=0x1286;chip.product=0x2059;chip.control=0x41;chip.input_channel=0x42;
    pad_id=0x13;input_every=8900;CHECK(!ready(0x001));
    CHECK(logged("other=0 id=0x13 length=207 holds=c080") && logged("interval_us=889") && logged("interval_sent=0 mode_sent=0xa1"));
    game_begins(1);run_for(50);vibrate(0,90,30);run_for(100);CHECK(last().large==90 && last().small==30);
    vibrate(0,0,0);run_for(600);CHECK(!last().large);
    /* It comes back without one: the mode follows. */
    connect_pad(0,0);set_link(0,0x11,0);run_for(300);
    set_link(0x002,0x11,0);connect_pad(0,1);back();vibrate(0,80,0);run_for(150);
    CHECK(last().large==80 && last().handle==2 && logged("mode_sent=0x20"));
    ds4_rumble_stop();return 0;
}
/* Every second report holds sound alone. */
static int sound_apart(void){
    pad_id=0x13;sound_between=1;input_every=4000;CHECK(!ready(0x045));
    CHECK(logged("interval_sent=0 mode_sent=0xa1"));ds4_rumble_stop();return 0;
}

/* The pad's end of the channels. The number next to its input's is tried first. */
static int control_next(void){
    chip.control=0x41;chip.input_channel=0x42;CHECK(!ready(0x045));
    for(int i=0;i<chip.tests;i++)CHECK(chip.test[i].channel==0x41 && chip.test[i].header==0x52);
    CHECK(logged("control=0x41 answer=0 answer_ps4=-1") && logged("from=0x41 echo=1 rejects=0 id=0x11 here=1 serving=0x41/0x0 mode=0x20 flags=0x01"));
    game_begins(1);run_for(50);vibrate(0,90,30);run_for(100);CHECK(last().large==90 && last().channel==0x41);
    /* Another number after a reconnect. */
    connect_pad(0,0);run_for(300);set_int((int*)&chip.control,0x43);connect_pad(0,1);back();
    vibrate(0,80,0);run_for(150);CHECK(last().large==80 && last().channel==0x43 && over()==1);
    ds4_rumble_stop();CHECK(!last().large && last().channel==0x43);return 0;
}
/* The console's number was counted on, the pad's was not. */
static int control_apart(void){
    chip.control=0x40;chip.input_channel=0x42;CHECK(!ready(0x045));
    CHECK(logged("control=0x40") && logged("serving=0x40/0x0"));ds4_rumble_stop();return 0;
}
/* Far away, it says that there is no such channel, and it answers questions of
 * the system all the time. */
static int control_far(void){
    chip.control=0x47;chip.input_channel=0x42;chip.others=500;chip.stray=1<<20;chip.rejects=1;CHECK(!ready(0x045));
    CHECK(logged("control=0x47") && logged("serving=0x47/0x0") && !logged("rejects=0"));ds4_rumble_stop();return 0;
}
/* It refuses the short form and takes the PS4's. */
static int control_refuses(void){
    chip.code=4;CHECK(!ready(0x045));CHECK(logged("answer=4 answer_ps4=0") && logged("flags=0xf1"));
    game_begins(1);run_for(50);vibrate(0,90,30);run_for(100);CHECK(last().large==90 && last().flags==0xF1 && last().volume==0x43);
    ds4_rumble_stop();return 0;
}
/* It refuses both: it gets the values on its input channel as well. */
static int control_refuses_both(void){
    chip.code=chip.code_ps4=4;CHECK(!ready(0x045));
    CHECK(logged("answer=4 answer_ps4=4") && logged("serving=0x40/0x41"));
    game_begins(1);run_for(50);vibrate(0,90,30);run_for(100);
    int n=copy_reports(),data=0,set=0;for(int i=0;i<n;i++){data+=seen[i].large==90 && seen[i].header==0xA2;set+=seen[i].large==90 && seen[i].header==0x52;}
    CHECK(data && set);ds4_rumble_stop();return 0;
}
/* It comes back and falls silent while it is asked: it is looked for again. */
static int silent_while_asked(void){
    CHECK(!ready(0x045));connect_pad(0,0);run_for(300);set_int((int*)&chip.control,0x43);set_int(&chip.deaf,1);
    int before=writes();connect_pad(0,1);while(writes()<before+2)run_for(4);
    /* The chip shows it, the supervisor does not know. */
    input_unreadable=1;input_stopped=1;run_for(320);before=writes();run_for(500);CHECK(writes()==before && logged("control=0x0") && logged("here=0"));
    set_int(&chip.deaf,0);input_stopped=0;input_unreadable=0;run_for(5000);CHECK(logged("look=2") && logged("control=0x43"));
    vibrate(0,80,0);game_begins(1);run_for(50);vibrate(0,90,0);run_for(150);CHECK(last().large==90 && last().channel==0x43);
    ds4_rumble_stop();return 0;
}
/* Another pad takes its place meanwhile: not a word more to the old link. */
static int leaves_while_asked(void){
    chip.deaf=1;set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();
    while(writes()<4)run_for(8);
    ds4_bt_writer_pad(77);run_for(20);int before=writes();run_for(1000);
    CHECK(writes()==before && !felt() && g_btw.done && shown("rumble is off")==1);ds4_rumble_stop();return 0;
}
/* Which packets count as an answer: from the pad's link, on another channel than
 * its input, one byte long. The DualSense is on the same chip. */
static int answer_packets(void){
    static uint8_t in[700];input(in,0x045,0x11);
    struct {unsigned handle,channel;uint8_t length,b[2];int n;unsigned answers,echo,rejects;} t[]={
        {0x045,0x40,1,{0,0},9,1,0,0},{0x045,0x43,1,{4,0},9,1,0,0},{0x046,0x40,1,{0,0},9,0,0,0},
        {0x045,0x41,1,{0,0},9,0,0,0},{0x045,0x40,2,{0,0},10,0,0,0},{0x045,0x40,1,{0x10,0},9,0,0,0},
        {0x045,0x3F,1,{0,0},9,0,0,0},{0x045,0x40,1,{0,0},8,0,0,0},
        {0x045,1,4,{9,0xE7},12,0,1,0},{0x046,1,4,{9,0xE7},12,0,0,0},{0x045,1,4,{9,0xE6},12,0,0,0},{0x045,1,4,{8,0xE7},12,0,0,0},
        {0x045,1,6,{1,1},14,0,0,1},{0x046,1,6,{1,1},14,0,0,0},{0x045,1,1,{9,0},9,0,0,0}};
    for(unsigned i=0;i<sizeof t/sizeof t[0];i++)for(int rest=0;rest<2;rest++){
        BtwSeen at={.full=-1,.minimal=-1};btw_look(&at,in,87);CHECK(at.full==0x045 && at.channel==0x41 && at.input_id==0x11);
        uint8_t p[14]={(uint8_t)t[i].handle,(uint8_t)((rest?0x10:0x20)|t[i].handle>>8),(uint8_t)(t[i].length+4),0,t[i].length,0,(uint8_t)t[i].channel,0,t[i].b[0],t[i].b[1]};
        btw_look(&at,p,t[i].n);
        CHECK(at.answers==(rest?0:t[i].answers) && at.echo==(int)(rest?0:t[i].echo) && at.rejects==(rest?0:t[i].rejects) && at.full==0x045 && !at.mixed);
        if(at.answers)CHECK(at.answer==t[i].b[0] && at.answer_channel==t[i].channel);
    }
    return 0;
}
/* It ends right after the questions: no vibration either. */
static int dies_after_asking(void){
    set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();
    while(!logged("RUMBLE control="))run_for(8);
    input_stopped=1;int before=writes();run_for(4000);
    CHECK(writes()==before && !felt() && g_btw.done && chip.closes==1 && shown("rumble is off")==1 && logged("ended after the search for its control channel"));
    ds4_rumble_stop();return 0;
}
/* No answer at all. The number of pulses in a row tells the channel, and the
 * likely one is served. */
static int control_silent(void){
    chip.control=0x41;chip.input_channel=0x42;chip.deaf=1;chip.no_echo=1;CHECK(!ready_with(0x045,2));
    CHECK(logged("control=0x0 answer=-1 answer_ps4=-1 answers=0") && logged("echo=0") && logged("serving=0x41/0x42") && logged("groups=4") && chip.echoes==3);
    int data=0;for(int i=0;i<chip.tests;i++)data+=chip.test[i].header==0xA2 && chip.test[i].channel==0x42 && chip.test[i].large;
    CHECK(data>=4);
    /* The four groups are apart, or nobody could count them. */
    int gaps=0;for(int i=1;i<chip.tests;i++)gaps+=chip.test[i].large && !chip.test[i-1].large && chip.test[i].channel!=chip.test[i-1].channel-1 && chip.test[i].at-chip.test[i-1].at>=900;
    CHECK(gaps>=3);
    game_begins(1);run_for(50);vibrate(0,90,30);run_for(100);CHECK(last().large==90);ds4_rumble_stop();return 0;
}
/* The pad's input ends while it is asked: no vibration, nothing more. */
static int dies_while_asked(void){
    chip.deaf=1;set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();
    while(!writes())run_for(8);
    input_stopped=1;run_for(320);int before=writes();run_for(4000);
    CHECK(writes()==before && !felt() && shown("rumble is off")==1 && logged("no input during the search"));
    CHECK(!g_btw.done && !chip.closes && logged("chip kept open: pending read=1 report=0"));
    input_stopped=0;run_for(300);CHECK(writes()==before && g_btw.done && chip.closes==1);
    ds4_rumble_stop();return 0;
}

static int normal(void){
    CHECK(!ready(0x045));
    int before=count();run_for(200);CHECK(count()==before);              /* silent when nothing turns */
    game_begins(1);run_for(100);
    /* A short pulse, as a game sends for a shot. */
    vibrate(0,50,0);run_for(100);
    CHECK(last().large==50 && last().small==0 && last().handle==0x045 && last().flags==1);
    vibrate(0,0,0);run_for(600);CHECK(!last().large);
    int stops=0;for(int i=chip.reports-1;i>=0 && !chip.report[i].large && !chip.report[i].small;i--)stops++;
    CHECK(stops==3);
    /* A game sets a value once and leaves it: it lasts, at a modest rate. */
    vibrate(0,120,80);before=count();long t=now_ms();run_for(1000);
    CHECK(last().large==120 && last().small==80 && now_ms()-last().at<=230);
    CHECK(count()-before>=4 && (count()-before)*1000/(now_ms()-t)<=6);
    for(int i=before;i<chip.reports;i++)CHECK(chip.report[i].large==120);
    /* The menu in front. */
    for(int i=0;i<4;i++)routes[i].muted=1;
    run_for(100);CHECK(!last().large && !last().small);
    for(int i=0;i<4;i++){routes[i].muted=0;routes[i].resume_after=now_ns();}
    run_for(100);CHECK(!last().large);
    vibrate(0,90,0);run_for(100);CHECK(last().large==90);
    /* The menu again, while the reader has not answered the last command. */
    ack_delay=600;run_for(300);CHECK(last().large==90 && routes[0].pending);
    routes[0].muted=1;run_for(100);CHECK(!last().large && routes[0].pending);
    ack_delay=5;run_for(500);routes[0].muted=0;routes[0].resume_after=now_ns();
    vibrate(0,90,0);run_for(100);CHECK(last().large==90);
    /* The supervisor hangs: the writer stops by itself. */
    usleep(400000);CHECK(!last().large);
    run_for(100);CHECK(last().large==90);
    /* The session ends. */
    in_game=0;ds4_rumble_feed(NULL,NULL,now_ns());run_for(100);CHECK(!last().large);
    CHECK(logged("session vibrations=") && logged("strongest=120/80") && logged("slowest_us="));
    /* The pad reconnects on another link: found again, no second start-up vibration. */
    pad[0].s.connected=0;pad[0].s.epoch++;run_for(300);
    set_link(0x046,0x11,0);connect_pad(0,1);before=count();back();
    CHECK(felt_again(before,0x046) && !reading());
    game_begins(1);run_for(50);vibrate(0,60,10);run_for(100);
    CHECK(last().handle==0x046 && last().large==60 && last().small==10 && over()==1);
    /* So short a break that nobody saw the pad gone: only its epoch tells. */
    set_link(0x048,0x11,0);connect_pad(0,1);pad[0].count--;back();
    vibrate(0,70,0);run_for(150);CHECK(last().handle==0x048 && last().large==70);
    CHECK(chip.opens==1 && !chip.command_writes);
    /* Quit with a motor turning: stopped, delivered, closed. */
    ds4_rumble_quit();long asked=now_ms();
    while(!g_btw.done && now_ms()-asked<1000)usleep(1000);
    CHECK(now_ms()-asked<200);
    CHECK(!last().large && !last().small && last().ended && chip.uninits==1 && chip.closes==1);
    before=count();ds4_rumble_feed(routes,&status,now_ns());ds4_rumble_stop();CHECK(count()==before && slowest<40);
    pthread_mutex_lock(&lock);printf("frame=");for(int i=0;i<chip.raw_size;i++)printf("%02x",chip.raw[i]);printf("\n");pthread_mutex_unlock(&lock);
    return 0;
}
/* How long until the pad hears of a change, which a game makes at any moment.
 * The relay alone looks every 33 ms. */
static struct {long at;uint8_t level;} change[60];
static _Atomic int changes_done;
static void *game_thread(void *unused){
    (void)unused;unsigned random=12345;
    for(int i=0;i<60;i++){
        random=random*1103515245u+12345u;usleep(50000+(random>>16)%17000);
        change[i].level=(uint8_t)(i&1?0:60+i);change[i].at=now_ms();vibrate(0,change[i].level,0);
    }
    changes_done=1;return NULL;
}
static int quick(void){
    pthread_t thread;
    CHECK(!ready(0x045));game_begins(1);run_for(100);int k=count();
    CHECK(!pthread_create(&thread,NULL,game_thread,NULL));
    while(!changes_done)run_for(20);
    pthread_join(thread,NULL);run_for(100);
    long worst=0,total=0;int n=copy_reports();
    for(int i=0;i<60;i++){
        while(k<n && (seen[k].at<change[i].at || seen[k].large!=change[i].level))k++;
        CHECK(k<n);
        long took=seen[k].at-change[i].at;total+=took;if(took>worst)worst=took;
    }
    printf("latency_mean_ms=%.1f latency_worst_ms=%ld\n",(double)total/60,worst);
    CHECK(total<=60*14 && worst<=60);            /* measured: 10 and 25 */
    /* Small steps wait for the next repeat, large ones do not. */
    vibrate(0,100,0);run_for(200);int before=count();
    for(int i=0;i<20;i++){vibrate(0,(uint8_t)(100+i%4),0);run_for(16);}
    CHECK(count()-before<=9);
    ds4_rumble_stop();return 0;
}
/* A pulse shorter than one look at the game's record is still felt, once. */
static int pulses(void){
    CHECK(!ready(0x045));game_begins(1);run_for(100);
    for(unsigned zeros=1;zeros<=3;zeros++){
        int before=count(),on=0,edges=0;pulse(0,150,0,zeros);run_for(20);vibrate(0,0,0);
        game[0].command.pulse=(PoorDS4Vibration){150,0};game[0].command.pulse_age_ms=22;game[0].command.pulse_back=(uint16_t)(zeros+1);
        run_for(250);
        for(int i=before,n=copy_reports();i<n;i++){on+=seen[i].large==150;edges+=seen[i].large && (i==before || !seen[i-1].large);}
        CHECK(on>=1 && edges==1 && !last().large);
        int k=before;while(!seen[k].large)k++;
        long start=seen[k].at;while(seen[k].large)k++;
        CHECK(seen[k].at-start>=30 && seen[k].at-start<=80);
    }
    /* Not one from before the menu closed, and not one that is too old. */
    routes[0].muted=1;run_for(600);pulse(0,150,0,1);vibrate(0,120,0);run_for(60);
    int before=count();routes[0].muted=0;routes[0].resume_after=now_ns();run_for(200);
    CHECK(count()==before);
    /* It began before the menu closed and ended after. */
    routes[0].muted=1;run_for(60);vibrate(0,150,0);usleep(10000);
    routes[0].muted=0;routes[0].resume_after=now_ns();usleep(2000);vibrate(0,0,0);
    game[0].command.pulse=(PoorDS4Vibration){150,0};game[0].command.pulse_age_ms=12;game[0].command.pulse_back=1;
    run_for(100);CHECK(count()==before);
    /* One that was seen while it was on is not repeated when it ends. */
    vibrate(0,150,0);run_for(25);CHECK(last().large==150);
    vibrate(0,0,0);game[0].command.pulse=(PoorDS4Vibration){150,0};game[0].command.pulse_age_ms=25;game[0].command.pulse_back=1;
    long ended=now_ms();run_for(150);int n=copy_reports();
    long stopped=0;for(int i=n-1;i>=0 && !seen[i].large;i--)stopped=seen[i].at;
    CHECK(stopped>=ended && stopped<=ended+32);      /* a repeated pulse would take 40 ms more */
    /* From a call that was under way while the route was renewed. */
    run_for(500);before=count();game[0].generation--;vibrate(0,120,0);run_for(60);CHECK(count()==before && routes[0].enabled);
    game[0].generation++;vibrate(0,110,0);run_for(60);CHECK(last().large==110);
    vibrate(0,0,0);run_for(600);
    /* An old one. The relay would refuse it as well and end the route, so it is
     * told that it has seen this one: the test is about the writer's side. */
    before=count();routes[0].resume_after=0;
    vibrate(0,120,0);game[0].command.created_at-=1500000000u;routes[0].last_request=game[0].published;
    run_for(60);CHECK(count()==before && routes[0].enabled);
    ds4_rumble_stop();return 0;
}
/* The record of the game cannot be read: the last value for a moment, not for good. */
static int unreadable(void){
    CHECK(!ready(0x045));game_begins(1);run_for(50);vibrate(0,100,0);run_for(100);CHECK(last().large==100);
    game_unreadable=1;run_for(120);CHECK(last().large==100);run_for(300);CHECK(!last().large);
    ds4_rumble_stop();return 0;
}
/* What the game gets when that pad was held like this. */
static int held(void){
    ScePadData p;memset(&p,0,sizeof p);p.connected=1;p.buttons=0x200;p.leftStick.x=178;p.leftStick.y=110;p.rightStick.x=165;p.rightStick.y=174;
    p.analogButtons.r2=255;p.touchData.fingers=1;p.timestamp=313289274;p.count=7;
    ScePadData before=p;release_ended_input(1,&p);if(memcmp(&p,&before,sizeof p))return -1;     /* another player's */
    release_ended_input(0,&p);
    if(p.timestamp!=before.timestamp || p.count!=before.count || p.connected!=1)return -1;
    if(!memcmp(&p,&before,sizeof p))return 1;
    return p.buttons || p.analogButtons.l2 || p.analogButtons.r2 || p.touchData.fingers || p.leftStick.x!=128 || p.leftStick.y!=128 ||
        p.rightStick.x!=128 || p.rightStick.y!=128?-1:0;
}
/* As it happened on a console: the pad's input ends in the middle of a shot, the
 * system goes on giving its last sample, and then the player takes a DualSense.
 * It shows up in the same place. */
static int dualsense(int busy){
    CHECK(!ready(0x045));game_begins(1);run_for(100);CHECK(!ds4_rumble_input_ended(0));
    vibrate(0,90,30);run_for(150);CHECK(last().large==90);
    CHECK(held()==1);after_report();input_stopped=1;run_for(150);CHECK(!ds4_rumble_input_ended(0) && held()==1);
    run_for(250);CHECK(ds4_rumble_input_ended(0) && !ds4_rumble_input_ended(1) && !held() && !reading() && logged("silent pad: written="));
    vibrate(0,0,0);run_for(100);
    set_link(0,0x11,0);pad[0].dualsense=1;connect_pad(0,1);input_stopped=0;
    int before=writes();pthread_mutex_lock(&lock);int reads=chip.reads_started;pthread_mutex_unlock(&lock);
    for(int i=0;i<60;i++){if(busy)vibrate(0,0,0);run_for(40);}
    pthread_mutex_lock(&lock);int same=chip.reads_started==reads;pthread_mutex_unlock(&lock);
    CHECK(same && !reading() && writes()==before && logged("connection=2 is another controller") && !ds4_rumble_input_ended(0) && held()==1);
    /* And back: nothing of the pad's first packets is taken before it is there. */
    pad[0].dualsense=0;set_link(0x046,0x11,0);connect_pad(0,1);
    for(int i=0;i<80;i++){if(busy)vibrate(0,0,0);run_for(30);}
    CHECK(logged("connection=3 is a DualShock 4") && logged("look=1 link=0x046"));
    CHECK(routes[0].enabled && !routes[0].failed && !refusals && !g_ds4_rumble.route_failed);
    vibrate(0,80,0);run_for(150);CHECK(last().large==80 && last().handle==0x046);
    ds4_rumble_stop();CHECK(chip.closes==1);return 0;
}
static int dualsense_joins(void){return dualsense(0);}
/* The same with a game that sends all the time, as GTA 6 does: the relay is
 * nearly always waiting for an answer. A command to the DualSense would be
 * refused, and end its route for the session. */
static int dualsense_busy(void){return dualsense(1);}
/* Only a DualSense: the chip is not even opened. */
static int dualsense_only(void){
    pad[0].dualsense=1;connect_pad(0,1);ds4_rumble_start();run_for(1500);game_begins(1);run_for(1500);
    CHECK(!chip.opens && !writes() && logged("connection=1 is another controller") && !refusals && pad[0].s.published==1);
    /* The reader takes no commands any more: not known, so nothing is done. */
    pad[0].dualsense=0;pad[0].s.quarantined=1;connect_pad(0,1);run_for(1000);
    CHECK(!chip.opens && logged("connection=2 is not known") && pad[0].s.published==1 && !ds4_rumble_holds_relay(now_ns()));
    /* It rejects them all without having looked at the pad: asked now and then. */
    pad[0].s.quarantined=0;pad[0].rejects=1;connect_pad(0,1);run_for(1500);
    CHECK(!chip.opens && !logged("connection=3 is") && pad[0].s.published>=4 && pad[0].s.published<=8);
    ds4_rumble_stop();return 0;
}
/* A command for the DualShock 4 is under way when the DualSense takes its
 * place. Its rejection says nothing about the pad. */
static int late_answer(void){
    CHECK(!ready(0x045));game_begins(1);run_for(100);ack_delay=400;vibrate(0,90,0);run_for(60);CHECK(routes[0].pending);
    set_link(0,0x11,0);pad[0].dualsense=1;connect_pad(0,1);run_for(300);int before=writes();CHECK(!logged("connection=2 is"));
    ack_delay=5;run_for(900);
    CHECK(writes()==before && !reading() && !logged("connection=2 is a D") && logged("connection=2 is another"));
    ds4_rumble_stop();return 0;
}
/* The question about the kind of pad and the relay's commands do not get into
 * each other's way, and a reader that does not answer holds nothing up. */
static int question(void){
    CHECK(!ready(0x045));game_begins(1);run_for(100);ack_delay=120;
    for(int i=0;i<8;i++){
        connect_pad(0,1);pad[0].s.rejection=0;
        for(int k=0;k<12+i;k++){run_for(25);vibrate(0,(uint8_t)(k&1?50:0),0);}
        run_for(400);CHECK(!refusals && !routes[0].failed && routes[0].enabled && g_ds4_rumble.kind==DS4_RUMBLE_KNOWN);
    }
    vibrate(0,0,0);run_for(400);ack_delay=100000;connect_pad(0,1);run_for(150);
    int held=0;for(int i=0;i<60;i++){held+=ds4_rumble_holds_relay(now_ns());run_for(8);}
    CHECK(held && held<40 && !ds4_rumble_holds_relay(now_ns()) && g_ds4_rumble.kind==DS4_RUMBLE_UNKNOWN);ds4_rumble_stop();return 0;
}
/* A headset is plugged in while the motors follow the game's sound, and out
 * again: the console turns the pad's microphone on and off. The reports follow,
 * and the pad is not asked again. */
static int headset(void){
    chip.control=0x41;chip.input_channel=0x42;input_every=1250;CHECK(!ready(0x001));game_begins(1);run_for(100);
    vibrate(0,90,30);run_for(150);CHECK(last().large==90 && last().mode==0x20 && last().control==0xC1);
    int asked=asked_for();
    for(int k=0;k<3;k++){
        set_input(0x001,0x13,8000);for(int i=0;i<14;i++){vibrate(0,(uint8_t)(90+(i&1)*40),0);run_for(40);}
        CHECK(last().large && last().mode==0xA1 && last().control==0xC0 && harmless()<=8*(k+1));
        set_input(0x001,0x11,1250);for(int i=0;i<18;i++){vibrate(0,(uint8_t)(90+(i&1)*40),0);run_for(40);}
        CHECK(last().large && last().mode==0x20 && last().control==0xC1);
    }
    CHECK(asked_for()==asked && times("look=")==1 && times("audio mode changed from 0x20 to 0xa1")==3 && times("audio mode changed from 0xa1 to 0x20")==3);
    ds4_rumble_stop();return 0;
}
/* The same at rest. Nothing is read while nothing turns, and the first report
 * after it has the new mode. One with the old would end the pad's input. */
static int headset_at_rest(void){
    chip.ends_input=1;CHECK(!ready(0x045));game_begins(1);
    for(unsigned rest=300;rest<=1500;rest+=400){
        vibrate(0,90,0);run_for(100);vibrate(0,0,0);run_for(700);
        int before=writes(),reads=reads_begun();run_for((long)rest);set_input(0x045,0x13,8000);run_for(200);
        CHECK(writes()==before && reads_begun()==reads && !reading());
        vibrate(0,60,0);run_for(150);CHECK(last().large==60 && last().mode==0xA1 && !harmless() && !input_stopped);
        vibrate(0,0,0);run_for(700);set_input(0x045,0x11,4000);run_for(300);
        vibrate(0,70,0);run_for(500);CHECK(last().large==70 && last().mode==0x20);
    }
    ds4_rumble_stop();return 0;
}
/* The chip is read ten times a second at most, however often is written. */
static int mode_reads(void){
    CHECK(!ready(0x045));game_begins(1);run_for(100);vibrate(0,90,0);run_for(150);
    int reads=reads_begun(),before=count();long began=now_ms();
    for(int i=0;i<50;i++){vibrate(0,(uint8_t)(90+(i&1)*40),0);run_for(20);}
    long took=now_ms()-began;reads=reads_begun()-reads;
    CHECK(count()-before>=30 && reads>=6 && reads<=took/100+1);
    ds4_rumble_stop();return 0;
}
/* The pad's input ends in a vibration: no read is left waiting for the next
 * packet, which may be the first one of a DualSense. */
static int dies_in_vibration(void){
    CHECK(!ready(0x045));game_begins(1);run_for(100);vibrate(0,90,30);run_for(150);CHECK(last().large==90);
    int before=writes();after_report();CHECK(writes()==before+1);input_stopped=1;run_for(110);
    CHECK(!ds4_rumble_input_ended(0));vibrate(0,200,0);run_for(600);     /* the supervisor does not know yet */
    CHECK(!reading() && writes()==before+1 && ds4_rumble_input_ended(0));before=writes();
    run_for(3000);CHECK(writes()==before && !reading());
    input_stopped=0;set_link(0x046,0x11,0);connect_pad(0,1);back();vibrate(0,80,0);run_for(150);
    CHECK(last().large==80 && last().handle==0x046);ds4_rumble_stop();return 0;
}
/* A session on 13.60, with the numbers of its log. A headset is plugged in, then
 * a DualSense takes over, twice. When the DualShock 4 is back, its reports hold
 * sound under the old id at first. The console's channel numbers go up and the
 * pad's do not. The last time it answers nothing at all. */
static int headset_and_dualsense(void){
    chip.descriptor=marvell;chip.descriptor_size=sizeof marvell;chip.vendor=0x1286;chip.product=0x2059;chip.control=0x41;chip.input_channel=0x42;
    chip.ends_input=1;input_every=1000;CHECK(!ready(0x001));game_begins(1);run_for(100);
    vibrate(0,164,164);run_for(150);CHECK(last().large==164 && last().channel==0x41);vibrate(0,0,0);run_for(800);
    set_input(0x001,0x13,8000);run_for(500);vibrate(0,120,0);run_for(150);CHECK(last().large==120 && last().mode==0xA1);vibrate(0,0,0);run_for(800);
    for(int k=0;k<2;k++){
        set_link(0,0x11,0);pad[0].dualsense=1;connect_pad(0,1);int before=writes();run_for(1500);CHECK(writes()==before && !reading());
        pthread_mutex_lock(&lock);chip.sound_bit=!k;chip.input_channel=k?0x4e:0x48;chip.deaf=chip.no_echo=k;pthread_mutex_unlock(&lock);
        pad[0].dualsense=0;set_input(k?0x002:0x003,k?0x13:0x11,k?8000:1500);connect_pad(0,1);before=count();
        if(!k){while(!times("look=1 link=0x003"))run_for(10);run_for(100);set_int(&chip.sound_bit,0);set_input(0x003,0x13,8000);}
        back();CHECK(!input_stopped && !harmless() && logged(k?"look=1 link=0x002":"look=1 link=0x003"));
        CHECK(logged(k?"control=0x0 answer=-1 answer_ps4=-1 answers=0 from=0x0 echo=0 rejects=0 id=0x13 here=1 serving=0x41/0x42 mode=0xa1":"control=0x41 answer=0 answer_ps4=-1"));CHECK(k || logged("from=0x47"));
        vibrate(0,203,203);run_for(150);int n=copy_reports(),set=0;
        for(int i=before;i<n;i++)set+=seen[i].large==203 && seen[i].header==0x52 && seen[i].channel==0x41 && seen[i].mode==0xA1 && seen[i].handle==(k?2u:3u);
        CHECK(set);vibrate(0,0,0);run_for(800);
    }
    CHECK(!input_stopped && over()==1 && routes[0].enabled && !refusals);ds4_rumble_stop();return 0;
}
/* It answers nothing when it is back: the channel that it confirmed is used, and
 * not the likely one. */
static int known_channel(void){
    CHECK(!ready(0x045));CHECK(logged("serving=0x40/0x0"));connect_pad(0,0);run_for(300);
    pthread_mutex_lock(&lock);chip.input_channel=0x47;chip.deaf=chip.no_echo=1;pthread_mutex_unlock(&lock);
    set_link(0x046,0x11,0);connect_pad(0,1);int before=asked_for();back();CHECK(logged("serving=0x40/0x41") && chip.test[before].channel==0x40);
    game_begins(1);run_for(50);vibrate(0,90,0);run_for(150);CHECK(last().large==90 && last().handle==0x046);ds4_rumble_stop();return 0;
}
/* The console sets up a pad within its first second: not a word before that. */
static int joins_late(void){
    chip.ends_input=1;CHECK(!ready(0x045));connect_pad(0,0);run_for(300);int before=writes();
    set_link(0x046,0x11,0);connect_pad(0,1);run_for(700);set_input(0x046,0x13,8000);CHECK(writes()==before);
    back();CHECK(!input_stopped && !harmless() && logged("look=1 link=0x046") && writes()>before);ds4_rumble_stop();return 0;
}
/* The microphone is turned on while the pad is asked, the first time and when it
 * is back: no more with the old mode, and it begins again with the new one. */
static int sound_while_asked(void){
    chip.deaf=1;set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();while(writes()<5)run_for(2);
    set_input(0x045,0x13,8000);int before=asked_for();until_over();
    CHECK(over()==1 && harmless()<=1 && !shown("rumble is off") && logged("mode_sent=0xa1") && logged("mode=0x20 flags=0x01") && chip.test[before+2].mode==0xA1);
    set_input(0x046,0x11,4000);connect_pad(0,1);before=writes();while(writes()<before+5)run_for(2);
    int once=harmless();set_input(0x046,0x13,8000);back();back();
    CHECK(harmless()<=once+1 && last().handle==0x046 && last().mode==0xA1);ds4_rumble_stop();return 0;
}
/* It sends more slowly from the first question on, as it did on the console. Its
 * answers are still seen. */
static int slower_while_asked(void){
    chip.sound_bit=1;set_input(0x045,0x11,1500);connect_pad(0,1);ds4_rumble_start();while(!writes())run_for(1);
    set_input(0x045,0x13,8000);set_int(&chip.sound_bit,0);until_over();
    CHECK(logged("control=0x40 answer=0") && logged("groups=1") && !harmless());ds4_rumble_stop();return 0;
}
/* With the microphone on, the packet after each question went to the system. The
 * pad may be slower too, or the system may have two reads waiting. */
static int answers_seen(unsigned late,unsigned taken){
    pad_id=0x13;input_every=8000;chip.answer_ms=late;input_taken=taken;chip.control=0x41;chip.input_channel=0x42;
    CHECK(!ready(0x045));CHECK(logged("control=0x41 answer=0"));ds4_rumble_stop();return 0;
}
static int answers_quick(void){return answers_seen(1,0);}
static int answers_late(void){return answers_seen(10,0);}
static int answers_shared(void){return answers_seen(3,1);}
static int off(void){
    set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();game_begins(1);vibrate(0,200,200);run_for(300);
    CHECK(!g_btw.started && !chip.opens && !writes() && logged("DS4 RUMBLE off"));
    ds4_rumble_quit();ds4_rumble_stop();return 0;
}
/* Two pads: never guess which link is whose. */
static int two(void){
    set_link(0x045,0x11,0x047);connect_pad(0,1);connect_pad(1,1);ds4_rumble_start();run_for(600);
    CHECK(!chip.opens && logged("pads=2 serving slot=-1"));
    connect_pad(0,0);set_link(0x047,0x11,0);until_over();
    pad[1].s.epoch=pad[0].s.epoch+1;run_for(1500);    /* the same numbers as the other pad has below */
    CHECK(over()==1);back();CHECK(last().handle==0x047 && !last().large);
    /* The other one returns: only the pad that is known gets reports. */
    set_link(0x045,0x11,0x047);connect_pad(0,1);run_for(400);
    game_begins(3);run_for(50);int before=count();
    vibrate(0,111,0);run_for(150);CHECK(count()==before);
    vibrate(1,77,0);run_for(150);CHECK(last().large==77 && last().handle==0x047);
    /* The microphone of the other one says nothing about this one. */
    vibrate(1,0,0);run_for(700);set_link(0x045,0x13,0x047);
    vibrate(1,78,0);run_for(150);CHECK(last().large==78 && last().mode==0x20 && last().handle==0x047);
    for(int i=before;i<chip.reports;i++)CHECK(chip.report[i].large!=111);
    ds4_rumble_stop();CHECK(!last().large && chip.closes==1);return 0;
}
/* The reader knows one pad, the chip shows two. */
static int mixed(void){
    set_link(0x045,0x11,0x047);connect_pad(0,1);ds4_rumble_start();run_for(3900);
    CHECK(!writes() && logged("mixed=1"));ds4_rumble_stop();CHECK(chip.closes==1);return 0;
}
static int other_pad(void){
    set_link(0x045,0x31,0);connect_pad(0,1);ds4_rumble_start();run_for(8800);
    CHECK(!writes() && !reading() && shown("not found")==1 && logged("look=3") && !logged("look=4") && logged("id=0x31"));
    int reads=reads_begun();run_for(3500);CHECK(reads_begun()==reads);
    ds4_rumble_stop();return 0;
}
/* Short reports, or 0x11 of another length: some other device. */
static int minimal(void){
    input_length=11;set_link(0x045,0x01,0);connect_pad(0,1);ds4_rumble_start();run_for(3900);
    CHECK(!writes() && logged("minimal=69"));ds4_rumble_stop();return 0;
}
static int wrong_size(void){
    input_length=40;set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();run_for(3900);
    CHECK(!writes() && logged("id=0x11"));ds4_rumble_stop();return 0;
}
/* The pad drops off with a motor turning. Packets for a link that no longer
 * answers would pile up in the chip, so nothing is written, not even a stop. */
static int dropped(void){
    CHECK(!ready(0x045));game_begins(1);run_for(50);vibrate(0,100,0);run_for(300);CHECK(last().large==100);
    input_stopped=1;run_for(300);int before=count();
    run_for(200);vibrate(0,0,0);run_for(300);CHECK(count()==before && logged("input stopped"));
    /* Only out of reach for a moment: it gets the present value at once. */
    input_stopped=0;run_for(100);CHECK(count()>before && !last().large && !logged("look=1 link=0x046"));
    /* For longer: its link is looked for again, and first it is told to stop. */
    vibrate(0,100,0);run_for(300);CHECK(last().large==100);
    input_stopped=1;run_for(300);before=count();vibrate(0,0,0);run_for(1200);CHECK(count()==before);
    set_link(0x046,0x11,0);input_stopped=0;back();
    CHECK(logged("look=1 link=0x046") && felt_again(before,0x046));
    vibrate(0,110,0);run_for(150);CHECK(last().large==110 && last().handle==0x046 && over()==1);
    /* Gone for good. Shutdown writes nothing to it either. */
    after_report();input_stopped=1;run_for(300);before=count();ds4_rumble_stop();
    CHECK(count()==before && chip.closes==1);return 0;
}
/* The reader hangs: no answer to the last command, no sample. The pad may be
 * well, so the motors must stop. The relay's own path ends after a second. */
static int reader_hangs(void){
    CHECK(!ready(0x045));game_begins(1);run_for(50);vibrate(0,100,0);run_for(100);CHECK(last().large==100);
    ack_delay=100000;run_for(300);input_unreadable=1;run_for(1000);
    CHECK(routes[0].pending && !last().large && last().ended);ds4_rumble_stop();return 0;
}
/* Samples without a usable time must not silence the writer. */
static int no_time(void){
    input_constant=1;CHECK(!ready(0x045));game_begins(1);run_for(300);vibrate(0,100,0);run_for(500);
    CHECK(last().large==100 && now_ms()-last().at<250);ds4_rumble_stop();CHECK(!last().large);return 0;
}
/* Nothing comes in: the one read stays pending and is not cancelled. What it
 * brings in the end is old and must not be taken for the pad's link. */
static int silent(void){
    connect_pad(0,1);ds4_rumble_start();run_for(2200);
    CHECK(reads_begun()==1 && reading() && !g_btw.done && logged("look=1") && logged("pending=1") && !writes());
    pthread_mutex_lock(&lock);chip.old_link=0x099;pthread_mutex_unlock(&lock);
    set_link(0x045,0x11,0);until_over();CHECK(over()==1 && chip.test[0].handle==0x045 && logged("look=2") && !logged("mixed=1"));
    ds4_rumble_stop();CHECK(chip.closes==1);return 0;
}
/* The end comes while the read is still pending: the chip is left open. */
static int silent_end(void){
    connect_pad(0,1);ds4_rumble_start();run_for(2200);CHECK(reading());
    long before=now_ms();ds4_rumble_stop();
    CHECK(now_ms()-before<1500 && g_btw.done && !chip.closes && !chip.uninits && logged("chip kept open: pending read=1"));return 0;
}
/* No reads while the supervisor knows that the pad sends nothing. */
static int silent_look(void){
    set_link(0x045,0x31,0);connect_pad(0,1);ds4_rumble_start();run_for(2200);
    input_stopped=1;int reads=reads_begun();CHECK(reads==40 && !reading() && logged("packets=40"));
    run_for(4000);CHECK(reads_begun()==reads && !logged("look=2"));
    input_stopped=0;run_for(1700);CHECK(reads_begun()>reads);ds4_rumble_stop();return 0;
}
/* As it happened on a console: the pad's input ends when the chip was read.
 * Nothing is written then, and never again. */
static int dies_after_reads(void){
    set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();run_for(1600);CHECK(logged("look=1"));
    input_stopped=1;run_for(3000);
    CHECK(!writes() && g_btw.done && chip.closes==1 && shown("rumble is off")==1 && logged("ended after the chip was read written=0"));
    input_stopped=0;connect_pad(0,1);game_begins(1);vibrate(0,200,0);run_for(3500);
    CHECK(!writes() && chip.opens==1 && !over());ds4_rumble_stop();return 0;
}
static int dies_after_test(void){
    set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();
    while(!felt())run_for(8);
    input_stopped=1;run_for(1500);int before=writes();run_for(2500);
    CHECK(writes()==before && !count() && shown("rumble is off")==1 && logged("ended after test reports") && !over());
    /* The mode is read during the test as well, so a read may be left. It ends by itself. */
    CHECK(chip.closes==!reading() && g_btw.done==!reading());
    input_stopped=0;run_for(300);CHECK(writes()==before && g_btw.done && chip.closes==1);
    ds4_rumble_stop();return 0;
}
/* The pad is switched off during the test: not a word to the old link. */
static int leaves_in_test(void){
    set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();
    while(!felt())run_for(8);
    pad[0].s.connected=0;pad[0].s.epoch++;ds4_bt_writer_pad(0);run_for(100);int before=writes();run_for(1300);
    CHECK(writes()==before && !count() && chip.test[chip.tests-1].large==255 && g_btw.done && shown("rumble is off")==1);ds4_rumble_stop();return 0;
}
/* The chip that this was tested with on a console. */
static int marvell_chip(void){
    chip.descriptor=marvell;chip.descriptor_size=sizeof marvell;chip.vendor=0x1286;chip.product=0x2059;chip.control=0x41;chip.input_channel=0x42;
    CHECK(!ready(0x001));CHECK(logged("0.2=1286:2059/81/01\n"));
    game_begins(1);run_for(50);vibrate(0,90,30);run_for(100);CHECK(last().large==90 && last().small==30 && last().handle==1);
    ds4_rumble_stop();CHECK(chip.closes==1);return 0;
}
/* Any other chip: its descriptors are read and nothing else. */
static int refuse_chip(const char *text){
    set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();run_for(1600);
    CHECK(g_btw.done && !chip.inits && !reads_begun() && !writes() && chip.opens==1 && chip.closes==1);
    CHECK(shown("not available")==1 && logged(text));ds4_rumble_stop();return 0;
}
static int unknown_chip(void){chip.product=0x3605;return refuse_chip("0.2=0e8d:3605/82/02?");}
static int unknown_layout(void){chip.vendor=0x1286;chip.product=0x2059;return refuse_chip("0.2=1286:2059/82/02?");}
static int unknown_id(void){chip.no_id=1;return refuse_chip("0.2=0000:0000/82/02?");}
/* The chip never ends a report: the writer gives up and leaves it open. */
static int stuck(void){
    CHECK(!ready(0x045));game_begins(1);run_for(50);set_int(&chip.stuck,1);
    vibrate(0,100,0);run_for(3500);
    CHECK(!g_btw.done && !chip.closes && chip.opens==1 && shown("rumble stopped")==1 && slowest<40);
    CHECK(routes[0].enabled && !routes[0].failed);                       /* the rest goes on */
    int before=count();vibrate(0,0,0);run_for(300);CHECK(count()==before);
    ds4_rumble_stop();CHECK(g_btw.done && !chip.closes && logged("chip kept open: pending read=0 report=1"));return 0;
}
/* It does end after a while: only then is the chip closed. */
static int stuck_for_a_while(void){
    CHECK(!ready(0x045));game_begins(1);run_for(50);set_int(&chip.stuck,1);
    vibrate(0,100,0);run_for(3500);CHECK(!chip.closes);
    set_int(&chip.stuck,0);run_for(300);CHECK(g_btw.done && chip.closes==1);ds4_rumble_stop();return 0;
}
static int refused(void){
    CHECK(!ready(0x045));game_begins(1);run_for(50);set_int(&chip.refuse,1);
    vibrate(0,100,0);run_for(2600);
    CHECK(g_btw.done && chip.closes==1 && chip.opens==1 && shown("rumble stopped")==1);ds4_rumble_stop();return 0;
}
static int gone(void){
    CHECK(!ready(0x045));game_begins(1);run_for(50);set_int(&chip.gone,1);
    vibrate(0,100,0);run_for(400);
    CHECK(g_btw.done && chip.closes==1 && chip.opens==1 && shown("rumble stopped")==1);
    int before=chip.opens;run_for(500);CHECK(chip.opens==before);ds4_rumble_stop();return 0;
}
static int no_acl(void){
    chip.descriptor=command_only;chip.descriptor_size=sizeof command_only;
    set_link(0x045,0x11,0);connect_pad(0,1);ds4_rumble_start();run_for(1600);
    CHECK(g_btw.done && !chip.inits && !writes() && chip.closes==chip.opens && shown("not available")==1 && logged("0.2=x"));
    ds4_rumble_stop();return 0;
}
static int denied(void){
    chip.open_error=EPERM;connect_pad(0,1);ds4_rumble_start();run_for(1600);
    CHECK(g_btw.done && !chip.opens && logged("0.2=1") && shown("not available")==1);ds4_rumble_stop();return 0;
}
int main(int argc,char **argv){
    static const struct {const char *name;int (*run)(void);} all[]={{"normal",normal},{"dualsense_joins",dualsense_joins},{"dualsense_busy",dualsense_busy},{"dualsense_only",dualsense_only},{"late_answer",late_answer},{"question",question},{"headset",headset},{"headset_at_rest",headset_at_rest},{"mode_reads",mode_reads},{"dies_in_vibration",dies_in_vibration},{"headset_and_dualsense",headset_and_dualsense},{"known_channel",known_channel},{"joins_late",joins_late},{"sound_while_asked",sound_while_asked},{"slower_while_asked",slower_while_asked},{"answers_quick",answers_quick},{"answers_late",answers_late},{"answers_shared",answers_shared},{"off",off},{"two",two},{"mixed",mixed},
        {"quick",quick},{"pulses",pulses},{"unreadable",unreadable},{"haptics",haptics},{"asks",asks},{"haptics_logged",haptics_logged},{"strength",strength},{"motors",motors},{"haptics_off",haptics_off},{"units",units},{"control_next",control_next},{"control_apart",control_apart},{"control_far",control_far},{"control_refuses",control_refuses},{"control_refuses_both",control_refuses_both},{"silent_while_asked",silent_while_asked},{"control_silent",control_silent},{"dies_while_asked",dies_while_asked},{"dies_after_asking",dies_after_asking},{"leaves_while_asked",leaves_while_asked},{"answer_packets",answer_packets},{"lengths",lengths},{"microphone",microphone},{"sound_apart",sound_apart},{"interval_1",interval_1},{"interval_16",interval_16},{"interval_gaps",interval_gaps},{"interval_long",interval_long},
        {"other_pad",other_pad},{"minimal",minimal},{"wrong_size",wrong_size},{"dropped",dropped},{"reader_hangs",reader_hangs},{"no_time",no_time},{"silent",silent},{"silent_end",silent_end},{"silent_look",silent_look},
        {"dies_after_reads",dies_after_reads},{"dies_after_test",dies_after_test},{"leaves_in_test",leaves_in_test},{"marvell_chip",marvell_chip},{"unknown_chip",unknown_chip},
        {"unknown_layout",unknown_layout},{"unknown_id",unknown_id},{"stuck",stuck},{"stuck_for_a_while",stuck_for_a_while},{"refused",refused},{"gone",gone},{"no_acl",no_acl},{"denied",denied}};
    chip.descriptor=descriptor;chip.descriptor_size=sizeof descriptor;chip.vendor=0x0e8d;chip.product=0x3603;
    chip.control=0x40;chip.input_channel=0x41;chip.answer_ms=3;chip.input_id=0x11;
    for(unsigned i=0;argc>1 && i<sizeof all/sizeof all[0];i++)
        if(!strcmp(all[i].name,argv[1])){
            scenario=argv[1];alarm(75);if(all[i].run())return 1;
            CHECK(!chip.cancels && !chip.harm && !chip.wrong_channel && !chip.command_writes);return 0;
        }
    for(unsigned i=0;i<sizeof all/sizeof all[0];i++)puts(all[i].name);
    return argc>1;
}
'''

with tempfile.TemporaryDirectory(prefix="poords4-ds4-rumble-") as temporary:
    root = Path(temporary)
    (root / "dev/usb").mkdir(parents=True)
    (root / "dev/usb/usb.h").write_text("#pragma once\n")
    (root / "dev/usb/usb_ioctl.h").write_text(USB_HEADER)
    for name in ("on", "off", "haptics", "strength", "motors"):
        (root / name).mkdir()
    (root / "on/ds4-rumble").touch()
    (root / "haptics/ds4-rumble").touch()
    (root / "haptics/ds4-haptics").write_text("80\n")
    (root / "strength/ds4-rumble").touch()           # these cases write their own files
    (root / "motors/ds4-rumble").touch()
    (root / "off/ds4-haptics").touch()               # alone it does nothing
    (root / "check.c").write_text(PROGRAM.replace("@RELEASE@", RELEASE), encoding="utf-8")
    cc = os.environ.get("POORDS4_HOST_CC", "gcc")
    extra = os.environ.get("POORDS4_RUMBLE_TEST_CFLAGS", "").split()
    groups, frame, build_error = {}, None, ""
    for name in ("on", "off", "haptics", "strength", "motors"):
        built = subprocess.run([cc, "-std=gnu11", "-O2", "-Wall", "-Wextra", *extra, "-I", str(root), "-I", str(payload),
                                "-DPOORDS4_DATA_DIR=\"%s\"" % (root / name), str(root / "check.c"),
                                "-o", str(root / (name + ".exe")), "-lpthread", "-lm"], capture_output=True, text=True)
        build_error += built.stderr if built.returncode else ""
    if not build_error:
        names = subprocess.run([str(root / "on.exe")], capture_output=True, text=True, check=True).stdout.split()
        # Each case is its own process: the writer runs once per process.
        runs = {n: subprocess.Popen([str(root / ({"off": "off", "haptics": "haptics", "asks": "haptics", "haptics_logged": "haptics", "strength": "strength", "motors": "motors"}.get(n, "on") + ".exe")), n], text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE) for n in names}
        for n, process in runs.items():
            out, err = process.communicate(timeout=90)
            groups[n] = {"compiled": True, "passed": process.returncode == 0, "error": err[-3000:]}
            if "latency_" in out:
                groups[n]["latency_ms"] = out.split()
            if "frame=" in out:
                frame = bytes.fromhex(out.split("frame=")[1].split()[0])
        crc = bool(frame) and len(frame) == 87 and \
            int.from_bytes(frame[83:87], "little") == zlib.crc32(b"\xa2" + frame[9:83])
        groups["report_crc_matches_zlib"] = {"compiled": True, "passed": crc}
    passed = bool(groups) and all(g["passed"] for g in groups.values())
    print(json.dumps({"compiled": not build_error, "passed": passed, "groups": groups, "error": build_error[-4000:],
                      "sources": {n: hashlib.sha256((payload / n).read_bytes()).hexdigest()
                                  for n in ("ds4_bt_writer.h", "ds4_rumble.h", "ds4_haptics.h", "game_rumble_relay.h",
                                            "game_pad_bridge_main.c")},
                      "console_contacted": False, "physical_rumble_verified": False}, indent=2))
sys.exit(0 if passed else 1)
