/* SPDX-License-Identifier: GPL-3.0-or-later */
/* DualShock 4 rumble: the Bluetooth writer. Experimental, off by default.
 *
 * While a PS5 game runs, libScePad accepts vibration for a DualShock 4 and
 * the pad does not move. This writes the pad's own output report 0x11 on the
 * link the console already has to it. The pad stays paired as it is.
 *
 * CREDIT. Adapted from the writer Raid-evel published for PoorDS4 (branch
 * ds4-rumble-0.3.0, commit 1034ddf, GPL-3.0-or-later). Its way to the
 * console's Bluetooth chip was learned from AnyPad PS5 by elmonomalvad0
 * (GPL-3.0-or-later): the chip is a USB device that can be opened beside the
 * system's driver through its ugen node with FreeBSD's USB_FS_* ioctls.
 *
 * Found by Raid-evel on a PS5 on 13.42 (chip 0e8d:3603, DualShock 4
 * 054c:09cc), and used here:
 *  - On that chip the first bulk OUT (0x01) does not take ACL data. It goes to
 *    the OUT numbered like the ACL IN (0x02 with 0x82).
 *  - The report goes out as SET_REPORT (0x52) on the pad's control channel,
 *    with its CRC seeded with 0xA2. As DATA on the channel for input it also
 *    turns the motors, but the pad's speaker loses its sound.
 *
 * Found on a PS5 on 13.60 (chip 1286:2059, DualShock 4 054c:05c4). None of it
 * should be changed without a console to try it on:
 *  - NEVER CANCEL A TRANSFER. When pending reads were stopped once the pad was
 *    found, its input ended in that moment, and no controller connected until a
 *    restart. BossQuickDock by ramalhoboss (GPL-3.0) had the same failure and
 *    names the reason: a transfer cancelled while the USB controller holds it
 *    leaves the system's Bluetooth stuck. So USB_FS_STOP is not used, and the
 *    chip is not closed while something is pending, since that cancels it too. A
 *    read that is no longer wanted ends with the next packet and is not
 *    repeated. No controller was locked out like that since. That this was the
 *    cause is likely, not proven.
 *  - The pad's control channel is not always 0x40. It was 0x41 here, and what is
 *    sent to another one is dropped without a word. So the pad is asked. The
 *    console's own numbers go up with each connection, the pad's begin again: a
 *    channel that was confirmed stays the first guess.
 *  - The pad keeps its audio mode. The third byte of the output report sets it:
 *    0x20 is no microphone, 0xA1 keeps it on (as in hbashton's DS4Windows fork;
 *    no code was taken). The console turns it on by itself, for example when a
 *    headset is plugged in, and the pad then sends longer reports with sound in
 *    them. So it is read again before a report: see "the pad's audio mode".
 *
 * To touch the chip as little as possible (reading it takes packets from the
 * system's own reads, and Raid-evel lost all pads three times, cause unknown):
 *  - Nothing is opened until exactly one DualShock 4 is connected, and only the
 *    chips in btw_chips[] are used.
 *  - The chip is read one packet at a time: to find the pad's link (400 ms and
 *    40 packets at most, three tries), while the pad is asked for its control
 *    channel (mostly a quarter of a second, about three when it does not
 *    answer), and for one packet before a report, ten times a second at most
 *    and only while there is something to write.
 *  - The first time, the writer waits after the reads, after the questions and
 *    after the test vibration. If the pad's input ends there, it stops for
 *    good, and the log tells what came before.
 *  - A report is written when a value changes by 5 % or more, then every
 *    200 ms while a motor turns.
 *  - Nothing is written while the pad sends no input. Packets for a link that
 *    dropped would pile up in the chip, which all controllers share. The
 *    system cannot count these packets, so it cannot hold them back.
 *  - After a failure the chip is not opened again.
 *  - The writer ends, and closes the chip, as soon as the supervisor sees
 *    sleep, shutdown or a stop request.
 *
 * Two more things stay as the console and the pad have set them: the light bar
 * (flag 0x01, motors only), and how often the pad sends input. The low 6 bits
 * of the report's second byte set that interval in ms (Linux,
 * hid-playstation.c). It is measured before the first report and sent back
 * unchanged; 8 is used only when it could not be measured.
 *
 * Threads. A stuck Bluetooth driver must not hold up controller input, so
 * only the writer's thread touches the chip and the main thread never waits
 * for it, except (bounded) at exit. They share the atomics in g_btw. Logging
 * stays on the main thread: the writer queues its lines for
 * ds4_bt_writer_tick().
 */
#ifndef POORDS4_DS4_BT_WRITER_H
#define POORDS4_DS4_BT_WRITER_H

#include <stdint.h>
#include <string.h>
#include <time.h>

#define BTW_FRAME_LEN  87       /* 4 ACL + 4 L2CAP + 1 HID header + 78 report */
#define BTW_ECHO_LEN   12       /* 4 ACL + 4 L2CAP + 4 for the question */
#define BTW_ECHO_ID    0xE7u
#define BTW_ACL_MAX    1100
#define BTW_FLAGS      0x01u    /* motors only: the light bar stays as the console set it */
#define BTW_QUIET      0x20u    /* the pad's audio mode: none */
#define BTW_MICROPHONE 0xA1u    /* and with sound from its microphone */
#define BTW_POLL_US    8000
#define BTW_SERVE_US   2000     /* with a pad to serve: a new value goes out sooner */
#define BTW_STEP       12       /* smaller changes wait for the next repeat */
#define BTW_INTERVAL   8        /* ms, when the pad's own is not known */
#define BTW_PAIRS      3        /* measurements of it wanted */
#define BTW_PAIRS_MS   60       /* and the longest wait for them once the link is known */
#define BTW_PACKETS    40       /* taken from the system in one look, at most */
#define BTW_LAST_MS    100      /* the wait for the last read to end by itself */
#define BTW_HOLD_MS    250      /* the main thread repeats values; silence means stop */
#define BTW_PERIOD_MS  16       /* least time between two reports */
#define BTW_REFRESH_MS 200      /* repeat of an unchanged value */
#define BTW_ZEROS      3        /* reports written to stop the motors */
#define BTW_LOOK_MS    400
#define BTW_LOOKS      3
#define BTW_LOOK_GAP_MS 3000
#define BTW_JOIN_MS    1000     /* the console sets up a pad that has just connected */
#define BTW_CHANNELS   8        /* where the pad's control channel is looked for: 0x40 and up */
#define BTW_ASK_MS     25       /* the wait for one answer of the pad */
#define BTW_ASKS       3        /* questions per channel, one of each kind: see btw_turn */
#define BTW_ROUNDS     2
#define BTW_FIRST      2        /* tries of the likely channel in each: about half of the answers are missed */
#define BTW_DEAD_MS    250      /* nothing more is asked when no input was read for so long and four reports */
#define BTW_SURE       8        /* questions to make sure, */
#define BTW_SURE_MIN   2        /* and the answers wanted */
#define BTW_GROUPS     4        /* start-up vibration: the first group is one pulse, the next two, ... */
#define BTW_PULSE_MS   250      /* on, and as long off */
#define BTW_GROUP_GAP_MS 1500
#define BTW_TEST_LEVEL 255
#define BTW_MODE_AGE_MS 100     /* how long the pad's audio mode counts as known */
#define BTW_SOUND_AGE_MS 250    /* the same with its microphone on */
#define BTW_MODE_MS    100      /* the wait for a report that shows it */
#define BTW_FRESH_MS   50       /* the pad is read only when its input is no older */
#define BTW_MODE_SURE  3        /* reports without sound before the microphone counts as off */
#define BTW_ONLY       0x1000u
#define BTW_MODE_LINES 20       /* changes of it that are logged */
#define BTW_AGAIN_LEVEL 200
#define BTW_AGAIN_MS   200      /* felt when the pad has come back and rumble is ready */
#define BTW_SETTLE_MS  2000     /* does the pad go on after the reads, and after the test? */
#define BTW_ASKED_MS   1000     /* and after the questions? */
#define BTW_GIVE_UP_MS 2000

/* ---- reports and packets: no console calls ---- */

/* CRC-32 (IEEE, reflected), carried on from crc. */
static uint32_t
btw_crc(uint32_t crc, const uint8_t *p, int n)
{
    while (n-- > 0) {
        crc ^= *p++;
        for (int k = 0; k < 8; ++k)
            crc = (crc & 1u) ? UINT32_C(0xEDB88320) ^ (crc >> 1) : crc >> 1;
    }
    return crc;
}

/* One way to send the output report. */
typedef struct {
    uint16_t channel;           /* the pad's L2CAP channel, 0: none */
    uint8_t header;             /* HID header: 0x52 SET_REPORT, 0xA2 DATA */
    uint8_t mode;               /* the pad's audio mode */
    uint8_t flags, more;        /* what the report sets */
} BtwShape;

/* SET_REPORT on the control channel: how the values are sent. */
static BtwShape
btw_shape(unsigned control, uint8_t mode)
{
    return (BtwShape){.channel = (uint16_t)control, .header = 0x52, .mode = mode, .flags = BTW_FLAGS, .more = 0x04};
}

/* The same with every setting as a PS4 sends it to a first DualShock 4
 * (captured by SensePost, 2020), except the light bar: volumes as well, and no
 * microphone. */
static BtwShape
btw_shape_ps4(unsigned control, uint8_t mode)
{
    return (BtwShape){.channel = (uint16_t)control, .header = 0x52, .mode = mode, .flags = 0xF1, .more = 0x44};
}

/* DATA on the pad's input channel, which it opens right after control. It does
 * not confirm these. */
static BtwShape
btw_shape_data(BtwShape shape)
{
    shape.channel++;
    shape.header = 0xA2;
    return shape;
}

/* The head of an ACL packet for one L2CAP packet of length bytes. */
static void
btw_head(uint8_t *pkt, unsigned handle, unsigned channel, unsigned length)
{
    pkt[0] = (uint8_t)handle;                   /* ACL: handle, first packet (0x2000) */
    pkt[1] = (uint8_t)(((handle >> 8) & 0x0Fu) | 0x20u);
    pkt[2] = (uint8_t)(length + 4u);            /* ACL length: with the L2CAP header */
    pkt[3] = 0;
    pkt[4] = (uint8_t)length;
    pkt[5] = 0;
    pkt[6] = (uint8_t)channel;
    pkt[7] = (uint8_t)(channel >> 8);
}

/* The whole ACL packet for one output report 0x11. interval: how often the
 * pad sends input, 1 to 62 ms. */
static void
btw_frame(uint8_t pkt[BTW_FRAME_LEN], unsigned handle, const BtwShape *shape, unsigned interval,
          uint8_t large, uint8_t small)
{
    static const uint8_t seed = 0xA2;           /* the same for both headers */
    uint8_t *rep = pkt + 9;
    memset(pkt, 0, BTW_FRAME_LEN);
    btw_head(pkt, handle, shape->channel, 79);
    pkt[8] = shape->header;
    rep[0] = 0x11;
    rep[1] = (uint8_t)(0xC0u | (interval & 0x3Fu));
    rep[2] = shape->mode;
    rep[3] = shape->flags;
    rep[4] = shape->more;
    rep[6] = small;                             /* on the right */
    rep[7] = large;                             /* on the left */
    if (shape->flags & 0xF0u) {                 /* headphones left, right, microphone, speaker */
        rep[21] = rep[22] = 0x43;
        rep[24] = 0x4F;
        rep[25] = 0x85;
    }
    uint32_t crc = ~btw_crc(btw_crc(UINT32_C(0xFFFFFFFF), &seed, 1), rep, 74);
    for (int i = 0; i < 4; ++i)
        rep[74 + i] = (uint8_t)(crc >> (8 * i));
}

/* L2CAP echo request. Every Bluetooth device answers it. */
static void
btw_echo(uint8_t pkt[BTW_ECHO_LEN], unsigned handle)
{
    memset(pkt, 0, BTW_ECHO_LEN);
    btw_head(pkt, handle, 1, 4);
    pkt[8] = 0x08;
    pkt[9] = BTW_ECHO_ID;
}

/* What one look at the chip's incoming packets showed. */
typedef struct {
    unsigned only;              /* BTW_ONLY | the one link to look at, 0: any */
    int full;                   /* the link that sent a full input report, or -1 */
    int mixed;                  /* more than one link did */
    int minimal;                /* a link that sent report 0x01, only for the log */
    int microphone;             /* a report had sound in it, or was a longer one that has room for it */
    uint8_t mode;               /* the audio mode that is being sent, 0: none yet */
    unsigned packets, other;    /* ACL packets, and HID input of another kind */
    unsigned reports;           /* full input reports */
    /* the last HID input, only for the log: id, length with the HID header, the
     * two bytes that tell what the report holds */
    uint8_t id, holds[2];
    unsigned length;
    /* the pad's input interval, from its own report counter and clock */
    int timed;                  /* count and clock hold an earlier report */
    unsigned count, clock;
    unsigned channel;           /* the console's L2CAP channel its input came on */
    unsigned pairs, interval_us;
    unsigned pace;              /* the last one measured: it is longer once the microphone is on */
    long input_at;              /* when its last input was read */
    uint8_t input_id;           /* and that report's id */
    /* what else the pad sent */
    int echo;                   /* the answer to btw_echo */
    unsigned answers, rejects;  /* to reports on its control channel; "no such channel" */
    unsigned answer_channel;
    uint8_t answer;             /* the last one, 0: taken */
} BtwSeen;

static long
btw_now(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

/* Length of a DualShock 4's full input report with the HID header, or 0. Report
 * 0x11 holds buttons and sticks, the longer ones have room for sound as well. */
static unsigned
btw_full_length(uint8_t id)
{
    if (id < 0x11 || id > 0x19)
        return 0;
    return id == 0x19 ? 548u : 79u + 64u * (id - 0x11u);
}

/* The pad's full input report, whatever its length, has a 6-bit counter that
 * goes up with each report and a 16-bit clock in units of 16/3 us. The system
 * reads the chip too, so most reports are missing here, and the counter tells
 * how many. More than 63 missing make the interval look longer, so the shortest
 * one counts. */
static void
btw_time(BtwSeen *seen, const uint8_t *report)
{
    unsigned count = report[9] >> 2, clock = (unsigned)report[12] | (unsigned)report[13] << 8;
    unsigned units = (clock - seen->clock) & 0xFFFFu, steps = (count - seen->count) & 0x3Fu;
    if (seen->timed && steps && units) {
        unsigned us = units * 16u / 3u / steps;
        if (!seen->pairs || us < seen->interval_us)
            seen->interval_us = us;
        seen->pace = us < 63000u ? us : 63000u;
        seen->pairs++;
    }
    seen->timed = 1;
    seen->count = count;
    seen->clock = clock;
}

/* The interval in whole ms for the pad's output report, 0: not known. */
static unsigned
btw_interval(const BtwSeen *seen)
{
    unsigned ms = (seen->interval_us + 500u) / 1000u;
    if (!seen->pairs || seen->interval_us < 500u)
        return 0;
    return ms > 62u ? 0 : ms;
}

/* Whether one of the pad's full reports belongs to its microphone. On 13.60
 * that was report 0x13 as a rule, and 0x11 with sound and no buttons right after
 * the pad had connected. */
static int
btw_sound(const BtwSeen *seen)
{
    return seen->id > 0x11 || (seen->holds[1] & 0x80u);
}

/* One ACL packet. A DualShock 4 sends report 0x11, 78 bytes long, or one up to
 * 0x19 while its microphone is on. A DualSense sends 0x31. Report 0x01 may come
 * from any device: never written to. */
static void
btw_look(BtwSeen *seen, const uint8_t *p, int n)
{
    seen->packets++;
    if (n < 9)
        return;
    unsigned head = (unsigned)p[0] | (unsigned)p[1] << 8;
    if (((head >> 12) & 3u) == 1u)                      /* the rest of a split packet */
        return;
    int handle = (int)(head & 0x0FFFu);
    unsigned length = (unsigned)p[4] | (unsigned)p[5] << 8;     /* HID header and report */
    unsigned channel = (unsigned)p[6] | (unsigned)p[7] << 8;
    if (seen->only && seen->only != (BTW_ONLY | (unsigned)handle))
        return;
    if (handle == seen->full && channel == 1 && n >= 10) {      /* L2CAP itself */
        if (p[8] == 0x09 && p[9] == BTW_ECHO_ID)
            seen->echo = 1;
        seen->rejects += p[8] == 0x01;
        return;
    }
    if (handle == seen->full && channel >= 0x40u && channel != seen->channel && length == 1 && p[8] < 0x10) {
        seen->answers++;                                /* HID handshake */
        seen->answer_channel = channel;
        seen->answer = p[8];
        return;
    }
    if (n < 10 || p[8] != 0xA1)                         /* not input */
        return;
    seen->id = p[9];
    seen->length = length;
    seen->holds[0] = n > 10 ? p[10] : 0;
    seen->holds[1] = n > 11 ? p[11] : 0;
    if (length && length == btw_full_length(p[9])) {
        if (seen->full >= 0 && seen->full != handle)
            seen->mixed = 1;
        seen->full = handle;
        seen->channel = channel;
        seen->input_at = btw_now();
        seen->input_id = p[9];
        seen->reports++;
        if (btw_sound(seen))
            seen->microphone = 1;
        if (n >= 8 + 79 && (seen->holds[0] & 0x80u))    /* not when it holds sound alone */
            btw_time(seen, p + 9);
    } else if (p[9] == 0x01) {
        seen->minimal = handle;
    } else {
        seen->other++;
    }
}

/* The pad's link after a look, or -1. */
static int
btw_link(const BtwSeen *seen)
{
    return seen->mixed ? -1 : seen->full;
}

/* Which two endpoints of the chip to use, from its configuration
 * descriptor: the ACL IN (first bulk IN) of the first HCI function
 * (interface class e0/01/01, alternate 0, with an interrupt IN and both
 * bulks), and the OUT numbered like it. Returns 0 when there is no such
 * pair: then nothing must be written. */
static int
btw_pick_endpoints(const uint8_t *cfg, int len, uint8_t *ep_in, uint8_t *ep_out)
{
    uint8_t ev = 0, in = 0, out = 0, other[8];
    int off = 0, n_other = 0, functions = 0, inside = 0;
    for (;;) {
        const uint8_t *d = cfg + off;
        int more = off + 2 <= len && d[0] >= 2 && off + d[0] <= len;
        if (!more || (d[1] == 0x04 && d[0] >= 9)) {
            /* an interface ends here: was it a whole HCI function? */
            if (inside && ev && in && out) {
                *ep_in = in;
                if ((out & 0x0Fu) == (in & 0x0Fu)) {
                    *ep_out = out;
                    return 1;
                }
                for (int i = 0; i < n_other; ++i)
                    if (!(other[i] & 0x80u) && (other[i] & 0x0Fu) == (in & 0x0Fu)) {
                        *ep_out = other[i];
                        return 1;
                    }
                return 0;
            }
            if (!more)
                return 0;
            inside = d[5] == 0xE0 && d[6] == 0x01 && d[7] == 0x01 && d[3] == 0 && functions < 4;
            if (inside)
                functions++;
            ev = in = out = 0;
            n_other = 0;
        } else if (d[1] == 0x05 && d[0] >= 7 && inside) {
            uint8_t addr = d[2], kind = d[3] & 3u;
            if (kind == 3 && (addr & 0x80u) && !ev)
                ev = addr;
            else if (kind == 2 && (addr & 0x80u) && !in)
                in = addr;
            else if (kind == 2 && !(addr & 0x80u) && !out)
                out = addr;
            else if (kind == 2 && n_other < 8)
                other[n_other++] = addr;
        }
        off += d[0];
    }
}

/* The chips that may be used, with the endpoints for ACL data. On any other
 * chip, or with other endpoints, nothing is read or written.
 *  0e8d:3603  MediaTek. Reports by Raid-evel (13.42) and AnyPad (10.01).
 *  1286:2059  Marvell/NXP IW620. Descriptor published in an AnyPad fork
 *             (brunocdasilva79-dev); Linux sends ACL data to 0x01 as well.
 * Known and left out: 0e8d:3605 (PS5 Pro). It takes ACL data on 0x0d of its
 * second function, says the Linux patch for it, and nobody tried it here. */
static const struct { uint16_t vendor, product; uint8_t ep_in, ep_out; } btw_chips[] = {
    {0x0e8d, 0x3603, 0x82, 0x02},
    {0x1286, 0x2059, 0x81, 0x01},
};

static int
btw_known_chip(unsigned vendor, unsigned product, uint8_t ep_in, uint8_t ep_out)
{
    for (unsigned i = 0; i < sizeof btw_chips / sizeof btw_chips[0]; ++i)
        if (btw_chips[i].vendor == vendor && btw_chips[i].product == product &&
            btw_chips[i].ep_in == ep_in && btw_chips[i].ep_out == ep_out)
            return 1;
    return 0;
}

/* What the pad was last told. */
typedef struct {
    uint8_t large, small;
    int zeros;                  /* stop reports still owed */
    long wrote;
} BtwMotors;

/* A start, a stop or a step that can be felt. */
static int
btw_step(uint8_t from, uint8_t to)
{
    return !from != !to || from - to >= BTW_STEP || to - from >= BTW_STEP;
}

/* Is a report due? Changes go out at once (16 ms apart at least), the present
 * value is repeated, and a stop is written BTW_ZEROS times: a lost stop would
 * leave a motor turning. */
static int
btw_due(const BtwMotors *m, uint8_t large, uint8_t small, long now)
{
    long since = now - m->wrote;
    if (btw_step(m->large, large) || btw_step(m->small, small))
        return since >= BTW_PERIOD_MS;
    return (large || small || m->zeros > 0) && since >= BTW_REFRESH_MS;
}

static void
btw_wrote(BtwMotors *m, uint8_t large, uint8_t small, long now)
{
    if (large || small)
        m->zeros = BTW_ZEROS;
    else if (m->zeros > 0)
        m->zeros--;
    m->large = large;
    m->small = small;
    m->wrote = now;
}

#if defined(__PROSPERO__) || defined(POORDS4_DS4_RUMBLE_TEST)

#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <dev/usb/usb.h>
#include <dev/usb/usb_ioctl.h>

#define BTW_X_IN    0                   /* one ACL read at a time */
#define BTW_X_OUT   1
#define BTW_XFERS   2
#define BTW_LINES   16u

static struct {
    /* main thread -> writer */
    _Atomic uint32_t pad;               /* the connection to serve, 0: none */
    _Atomic uint32_t value;             /* count << 16 | large << 8 | small */
    _Atomic int silent;                 /* the pad sends nothing: write nothing */
    _Atomic long input_at;              /* when its last sample changed (btw_now), 0: not known */
    _Atomic int quit;
    /* writer -> main thread */
    _Atomic int done;
    _Atomic int serving;                /* what the main thread wants is written */
    _Atomic unsigned line_in, line_out;
    struct { char log[240], screen[80]; } line[BTW_LINES];
    /* main thread only */
    int started;
} g_btw;

/* Writer thread only. */
static struct {
    int fd, dead, out_done, out_errors;
    uint8_t ep_in, ep_out;
    struct usb_fs_endpoint ep[BTW_XFERS];
    void *bufp[BTW_XFERS];
    uint32_t lenp[BTW_XFERS];
    uint8_t buf[BTW_XFERS][BTW_ACL_MAX];
    uint8_t busy[BTW_XFERS];
    BtwSeen *seen;                      /* looks at what is read, NULL: it is dropped */
} g_btw_chip = {.fd = -1};

/* Writer thread: a log line and perhaps a notification for the main thread
 * to put out. Dropped when 16 are waiting. */
static void btw_post(const char *screen, const char *format, ...) __attribute__((format(printf, 2, 3)));
static void
btw_post(const char *screen, const char *format, ...)
{
    unsigned in = g_btw.line_in;
    if (in - g_btw.line_out >= BTW_LINES)
        return;
    va_list ap;
    va_start(ap, format);
    vsnprintf(g_btw.line[in % BTW_LINES].log, sizeof g_btw.line[0].log, format, ap);
    va_end(ap);
    snprintf(g_btw.line[in % BTW_LINES].screen, sizeof g_btw.line[0].screen, "%s", screen ? screen : "");
    g_btw.line_in = in + 1u;
}

/* Main thread, often: puts out what the writer left. */
static void
ds4_bt_writer_tick(void)
{
    while (g_btw.line_out != g_btw.line_in) {
        unsigned out = g_btw.line_out;
        poords4_log("[PoorDS4] DS4 RUMBLE %s\n", g_btw.line[out % BTW_LINES].log);
        if (g_btw.line[out % BTW_LINES].screen[0])
            game_bridge_notify(g_btw.line[out % BTW_LINES].screen);
        g_btw.line_out = out + 1u;
    }
}

/* ---- the chip ---- */

static int
btw_chip_start(int x, int length)
{
    struct usb_fs_start st;
    g_btw_chip.lenp[x] = (uint32_t)length;
    g_btw_chip.ep[x].nFrames = 1;
    g_btw_chip.ep[x].aFrames = 0;
    g_btw_chip.ep[x].status = 0;
    memset(&st, 0, sizeof st);
    st.ep_index = (uint8_t)x;
    if (ioctl(g_btw_chip.fd, USB_FS_START, &st) != 0) {
        int e = errno;
        if (e == ENXIO || e == ENODEV || e == EIO || e == EBADF)
            g_btw_chip.dead = 1;
        return 0;
    }
    g_btw_chip.busy[x] = 1;
    return 1;
}

/* Collects the transfers that finished. Returns whether any had. */
static int
btw_chip_reap(void)
{
    struct usb_fs_complete fin;
    int any = 0;
    for (;;) {
        memset(&fin, 0, sizeof fin);
        if (ioctl(g_btw_chip.fd, USB_FS_COMPLETE, &fin) != 0)
            return any;
        any = 1;
        unsigned x = fin.ep_index;
        if (x >= BTW_XFERS)
            continue;
        g_btw_chip.busy[x] = 0;
        if (x == BTW_X_OUT) {
            if (g_btw_chip.ep[x].status) {
                g_btw_chip.out_errors++;
            } else {
                g_btw_chip.out_errors = 0;
                g_btw_chip.out_done = 1;
            }
            continue;
        }
        if (!g_btw_chip.seen || g_btw_chip.ep[x].status || !g_btw_chip.ep[x].aFrames)
            continue;
        /* a finished read holds whole ACL packets */
        const uint8_t *p = g_btw_chip.buf[x];
        int n = g_btw_chip.lenp[x] > BTW_ACL_MAX ? BTW_ACL_MAX : (int)g_btw_chip.lenp[x];
        for (int off = 0; off + 4 <= n;) {
            int total = 4 + (int)((unsigned)p[off + 2] | (unsigned)p[off + 3] << 8);
            if (off + total > n)
                break;
            btw_look(g_btw_chip.seen, p + off, total);
            off += total;
        }
    }
}

/* Waits up to ms until no transfer is pending. A chip that is gone has none. */
static int
btw_chip_idle(int ms)
{
    long until = btw_now() + ms;
    while (g_btw_chip.fd >= 0 && !g_btw_chip.dead && (g_btw_chip.busy[BTW_X_IN] || g_btw_chip.busy[BTW_X_OUT])) {
        if (btw_chip_reap())
            continue;
        if (btw_now() >= until)
            return 0;
        usleep(1000);
    }
    return 1;
}

/* Only while no transfer is pending: this would cancel it. */
static void
btw_chip_close(void)
{
    struct usb_fs_uninit un;
    if (g_btw_chip.fd < 0)
        return;
    memset(&un, 0, sizeof un);
    (void)ioctl(g_btw_chip.fd, USB_FS_UNINIT, &un);
    close(g_btw_chip.fd);
    g_btw_chip.fd = -1;
}

/* Opens the chip beside the system's driver: the first node that has an HCI
 * function, if it is a chip that is known. Nothing is detached, no command is
 * sent, no credentials are changed and no read is started here. trail tells
 * what each node answered: an errno, "x" when it is another device, or the
 * chip's id with the endpoints found and "?" when it is not known. */
static int
btw_chip_open(char *trail, size_t trail_size)
{
    static const char *const nodes[] = {"0.2", "0.3", "1.2", "0.1"};
    struct usb_fs_init init;
    struct usb_fs_open op;
    size_t used = 0;

    btw_chip_close();
    memset(&g_btw_chip, 0, sizeof g_btw_chip);
    g_btw_chip.fd = -1;
    trail[0] = 0;
    for (unsigned k = 0; k < sizeof nodes / sizeof nodes[0]; ++k) {
        struct usb_gen_descriptor gd;
        struct usb_device_descriptor dd;
        uint8_t cfg[512], id[18] = {0};
        char path[24];
        int n = 0, error = 0;
        snprintf(path, sizeof path, "/dev/ugen%s", nodes[k]);
        int fd = open(path, O_RDWR);
        if (fd >= 0) {
            memset(&gd, 0, sizeof gd);
            gd.ugd_data = cfg;
            gd.ugd_maxlen = sizeof cfg;
            gd.ugd_config_index = 0xFF;         /* the current configuration */
            if (ioctl(fd, USB_GET_FULL_DESC, &gd) == 0)
                n = gd.ugd_actlen < (int)sizeof cfg ? gd.ugd_actlen : (int)sizeof cfg;
            else
                error = errno;
        } else {
            error = errno;
        }
        g_btw_chip.ep_in = g_btw_chip.ep_out = 0;
        if (n && btw_pick_endpoints(cfg, n, &g_btw_chip.ep_in, &g_btw_chip.ep_out)) {
            memset(&dd, 0, sizeof dd);
            if (ioctl(fd, USB_GET_DEVICE_DESC, &dd) == 0)
                memcpy(id, &dd, sizeof dd < sizeof id ? sizeof dd : sizeof id);
            unsigned vendor = (unsigned)id[8] | (unsigned)id[9] << 8;
            unsigned product = (unsigned)id[10] | (unsigned)id[11] << 8;
            int known = btw_known_chip(vendor, product, g_btw_chip.ep_in, g_btw_chip.ep_out);
            used += (size_t)snprintf(trail + used, trail_size - used, "%s=%04x:%04x/%02x/%02x%s", nodes[k],
                                     vendor, product, g_btw_chip.ep_in, g_btw_chip.ep_out, known ? "" : "?");
            if (known)
                g_btw_chip.fd = fd;
            else
                close(fd);
            break;
        }
        if (fd >= 0)
            close(fd);
        if (error)
            used += (size_t)snprintf(trail + used, trail_size - used, "%s=%d ", nodes[k], error);
        else
            used += (size_t)snprintf(trail + used, trail_size - used, "%s=x ", nodes[k]);
        if (used >= trail_size)
            used = trail_size - 1;
    }
    if (g_btw_chip.fd < 0)
        return 0;
    if (used >= trail_size)
        used = trail_size - 1;
    for (int i = 0; i < BTW_XFERS; ++i) {
        g_btw_chip.bufp[i] = g_btw_chip.buf[i];
        g_btw_chip.lenp[i] = BTW_ACL_MAX;
        g_btw_chip.ep[i].ppBuffer = &g_btw_chip.bufp[i];
        g_btw_chip.ep[i].pLength = &g_btw_chip.lenp[i];
        g_btw_chip.ep[i].nFrames = 1;
        g_btw_chip.ep[i].flags = USB_FS_FLAG_SINGLE_SHORT_OK;
    }
    /* A bulk OUT transfer that is a multiple of the packet size must end
     * with a zero-length packet. */
    g_btw_chip.ep[BTW_X_OUT].flags = USB_FS_FLAG_FORCE_SHORT;
    memset(&init, 0, sizeof init);
    init.pEndpoints = g_btw_chip.ep;
    init.ep_index_max = BTW_XFERS;
    if (ioctl(g_btw_chip.fd, USB_FS_INIT, &init) != 0) {
        snprintf(trail + used, trail_size - used, " init=%d", errno);
        btw_chip_close();
        return 0;
    }
    for (int i = 0; i < BTW_XFERS; ++i) {
        memset(&op, 0, sizeof op);
        op.ep_index = (uint8_t)i;
        op.ep_no = i == BTW_X_OUT ? g_btw_chip.ep_out : g_btw_chip.ep_in;
        op.max_bufsize = BTW_ACL_MAX;
        op.max_frames = 1;
        if (ioctl(g_btw_chip.fd, USB_FS_OPEN, &op) != 0) {
            snprintf(trail + used, trail_size - used, " ep%02x=%d", op.ep_no, errno);
            btw_chip_close();
            return 0;
        }
    }
    return 1;
}

/* Reads the chip, one packet at a time, until input reports show the pad's link
 * and its interval, or ms go by. The last read ends with the next packet of any
 * device. When none comes it stays pending, and what it then brings is dropped.
 * Returns 0 when the chip is gone. */
static int
btw_find_pad(int ms, BtwSeen *seen)
{
    long until = btw_now() + ms;
    int found = 0;
    (void)btw_chip_reap();                      /* an earlier read tells nothing about now */
    *seen = (BtwSeen){.full = -1, .minimal = -1};
    g_btw_chip.seen = seen;
    while (!g_btw.quit && !g_btw.silent && !g_btw_chip.dead) {
        long now = btw_now();
        int more = seen->pairs < BTW_PAIRS && seen->packets < BTW_PACKETS && now < until;
        if (!g_btw_chip.busy[BTW_X_IN]) {
            if (!more)
                break;
            (void)btw_chip_start(BTW_X_IN, BTW_ACL_MAX);
        } else if (now >= until + BTW_LAST_MS) {
            break;
        }
        if (!btw_chip_reap())
            usleep(500);
        if (seen->full >= 0 && !found) {
            found = 1;
            if (until > now + BTW_PAIRS_MS)
                until = now + BTW_PAIRS_MS;
        }
    }
    g_btw_chip.seen = NULL;
    return !g_btw_chip.dead;
}

/* Waits until the last packet has left. Returns whether another may follow. */
static int
btw_out_free(void)
{
    long until = btw_now() + 200;
    (void)btw_chip_reap();
    while (g_btw_chip.busy[BTW_X_OUT]) {
        if (btw_now() >= until)
            return 0;
        usleep(500);
        (void)btw_chip_reap();
    }
    return 1;
}

/* Writes one report. Returns 1 when the transfer was started. */
static int
btw_write(int handle, const BtwShape *shape, unsigned interval, uint8_t large, uint8_t small)
{
    if (!btw_out_free())
        return 0;
    btw_frame(g_btw_chip.buf[BTW_X_OUT], (unsigned)handle, shape, interval, large, small);
    return btw_chip_start(BTW_X_OUT, BTW_FRAME_LEN);
}

/* The same in one or two ways. */
static int
btw_write_both(int handle, const BtwShape shape[2], unsigned interval, uint8_t large, uint8_t small)
{
    int written = btw_write(handle, &shape[0], interval, large, small);
    if (shape[1].channel)
        written &= btw_write(handle, &shape[1], interval, large, small);
    return written;
}

/* ---- the pad's control channel ----
 * Each side numbers its own end of a channel, so what comes in does not show
 * the pad's numbers. A DualShock 4 that asks the console for its services first
 * has used up 0x40 for that: in a trace of a first model (linux-bluetooth,
 * January 2014) control was 0x41 and input 0x42. On Raid-evel's console they
 * were 0x40 and 0x41. The pad drops what is sent to any other number. But it
 * confirms each report that reaches its control channel, so it is asked: with
 * a report that leaves the motors off. */

/* Whether the console has turned the pad's microphone on since the mode was
 * read. Nothing may be sent with the old one then, see "the pad's audio mode". */
static int
btw_turned_on(const BtwSeen *seen)
{
    return seen->microphone && seen->mode == BTW_QUIET;
}

/* Whether the pad this began with is still there. The supervisor takes up to
 * half a second to notice that its input has ended, the chip shows it sooner. */
static int
btw_here(const BtwSeen *seen, uint32_t pad)
{
    return !g_btw.quit && !g_btw.silent && !g_btw_chip.dead && g_btw.pad == pad &&
           btw_now() - seen->input_at < BTW_DEAD_MS + (long)(seen->pace / 250u) && !btw_turned_on(seen);
}

/* The chip gives its packets to the reads in the order they were started. The
 * system starts its next one at once, so with one read here both get every
 * second packet. A question right after a read here is answered in the packet
 * that goes to the system, each time when the pad sends as slowly as it does
 * with its microphone on. So this waits for a packet and then, after turns 0, 1
 * or 2, for as many others to go by. */
static void
btw_turn(BtwSeen *seen, uint32_t pad, unsigned turns)
{
    unsigned before = seen->packets, us = seen->pace < 20000u ? seen->pace : 20000u;
    long until = btw_now() + 2 * BTW_ASK_MS;
    while (btw_here(seen, pad) && seen->packets == before && btw_now() < until) {
        if (!g_btw_chip.busy[BTW_X_IN])
            (void)btw_chip_start(BTW_X_IN, BTW_ACL_MAX);
        if (!btw_chip_reap())
            usleep(500);
    }
    if (!g_btw_chip.busy[BTW_X_IN])
        (void)btw_chip_start(BTW_X_IN, BTW_ACL_MAX);
    if (turns)
        usleep(turns * us + us / 4u);
}

/* Reads until the pad has answered, or for BTW_ASK_MS. The system reads as
 * well and gets some of the answers. */
static int
btw_answered(BtwSeen *seen, uint32_t pad)
{
    unsigned before = seen->answers;
    int echo = seen->echo;
    long until = btw_now() + BTW_ASK_MS;
    while (btw_here(seen, pad) && btw_now() < until) {
        if (!g_btw_chip.busy[BTW_X_IN])
            (void)btw_chip_start(BTW_X_IN, BTW_ACL_MAX);
        if (!btw_chip_reap())
            usleep(500);
        if (seen->answers != before || seen->echo != echo)
            return 1;
    }
    return 0;
}

/* Sends a report with the motors off up to asks times, until the pad has
 * confirmed wanted of them. */
static int
btw_ask(int handle, const BtwShape *shape, unsigned interval, BtwSeen *seen, uint32_t pad, int asks, int wanted)
{
    for (int i = 0; wanted > 0 && i < asks; ++i) {
        btw_turn(seen, pad, (unsigned)(i + 1) % 3u);
        if (!btw_here(seen, pad))
            break;
        if (btw_write(handle, shape, interval, 0, 0) && btw_answered(seen, pad))
            wanted--;
    }
    return wanted <= 0;
}

/* The most likely one: the one that a pad confirmed earlier in this run. Then
 * the number before its input's, as long as the console has not counted on. */
static unsigned
btw_likely(const BtwSeen *seen, unsigned known)
{
    return known ? known : seen->channel == 0x41u ? 0x40u : 0x41u;
}

/* The pad's control channel, or 0 when it confirms nothing. seen comes from
 * btw_find_pad. The console asks the pad things as well, once a second at most,
 * so one answer is not enough. */
static unsigned
btw_find_control(int handle, uint8_t mode, unsigned interval, BtwSeen *seen, uint32_t pad, unsigned known)
{
    unsigned first = btw_likely(seen, known);
    unsigned found = 0;
    g_btw_chip.seen = seen;
    seen->input_at = btw_now();
    for (int i = 0; i < BTW_ASKS && !seen->echo && btw_here(seen, pad) && btw_out_free(); ++i) {
        btw_turn(seen, pad, (unsigned)(i + 1) % 3u);
        if (!btw_here(seen, pad))
            break;
        btw_echo(g_btw_chip.buf[BTW_X_OUT], (unsigned)handle);
        if (btw_chip_start(BTW_X_OUT, BTW_ECHO_LEN))
            (void)btw_answered(seen, pad);
    }
    for (int round = 0; round < BTW_ROUNDS && !found; ++round)
        for (unsigned i = 0; i < BTW_FIRST + BTW_CHANNELS && !found && btw_here(seen, pad); ++i) {
            BtwShape shape = btw_shape(i < BTW_FIRST ? first : 0x40u + i - BTW_FIRST, mode);
            if ((i < BTW_FIRST || shape.channel != first) &&
                btw_ask(handle, &shape, interval, seen, pad, BTW_ASKS, 1) &&
                btw_ask(handle, &shape, interval, seen, pad, BTW_SURE, BTW_SURE_MIN))
                found = shape.channel;
        }
    return found;
}

/* How to send values to this pad (serve), and what the start-up test tries:
 * group[i] is felt as i + 1 pulses in a row. That is one pulse in the way that
 * will be used, unless the pad confirmed nothing. known is the channel that was
 * confirmed last. Returns the number of groups, or 0 when the pad's input ended
 * or its microphone was turned on meanwhile. */
static int
btw_learn(int handle, uint8_t mode, unsigned interval, BtwSeen *seen, uint32_t pad, BtwShape serve[2],
          BtwShape group[BTW_GROUPS][2], unsigned *known)
{
    long began = btw_now(), until;
    seen->timed = 0;                            /* the counter may have gone round since the look */
    unsigned control = btw_find_control(handle, mode, interval, seen, pad, *known);
    int here;
    int answer = control ? seen->answer : -1, answer_ps4 = -1, groups;
    memset(group, 0, BTW_GROUPS * sizeof group[0]);
    memset(serve, 0, 2 * sizeof serve[0]);
    if (control) {
        BtwShape ps4 = btw_shape_ps4(control, mode);
        serve[0] = btw_shape(control, mode);
        if (answer) {                           /* it refuses the short form */
            if (btw_ask(handle, &ps4, interval, seen, pad, BTW_SURE, 1))
                answer_ps4 = seen->answer;
            if (!answer_ps4)
                serve[0] = ps4;
            else                                /* and that one too */
                serve[1] = btw_shape_data(serve[0]);
        }
        memcpy(group[0], serve, sizeof group[0]);
        groups = 1;
        *known = control;
    } else {
        /* Not a word from it: every likely pair of channels, in both ways that
         * a report can be sent. */
        for (groups = 0; groups < BTW_GROUPS; ++groups) {
            group[groups][0] = btw_shape(0x40u + (unsigned)groups, mode);
            group[groups][1] = btw_shape_data(group[groups][0]);
        }
        serve[0] = btw_shape(btw_likely(seen, *known), mode);
        serve[1] = btw_shape_data(serve[0]);
    }
    here = btw_here(seen, pad);
    g_btw_chip.seen = NULL;                     /* the last read ends with the next packet */
    for (until = btw_now() + BTW_LAST_MS; g_btw_chip.busy[BTW_X_IN] && !g_btw_chip.dead && btw_now() < until;)
        if (!btw_chip_reap())
            usleep(500);
    btw_post(NULL, "control=0x%x answer=%d answer_ps4=%d answers=%u from=0x%x echo=%d rejects=%u "
             "id=0x%02x here=%d serving=0x%x/0x%x mode=0x%02x flags=0x%02x ms=%ld",
             control, answer, answer_ps4, seen->answers, seen->answer_channel, seen->echo, seen->rejects,
             seen->input_id, here, serve[0].channel, serve[1].channel, serve[0].mode, serve[0].flags,
             btw_now() - began);
    return here ? groups : 0;
}

/* ---- the pad's audio mode ----
 * Each report carries it, and the console changes it by itself. A report with
 * the old mode turns it back. Twice the pad's input ended when that happened,
 * until the pad connected again; it went on when the mode had been read before
 * the report. That this is the reason is likely, not proven. So one packet of
 * the pad is read shortly before a report. That happens only while there is
 * something to write: a build of Raid-evel's read the chip on a timer, and in
 * one session with it the console lost every pad. */

/* Whether it has to be read again. The other way round, a report that leaves the
 * microphone on for a moment, is not known to do harm. */
static int
btw_mode_old(uint8_t mode, long age)
{
    return age >= (mode == BTW_QUIET ? BTW_MODE_AGE_MS : BTW_SOUND_AGE_MS);
}

/* Whether the pad's next packet is about to come, as far as the supervisor
 * knows. Without one the read would stay pending, and it would take the first
 * packet of the next pad that connects. */
static int
btw_fresh(void)
{
    long at = g_btw.input_at;
    return !at || btw_now() - at < BTW_FRESH_MS;
}

/* The pad's audio mode now, or -1 when its link sent nothing. */
static int
btw_mode_now(int handle, uint8_t mode)
{
    BtwSeen seen = {.only = BTW_ONLY | (unsigned)handle, .full = -1, .minimal = -1};
    unsigned wanted = mode == BTW_QUIET ? 1u : BTW_MODE_SURE;
    long until = btw_now() + BTW_MODE_MS;
    (void)btw_chip_reap();
    g_btw_chip.seen = &seen;
    while (!g_btw.quit && !g_btw.silent && !g_btw_chip.dead && !seen.microphone && seen.reports < wanted &&
           btw_now() < until) {
        if (!g_btw_chip.busy[BTW_X_IN])
            (void)btw_chip_start(BTW_X_IN, BTW_ACL_MAX);
        if (!btw_chip_reap())
            usleep(500);
    }
    g_btw_chip.seen = NULL;
    if (!seen.reports)
        return -1;
    return seen.microphone ? BTW_MICROPHONE : seen.reports < wanted ? mode : BTW_QUIET;
}

/* ---- the writer ---- */

static void *
btw_thread(void *unused)
{
    static const char lost[] = "PoorDS4: DualShock 4 rumble stopped";
    BtwMotors motors = {0};
    BtwSeen seen;
    uint32_t pad = 0, last = g_btw.value;
    int handle = -1, looks = 0, tested = 0, groups = 0, group = 0;
    enum { SERVING, AFTER_READS, AFTER_ASKING, TEST, AFTER_TEST } stage = SERVING;
    BtwShape shape[2] = {{0}}, serve[2] = {{0}}, tries[BTW_GROUPS][2];
    unsigned interval = BTW_INTERVAL, own = 0, known = 0;
    uint8_t mode = BTW_QUIET;
    long t_value = 0, t_look = 0, t_fail = 0, t_stage = 0, t_written = 0, t_mode = 0, t_again = 0;
    int silent = 0, changes = 0;
    unsigned long written = 0, failed = 0;
    char trail[96];
    (void)unused;

    while (!g_btw.quit) {
        usleep(handle >= 0 ? BTW_SERVE_US : BTW_POLL_US);
        long now = btw_now();
        uint32_t want = g_btw.pad, value = g_btw.value;
        uint8_t large = 0, small = 0;

        if (stage != SERVING && (g_btw.silent || want != pad)) {
            if (want != pad)
                handle = -1;                    /* the old link may be gone: not a word to it */
            btw_post("PoorDS4: DualShock 4 stopped answering, rumble is off",
                     "writer stopped: the pad's input ended after %s written=%lu failed=%lu",
                     stage == AFTER_READS ? "the chip was read" :
                     stage == AFTER_ASKING ? "the search for its control channel" : "test reports",
                     written, failed);
            break;
        }
        if (want != pad) {                      /* the pad left, or came back */
            /* A new number means that the old link may be gone: not a word to it. */
            if (handle >= 0 && !want && !g_btw.silent && (motors.large || motors.small))
                (void)btw_write_both(handle, shape, interval, 0, 0);
            motors = (BtwMotors){0};
            pad = want;
            handle = -1;
            looks = 0;
            t_look = now + BTW_JOIN_MS;
        }
        if (value != last) {
            last = value;
            t_value = now;
        }

        if (pad && handle < 0 && looks < BTW_LOOKS && now >= t_look && !g_btw.silent) {
            if (g_btw_chip.fd < 0) {
                if (!btw_chip_open(trail, sizeof trail)) {
                    btw_post("PoorDS4: DualShock 4 rumble is not available",
                             "writer stopped: Bluetooth chip not opened, nodes %s", trail);
                    break;
                }
                btw_post(NULL, "chip open nodes %s", trail);
            }
            looks++;
            if (!btw_find_pad(BTW_LOOK_MS, &seen)) {
                btw_post(lost, "writer stopped: the chip is gone");
                break;
            }
            now = btw_now();
            t_look = now + BTW_LOOK_GAP_MS;
            handle = btw_link(&seen);
            seen.mode = mode = seen.microphone ? BTW_MICROPHONE : BTW_QUIET;
            /* With its microphone on the pad sends as often as there is sound.
             * 0 leaves the interval as it is. */
            own = seen.microphone ? 0 : btw_interval(&seen);
            interval = seen.microphone ? 0 : own ? own : BTW_INTERVAL;
            if (handle >= 0)
                seen.only = BTW_ONLY | (unsigned)handle;
            t_mode = now;
            btw_post(handle < 0 && looks == BTW_LOOKS && !tested ?
                     "PoorDS4: DualShock 4 not found for rumble" : NULL,
                     "look=%d link=0x%03x full=%d minimal=%d mixed=%d packets=%u other=%u id=0x%02x "
                     "length=%u holds=%02x%02x channel=0x%x interval_us=%u pairs=%u interval_sent=%u "
                     "mode_sent=0x%02x pending=%d",
                     looks, (unsigned)handle & 0xFFFFu, seen.full, seen.minimal, seen.mixed,
                     seen.packets, seen.other, seen.id, seen.length, seen.holds[0], seen.holds[1],
                     seen.channel, seen.interval_us, seen.pairs, interval, mode, g_btw_chip.busy[BTW_X_IN]);
            if (handle >= 0 && !tested) {
                stage = AFTER_READS;
                t_stage = now + BTW_SETTLE_MS;
            } else if (handle >= 0) {
                if (btw_learn(handle, mode, interval, &seen, pad, serve, tries, &known)) {
                    t_again = btw_now() + BTW_AGAIN_MS;     /* it ends with a stop, whatever the pad was doing */
                } else {
                    handle = -1;                /* look again */
                    if (btw_turned_on(&seen))
                        t_look = looks = 0;
                }
                memcpy(shape, serve, sizeof shape);
                continue;
            }
        }
        g_btw.serving = handle >= 0 && stage == SERVING;
        if (handle < 0)
            continue;
        if (g_btw.silent) {
            if (!silent)
                btw_post(NULL, "silent pad: written=%lu last=%ldms ago value=%u/%u mode=0x%02x interval=%u",
                         written, now - t_written, motors.large, motors.small, mode, interval);
            silent = 1;
            (void)btw_chip_reap();
            continue;
        }
        silent = 0;

        /* Once per run: the pad goes on after the reads and after the search for
         * its control channel, it is given vibrations to feel, and it goes on
         * after that. */
        if (stage == AFTER_READS && now >= t_stage) {
            btw_post(NULL, "the pad goes on after the reads");
            stage = AFTER_ASKING;
            groups = btw_learn(handle, mode, interval, &seen, pad, serve, tries, &known);
            if (!groups && btw_turned_on(&seen)) {
                stage = SERVING;                /* from the start, with the new mode */
                handle = -1;
                t_look = looks = 0;
                continue;
            }
            if (!groups) {
                btw_post("PoorDS4: DualShock 4 stopped answering, rumble is off",
                         "writer stopped: no input during the search for its control channel");
                break;
            }
            t_stage = btw_now() + BTW_ASKED_MS;
            continue;
        }
        if (stage == AFTER_ASKING && now >= t_stage) {
            btw_post(NULL, "the pad goes on after that; test vibration, groups=%d", groups);
            stage = TEST;
            t_stage = now;
            group = 0;
            memcpy(shape, tries[0], sizeof shape);
        }
        if (stage == TEST) {
            long at = now - t_stage, length = 2L * BTW_PULSE_MS * (group + 1);
            if (at < length) {
                if (at % (2 * BTW_PULSE_MS) < BTW_PULSE_MS)
                    large = small = BTW_TEST_LEVEL;
            } else if (at >= length + BTW_GROUP_GAP_MS && !motors.large && !motors.small && !motors.zeros) {
                (void)btw_chip_reap();
                if (!g_btw_chip.out_done) {
                    btw_post("PoorDS4: DualShock 4 rumble is not available",
                             "writer stopped: the chip took no report written=%lu failed=%lu", written, failed);
                    break;
                }
                t_stage = now;
                if (++group < groups) {
                    memcpy(shape, tries[group], sizeof shape);
                } else {
                    stage = AFTER_TEST;
                    t_stage += BTW_SETTLE_MS;
                    memcpy(shape, serve, sizeof shape);
                }
            }
        } else if (stage == AFTER_TEST) {
            if (now >= t_stage) {
                stage = SERVING;
                tested = 1;
                /* The chip took the reports. Only the user knows whether the pad moved. */
                btw_post(groups > 1 ? "PoorDS4: rumble test over. How many vibrations in a row did you feel?" :
                                      "PoorDS4: DualShock 4 rumble is ready",
                         "writer test done, the pad goes on link=0x%03x test_reports=%lu failed=%lu",
                         (unsigned)handle, written, failed);
            }
        } else if (stage != SERVING) {
            /* nothing is written yet */
        } else if (now - t_value < BTW_HOLD_MS) {
            large = (uint8_t)(value >> 8);
            small = (uint8_t)value;
        }
        if (stage == SERVING && now < t_again && large < BTW_AGAIN_LEVEL)
            large = BTW_AGAIN_LEVEL;            /* the pad has come back, and this works */

        if (!btw_due(&motors, large, small, now)) {
            (void)btw_chip_reap();
            continue;
        }
        if (btw_mode_old(mode, now - t_mode)) {
            int present = btw_fresh() ? btw_mode_now(handle, mode) : -1;
            if (g_btw_chip.dead || (present < 0 && !large && !small && !btw_fresh()))
                present = mode;                 /* the write below finds out; a motor must stop */
            if (present < 0)
                continue;                       /* its input has ended, or is late */
            now = t_mode = btw_now();
            if (present != mode) {
                if (changes++ < BTW_MODE_LINES)
                    btw_post(NULL, "audio mode changed from 0x%02x to 0x%02x written=%lu last=%ldms ago",
                             mode, (unsigned)present, written, now - t_written);
                mode = (uint8_t)present;
                interval = mode == BTW_QUIET ? own : 0;
                for (int i = 0; i < 2; ++i) {
                    shape[i].mode = serve[i].mode = mode;
                    for (int k = 0; k < BTW_GROUPS; ++k)
                        tries[k][i].mode = mode;
                }
            }
        }
        if (btw_write_both(handle, shape, interval, large, small)) {
            written++;
            t_written = btw_now();
            btw_wrote(&motors, large, small, now);
            if (g_btw_chip.out_errors < 10) {
                t_fail = 0;
                continue;
            }
        } else {
            failed++;
        }
        if (!t_fail)
            t_fail = now;
        if (g_btw_chip.dead || g_btw_chip.out_errors >= 10 || btw_now() - t_fail >= BTW_GIVE_UP_MS) {
            btw_post(lost, "writer stopped: reports not taken written=%lu failed=%lu errors=%d dead=%d",
                     written, failed, g_btw_chip.out_errors, g_btw_chip.dead);
            break;
        }
    }
    /* Never leave a motor turning. */
    if (g_btw_chip.fd >= 0 && !g_btw_chip.dead && handle >= 0 && !g_btw.silent && (motors.large || motors.small))
        for (int i = 0; i < 2; ++i)
            (void)btw_write_both(handle, shape, interval, 0, 0);
    /* The close would cancel what is pending, so it waits for that, until
     * PoorDS4 ends if it must. Then only the end of the process is left. */
    int idle = btw_chip_idle(200);
    if (!idle)
        btw_post(NULL, "chip kept open: pending read=%d report=%d",
                 g_btw_chip.busy[BTW_X_IN], g_btw_chip.busy[BTW_X_OUT]);
    while (!idle && !g_btw.quit)
        idle = btw_chip_idle(50);
    if (idle || btw_chip_idle(800))
        btw_chip_close();
    btw_post(NULL, "writer closed=%d written=%lu failed=%lu", g_btw_chip.fd < 0, written, failed);
    g_btw.done = 1;
    return NULL;
}

/* Main thread, once. Returns 1 when the writer runs. On 0 PoorDS4 goes on
 * exactly as without it. */
static int
ds4_bt_writer_start(void)
{
    pthread_t thread;
    if (g_btw.started)
        return 1;
    if (pthread_create(&thread, NULL, btw_thread, NULL) != 0)
        return 0;
    (void)pthread_detach(thread);
    g_btw.started = 1;
    return 1;
}

/* Main thread: which connection to serve. A new number makes the writer look
 * for the pad's link again; 0 stops it from writing at all. */
static void
ds4_bt_writer_pad(uint32_t connection)
{
    g_btw.pad = connection;
}

/* Main thread: whether the pad has stopped sending input. */
static void
ds4_bt_writer_silent(int silent)
{
    g_btw.silent = silent;
}

/* Main thread: whether the pad's sample has changed since the last call. Not
 * known when it is hardly looked at, as outside of a game. */
static void
ds4_bt_writer_input(int known, int changed)
{
    if (!known)
        g_btw.input_at = 0;
    else if (changed || !g_btw.input_at)
        g_btw.input_at = btw_now();
}

/* Main thread, at least every BTW_HOLD_MS while a motor should turn. */
static void
ds4_bt_writer_feed(uint8_t large, uint8_t small)
{
    uint32_t count = (g_btw.value >> 16) + 1u;
    g_btw.value = count << 16 | (uint32_t)large << 8 | small;
}

/* Main thread: asks the writer to stop the motors and close the chip. */
static void
ds4_bt_writer_quit(void)
{
    g_btw.quit = 1;
}

/* Main thread, at exit: waits for that, 1.5 s at most. */
static void
ds4_bt_writer_stop(void)
{
    if (!g_btw.started)
        return;
    ds4_bt_writer_quit();
    for (int i = 0; i < 300 && !g_btw.done; ++i)
        usleep(5000);
    ds4_bt_writer_tick();
    if (!g_btw.done)
        poords4_log("[PoorDS4] DS4 RUMBLE writer did not stop in time\n");
}

#endif
#endif
