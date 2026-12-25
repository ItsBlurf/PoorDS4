/* SPDX-License-Identifier: GPL-3.0-or-later */
/* DualShock 4 rumble: the main thread's side. Included once, by the
 * supervisor. Off unless /data/poords4/ds4-rumble exists when PoorDS4 starts.
 *
 * The values are the ones a game gives scePadSetVibration. The existing
 * relay takes them from the game every 33 ms, sends them to the reader and
 * decides what is valid: menus, reconnects, failures and session ends. It is
 * unchanged. Here the same record is only read, on every turn of the session
 * loop (about 8 ms), so that a pad reacts sooner, and used only while the
 * relay's route is good.
 *
 * With /data/poords4/ds4-haptics as well, the game's haptic audio is turned
 * into motor values too (ds4_haptics.h), and the stronger of both counts. The
 * audio does not tell whose pad it is for, so this needs the DualShock 4 to
 * be the game's only pad. Some games play it only for a pad with haptics; as
 * long as this pad is served, they are told that it has them.
 *
 * That file may hold a strength from 0 to 100, for ordinary vibration too. It
 * can be changed at any time, and the console's screen shows what counts.
 *
 * With the word test in it, both motors are run at nine values each while a
 * game is open, for the player to count those that can be felt. */
#ifndef POORDS4_DS4_RUMBLE_H
#define POORDS4_DS4_RUMBLE_H

#include "ds4_bt_writer.h"
#include "ds4_haptics.h"
#include "game_rumble_relay.h"

#define DS4_RUMBLE_FILE     POORDS4_DATA_DIR "/ds4-rumble"
#define DS4_RUMBLE_CHECK_MS 250u
#define DS4_RUMBLE_SILENT_MS 200u       /* a pad normally sends every few ms */
#define DS4_HAPTICS_LOG_MS  10000u
#define DS4_HAPTICS_FILE_MS 1000u       /* how often the strength is read */
#define DS4_HAPTICS_USUAL   25          /* the strength without a number in the file */
#define DS4_HAPTICS_SAMPLE_MS 300u      /* a new strength is felt for so long, */
#define DS4_HAPTICS_SAMPLE  255u        /* the most that a strength gives */
#define DS4_HAPTICS_TEST    (-2)        /* the word test instead of a number */
#define DS4_MOTORS_READ_MS  3000        /* before each half of the motor test: time to read */
#define DS4_MOTORS_ON_MS    1200        /* each vibration of it, */
#define DS4_MOTORS_REST_MS  800         /* and the pause after it */
#define DS4_MOTORS_VALUES   9u
#define DS4_RUMBLE_LOST_MS  1000u       /* after this its link may be another one */
#define DS4_RUMBLE_PULSE_NS UINT64_C(40000000)      /* a pulse too short to be seen lasts this long */
#define DS4_RUMBLE_KEEP_NS  UINT64_C(250000000)     /* a value lasts so long when it cannot be read */
#define DS4_RUMBLE_HUNG_NS  UINT64_C(750000000)     /* the reader owes the relay an answer */

/* Whether the served connection is a DualShock 4 at all. When a player goes on
 * with a DualSense, the reader's handle for that player shows it in the same
 * place. The reader compares before it carries out a command. */
enum { DS4_RUMBLE_REFUSED = -2, DS4_RUMBLE_OTHER, DS4_RUMBLE_UNKNOWN, DS4_RUMBLE_KNOWN };

/* The motor test. */
typedef struct {
    int wanted, done;           /* asked for, and over until the file says something else */
    int step;                   /* 1 to 18, 0: not running */
    uint64_t began;             /* may be still to come */
} Ds4Motors;

/* The DualShock 4 connection served by the writer. The writer can only tell
 * the pad's link by its input, so a connection is taken up only while it is
 * the only one. It is kept when another DualShock 4 joins later. */
typedef struct {
    int on, slot;               /* reader slot, -1: none */
    uint64_t session, epoch;
    uint32_t pad, last;         /* its number for the writer, and the last one given */
    int kind;                   /* DS4_RUMBLE_KNOWN: a DualShock 4 */
    uint64_t answered;          /* the last command looked at for that */
    int asked;                  /* one was sent here, */
    uint64_t ask_at;            /* and when to send the next */
    int session_on, relay_busy; /* a game's relay sends commands too, and waits for an answer */
    unsigned connected;
    uint64_t next_check;
    pid_t reader_pid;
    intptr_t reader_args;
    uint64_t input, input_at;   /* the time stamp of its last sample, and when it changed */
    unsigned inputs;            /* how often that was seen, 2 at most */
    uint8_t count;              /* its connection count: the reader's epoch follows it */
    int silent;
    /* the game's vibration request */
    uint64_t generation, seen;  /* the last one looked at */
    uint64_t read_at, pulse_until, owed, owed_since;
    uint8_t large, small;
    int route_failed;
    /* since the session began */
    unsigned starts;
    uint8_t moving, top_large, top_small;
    unsigned slowest_us;        /* longest turn of ds4_rumble_feed */
    /* the game's haptic audio */
    int haptics;                /* switched on */
    unsigned strength;          /* 0 to 100, for all vibration while they are on */
    int strength_seen;          /* the one in the file at the last look */
    uint64_t strength_look, sample_until;
    HapPort port[POORDS4_HAPTIC_PORTS];
    int haptics_state;          /* last one logged */
    uint8_t top_haptic[2], recent_haptic[2];
    pid_t told_pid;             /* the game that was told of a pad with haptics, 0: none */
    intptr_t told_args;
    uint64_t haptics_log;       /* when to log their strength next */
    uint32_t logged_blocks;
    uint8_t recent_plain[2];    /* the game's own values since the last log line */
    Ds4Motors motors;
} Ds4Rumble;

static Ds4Rumble g_ds4_rumble = {.slot = -1};

/* mask: the reader slots with a connected DualShock 4. Returns 1 when the
 * served connection changed. */
static int
ds4_rumble_choose(Ds4Rumble *r, const PoorDS4RumbleStatus source[POORDS4_MAX_SLOTS], unsigned mask)
{
    int only = -1;
    r->connected = 0;
    for (int i = 0; i < (int)POORDS4_MAX_SLOTS; ++i)
        if (mask & (1u << i)) {
            r->connected++;
            only = i;
        }
    if (r->slot >= 0 && (mask & (1u << r->slot)) &&
        source[r->slot].session == r->session && source[r->slot].epoch == r->epoch)
        return 0;
    r->kind = DS4_RUMBLE_UNKNOWN;
    r->asked = 0;
    r->ask_at = 0;
    if (r->connected != 1) {
        int had = r->slot >= 0;
        r->slot = -1;
        r->pad = 0;
        return had;
    }
    r->slot = only;
    r->session = source[only].session;
    r->epoch = source[only].epoch;
    r->answered = source[only].observed;
    r->inputs = 0;
    r->silent = 0;
    if (++r->last == 0)
        r->last = 1;
    r->pad = r->last;
    return 1;
}

/* One sample of the served pad. A pad that stops sending has dropped off or is
 * about to. Returns 1 when it came back after so long that its link must be
 * looked for again. Time stamps that never change say nothing. */
static int
ds4_rumble_input(Ds4Rumble *r, uint64_t stamp, uint64_t now)
{
    uint64_t quiet = now - r->input_at;
    int was_silent = r->silent;
    if (!r->inputs || stamp != r->input) {
        if (r->inputs < 2)
            r->inputs++;
        r->input = stamp;
        r->input_at = now;
        r->silent = 0;
        return was_silent && quiet >= DS4_RUMBLE_LOST_MS;
    }
    r->silent = r->inputs >= 2 && quiet >= DS4_RUMBLE_SILENT_MS;
    return 0;
}

/* What the reader said about the commands since the pad was taken up. */
static void
ds4_rumble_kind(Ds4Rumble *r, const PoorDS4RumbleStatus *source)
{
    if (source->observed > r->answered) {
        r->answered = source->observed;
        r->asked = 0;
        r->kind = source->rejection == 2 ? DS4_RUMBLE_OTHER :
                  source->rejection ? DS4_RUMBLE_UNKNOWN : DS4_RUMBLE_KNOWN;
    }
    if (r->kind == DS4_RUMBLE_UNKNOWN && source->quarantined)
        r->kind = DS4_RUMBLE_REFUSED;   /* it takes none any more */
}

/* The relay's route for the served pad while it may move its motors. */
static const PoorDS4GameRumbleRelay *
ds4_rumble_route(Ds4Rumble *r, const PoorDS4GameRumbleRelay *routes, uint64_t now)
{
    if (!routes || r->slot < 0)
        return NULL;
    for (unsigned i = 0; i < POORDS4_MAX_SLOTS; ++i) {
        const PoorDS4GameRumbleRelay *route = &routes[i];
        if ((int)route->source_slot != r->slot || route->session != r->session || route->epoch != r->epoch)
            continue;
        if (route->failed)
            r->route_failed = 1;
        if (!route->enabled || route->failed || route->muted)
            continue;
        /* The relay sends again every 250 ms and the reader answers. When it
         * hangs, its own output ends within a second, and so does this. */
        if (!route->pending || route->sent != r->owed) {
            r->owed = route->pending ? route->sent : 0;
            r->owed_since = now;
        }
        if (now - r->owed_since > DS4_RUMBLE_HUNG_NS)
            continue;
        return route;
    }
    return NULL;
}

/* The relay's route for the served pad where haptic audio is concerned. It
 * may have failed: that is about the console's own vibration call, which the
 * writer does not use. */
static const PoorDS4GameRumbleRelay *
ds4_rumble_haptic_route(const Ds4Rumble *r, const PoorDS4GameRumbleRelay *routes)
{
    for (unsigned i = 0; routes && r->slot >= 0 && i < POORDS4_MAX_SLOTS; ++i)
        if ((int)routes[i].source_slot == r->slot && routes[i].generation &&
            routes[i].session == r->session && routes[i].epoch == r->epoch)
            return &routes[i];
    return NULL;
}

/* Whether that player's pad is the only one the game has. */
static int
ds4_rumble_alone(const PoorDS4GameBridgeStatus *status, unsigned slot)
{
    unsigned others = 0;
    for (unsigned i = 0; i < POORDS4_MAX_SLOTS; ++i)
        others += i != slot && status->slots[i].active;
    return slot < POORDS4_MAX_SLOTS && status->slots[slot].active && !others;
}

/* The first number in the file's text, 100 if it is higher, -1 without one,
 * or DS4_HAPTICS_TEST for the word test. Some editors write a mark in front,
 * or two bytes for each character. */
static int
ds4_rumble_number(const char *text, size_t size)
{
    int value = -1;
    const char *word = "test";
    unsigned found = 0;
    for (size_t i = 0; i < size && found < 4; ++i)
        if (text[i])
            found = (text[i] | 32) == word[found] ? found + 1 : (text[i] | 32) == 't';
    if (found == 4)
        return DS4_HAPTICS_TEST;
    for (size_t i = 0; i < size; ++i) {
        if (text[i] >= '0' && text[i] <= '9')
            value = (value < 0 ? 0 : value) * 10 + (text[i] - '0');
        else if (text[i] && value >= 0)
            break;
        if (value > 100)
            value = 100;
    }
    return value;
}

/* Whether a file of that name is meant: ds4-haptics in capital or small
 * letters, with any or no sign between the words, and perhaps .txt. */
static int
ds4_rumble_haptics_name(const char *name)
{
    const char *want = "ds4haptics";
    for (; *name && *want; ++name) {
        char c = *name >= 'A' && *name <= 'Z' ? (char)(*name + 32) : *name;
        if (c == *want)
            want++;
        else if (c != '-' && c != '_' && c != ' ')
            return 0;
    }
    while (*name == ' ')
        name++;
    return !*want && (!*name || !strcmp(name, ".txt") || !strcmp(name, ".TXT"));
}

/* What the game wants of the served pad's motors, from its last request.
 * read: whether command and published could be read this time. */
static void
ds4_rumble_request(Ds4Rumble *r, const PoorDS4GameRumbleRelay *route, int read,
                   const PoorDS4GameOutputCommand *command, uint64_t published, uint64_t now)
{
    if (!route) {
        r->large = r->small = 0;
        r->pulse_until = 0;
        return;
    }
    if (!read) {
        if (now - r->read_at > DS4_RUMBLE_KEEP_NS)
            r->large = r->small = 0;
        return;
    }
    r->read_at = now;
    if (r->generation != route->generation) {
        r->generation = route->generation;
        r->large = r->small = 0;
        r->pulse_until = 0;
    }
    if (published && published != r->seen) {
        uint64_t unseen = published - r->seen, pulse_age = (uint64_t)command->pulse_age_ms * UINT64_C(1000000);
        PoorDS4Vibration want = {0};
        r->seen = published;
        /* The relay's own tests: of this route, after the last menu, not old. */
        int good = command->generation == route->generation && command->session == route->session &&
            command->epoch == route->epoch && command->created_at > route->resume_after &&
            (command->created_at >= now || now - command->created_at <= POORDS4_OUTPUT_TIMEOUT_NS);
        if (good)
            want = command->vibration;
        if (want.large_motor || want.small_motor) {
            r->pulse_until = 0;
        } else if (good && command->pulse_back && command->pulse_back < unseen &&
                   (command->pulse.large_motor || command->pulse.small_motor) &&
                   command->created_at - route->resume_after > pulse_age) {
            /* On and off again since the last look: the game's side keeps the
             * strength of such a pulse with the request that ended it. */
            want = command->pulse;
            r->pulse_until = now + DS4_RUMBLE_PULSE_NS;
        }
        if (!good)
            r->pulse_until = 0;
        if (want.large_motor || want.small_motor || !r->pulse_until) {
            r->large = want.large_motor;
            r->small = want.small_motor;
        }
    }
    if (r->pulse_until && now >= r->pulse_until) {
        r->large = r->small = 0;
        r->pulse_until = 0;
    }
}

#if defined(__PROSPERO__) || defined(POORDS4_DS4_RUMBLE_TEST)

#include <dirent.h>
#include <sys/stat.h>

/* Returns how many such files there are. The newest one counts, and its
 * number, -1 without one, goes to *number. */
static unsigned
ds4_rumble_strength(int *number, char *found, size_t size)
{
    char path[sizeof POORDS4_DATA_DIR + 64], text[64];
    unsigned files = 0;
    struct timespec newest = {0};
    *number = -1;
    DIR *folder = opendir(POORDS4_DATA_DIR);
    if (!folder)
        return 0;
    for (struct dirent *entry; (entry = readdir(folder)) != NULL;) {
        struct stat info;
        if (strlen(entry->d_name) > 60 || !ds4_rumble_haptics_name(entry->d_name))
            continue;
        snprintf(path, sizeof path, "%s/%s", POORDS4_DATA_DIR, entry->d_name);
        if (stat(path, &info) != 0 || !S_ISREG(info.st_mode))
            continue;
        if (files++ && (info.st_mtim.tv_sec < newest.tv_sec ||
                        (info.st_mtim.tv_sec == newest.tv_sec && info.st_mtim.tv_nsec <= newest.tv_nsec)))
            continue;
        newest = info.st_mtim;
        FILE *file = fopen(path, "r");
        size_t length = file ? fread(text, 1, sizeof text, file) : 0;
        if (file)
            fclose(file);
        *number = ds4_rumble_number(text, length);
        snprintf(found, size, "%s", entry->d_name);
    }
    closedir(folder);
    return files;
}

/* On the console's screen, because a file that was saved under another name or
 * in another folder looks just like a strength that makes no difference. */
static void
ds4_rumble_show(const Ds4Rumble *r, const char *what, const char *name, unsigned files)
{
    char line[128];
    snprintf(line, sizeof line, "PoorDS4: DS4 rumble strength %u of 100%s", r->strength, what);
    game_bridge_notify(line);
    poords4_log("[PoorDS4] DS4 HAPTICS strength=%u%s file=%s files=%u\n", r->strength, what, name, files);
}

static void
ds4_rumble_start(void)
{
    char name[64] = "";
    Ds4Rumble *r = &g_ds4_rumble;
    if (access(DS4_RUMBLE_FILE, F_OK) != 0) {
        poords4_log("[PoorDS4] DS4 RUMBLE off, no " DS4_RUMBLE_FILE "\n");
        return;
    }
    r->on = ds4_bt_writer_start();
    poords4_log("[PoorDS4] DS4 RUMBLE experimental writer started=%d\n", r->on);
    unsigned files = r->on ? ds4_rumble_strength(&r->strength_seen, name, sizeof name) : 0;
    r->haptics = files != 0;
    wireless_ds4_haptic_enable(r->haptics);
    if (!r->haptics) {
        poords4_log("[PoorDS4] DS4 HAPTICS off\n");
        return;
    }
    r->strength = r->strength_seen < 0 ? DS4_HAPTICS_USUAL : (unsigned)r->strength_seen;
    ds4_rumble_show(r, r->strength_seen == DS4_HAPTICS_TEST ? ", motor test follows in a game" :
                       r->strength_seen < 0 ? ", no number in the file" : "", name, files);
}

/* Takes over another strength. A file that is being written is empty for a
 * moment or ends too early, so a number counts when it is there twice in a
 * row, and a missing one changes nothing. now in ms. */
static void
ds4_rumble_adjust(Ds4Rumble *r, uint64_t now)
{
    int number;
    char name[64] = "";
    if (!r->haptics || now < r->strength_look)
        return;
    r->strength_look = now + DS4_HAPTICS_FILE_MS;
    unsigned files = ds4_rumble_strength(&number, name, sizeof name);
    if (number >= 0 && number == r->strength_seen && (unsigned)number != r->strength) {
        r->strength = (unsigned)number;
        r->sample_until = now + DS4_HAPTICS_SAMPLE_MS;
        ds4_rumble_show(r, " from now on", name, files);
    }
    /* The test once, until the file says something else. */
    if (number >= 0)
        r->motors.done = 0;
    else if (number == DS4_HAPTICS_TEST && !r->motors.done)
        r->motors.wanted = 1;
    r->strength_seen = number;
}

/* From below what was ever felt to all there is. */
static const uint8_t ds4_motors_values[DS4_MOTORS_VALUES] = {5, 10, 15, 20, 25, 35, 60, 120, 255};

/* The motor test. Returns 1 while it runs, with the motor values to write.
 * ready: a game is open and the pad is served. now in ms. */
static int
ds4_motors_turn(Ds4Motors *m, int ready, uint64_t now, uint8_t value[2])
{
    if (!m->step) {
        if (!m->wanted || !ready)
            return 0;
        *m = (Ds4Motors){.done = 1, .step = 1, .began = now + DS4_MOTORS_READ_MS};
        game_bridge_notify("PoorDS4: motor test 1 of 2, 9 vibrations from weak to strong. Count the ones you feel");
    } else if (!ready) {
        poords4_log("[PoorDS4] DS4 MOTORS test ended at step %d: no game, or no pad\n", m->step);
        game_bridge_notify("PoorDS4: motor test stopped");
        m->step = 0;
        return 0;
    }
    if ((int64_t)(now - m->began) >= DS4_MOTORS_ON_MS + DS4_MOTORS_REST_MS) {
        m->began = now;
        if (++m->step > 2 * (int)DS4_MOTORS_VALUES) {
            m->step = 0;
            game_bridge_notify("PoorDS4: motor test over. Write your number into the file again");
            poords4_log("[PoorDS4] DS4 MOTORS test done\n");
            return 0;
        }
        if (m->step == (int)DS4_MOTORS_VALUES + 1) {
            m->began += DS4_MOTORS_READ_MS;
            game_bridge_notify("PoorDS4: motor test 2 of 2, the other motor. Count again from 1");
        }
    }
    int second = m->step > (int)DS4_MOTORS_VALUES;
    value[0] = value[1] = 0;
    int64_t at = (int64_t)(now - m->began);
    if (at >= 0 && at < DS4_MOTORS_ON_MS)
        value[second] = ds4_motors_values[(unsigned)(m->step - 1) % DS4_MOTORS_VALUES];
    return 1;
}

/* Tells the game that its pad has haptics, or with route NULL that this is
 * over and the console's own answer counts again. What could not be written is
 * tried again on the next turn. */
static void
ds4_rumble_connect(Ds4Rumble *r, const PoorDS4GameRumbleRelay *route)
{
    pid_t pid = route ? route->game_pid : 0;
    intptr_t args = route ? route->game_args : 0;
    if (r->told_pid == pid && r->told_args == args)
        return;
    if (r->told_pid) {
        /* A failure here means that the game or the hook is gone. */
        (void)wireless_ds4_haptic_connect(r->told_pid, r->told_args, 0);
        r->told_pid = 0;
        r->told_args = 0;
        poords4_log("[PoorDS4] DS4 HAPTICS the game is told what the console says\n");
    }
    if (pid && wireless_ds4_haptic_connect(pid, args, 1) == 0) {
        r->told_pid = pid;
        r->told_args = args;
        poords4_log("[PoorDS4] DS4 HAPTICS the game is told that its pad has haptics\n");
    }
}

/* How strong the game's audio is and what became of it, now and then. */
static void
ds4_rumble_haptics_log(Ds4Rumble *r, const PoorDS4HapticTap *tap, uint64_t now)
{
    if (now < r->haptics_log)
        return;
    unsigned recent = 0;
    uint32_t blocks = 0, entries = 0, levels[HAP_LEVELS] = {0};
    uint64_t band[2] = {0}, value[2] = {0};
    for (unsigned i = 0; i < POORDS4_HAPTIC_PORTS; ++i) {
        blocks += tap->port[i].blocks;
        if (r->port[i].recent > recent)
            recent = r->port[i].recent;
        r->port[i].recent = 0;
        for (unsigned k = 0; k < HAP_LEVELS; ++k)
            levels[k] += r->port[i].levels[k];
        for (unsigned k = 0; k < 2; ++k) {
            band[k] += r->port[i].band_sum[k];
            value[k] += r->port[i].value_sum[k];
        }
        memset(r->port[i].levels, 0, sizeof r->port[i].levels);
        memset(r->port[i].band_sum, 0, sizeof r->port[i].band_sum);
        memset(r->port[i].value_sum, 0, sizeof r->port[i].value_sum);
    }
    for (unsigned k = 0; k < HAP_LEVELS; ++k)
        entries += levels[k];
    if (!entries)
        entries = 1;
    if (r->haptics_log)
        poords4_log("[PoorDS4] DS4 HAPTICS audio blocks=%u strongest=%u.%u%% levels=%u,%u,%u,%u,%u,%u "
                    "bands=%u/%u%% strength=%u motors=%u/%u average=%u/%u vibration=%u/%u "
                    "asked=%u said=0x%x/%u/%d result=0x%x changed=%u\n",
                    blocks - r->logged_blocks, recent * 100u / 32767u, recent * 1000u / 32767u % 10u,
                    levels[0], levels[1], levels[2], levels[3], levels[4], levels[5],
                    (unsigned)(band[0] * 100u / entries / 32767u),
                    (unsigned)(band[1] * 100u / entries / 32767u), r->strength,
                    r->recent_haptic[0], r->recent_haptic[1],
                    (unsigned)(value[0] / entries), (unsigned)(value[1] / entries),
                    r->recent_plain[0], r->recent_plain[1],
                    tap->asked, tap->said[0] & 0xFFFFu, (tap->said[0] >> 16) & 0xFFu,
                    (int)(int16_t)tap->said[1], (unsigned)tap->said_result, tap->changed);
    r->haptics_log = now + DS4_HAPTICS_LOG_MS;
    r->logged_blocks = blocks;
    r->recent_haptic[0] = r->recent_haptic[1] = 0;
    r->recent_plain[0] = r->recent_plain[1] = 0;
}

/* The haptic audio as two motor values, 0 when there is none or it cannot be
 * told whose it is. */
static void
ds4_rumble_haptics(Ds4Rumble *r, const PoorDS4GameRumbleRelay *routes,
                   const PoorDS4GameBridgeStatus *status, uint64_t now, uint8_t value[2])
{
    static uint32_t samples[POORDS4_HAPTIC_FRAMES_MAX * 2u];
    static PoorDS4HapticTap tap;
    const PoorDS4GameRumbleRelay *route = ds4_rumble_haptic_route(r, routes);
    value[0] = value[1] = 0;
    if (!r->haptics || !route || !status) {
        ds4_rumble_connect(r, NULL);
        return;
    }
    int state = !ds4_rumble_alone(status, route->slot) ? 1 :
                wireless_ds4_haptic_read(route->game_pid, route->game_args, &tap) != 0 ? 2 : 3;
    if (state != r->haptics_state)
        poords4_log("[PoorDS4] DS4 HAPTICS %s\n", state == 1 ? "off: not the game's only pad" :
                    state == 2 ? r->haptics_state == 3 ? "the game cannot be read any more" :
                    "not available in this game" :
                    tap.state_hooks ? "ready, the game can ask about its pad" : "ready");
    r->haptics_state = state;
    ds4_rumble_connect(r, state == 3 && tap.state_hooks && r->pad && r->kind == DS4_RUMBLE_KNOWN ? route : NULL);
    if (state != 3)
        return;
    for (unsigned i = 0; i < POORDS4_HAPTIC_PORTS; ++i) {
        HapPort *p = &r->port[i];
        const PoorDS4HapticPort *port = &tap.port[i];
        if (!port->port)
            continue;
        int given_up = p->handle == port->port && p->given_up;
        uint32_t need = hap_length(p, port, now);
        if (need)
            hap_proof(p, wireless_ds4_haptic_copy(route->game_pid, route->game_args, port->block,
                                                  samples, need * 2u * sizeof samples[0]) == 0 ? samples : NULL);
        if (p->frames != port->frames &&
            wireless_ds4_haptic_frames(route->game_pid, route->game_args, i, p->frames) == 0)
            poords4_log("[PoorDS4] DS4 HAPTICS port=0x%x frames=%u blocks=%u\n",
                        port->port, p->frames, port->blocks);
        if (p->given_up && !given_up)
            poords4_log("[PoorDS4] DS4 HAPTICS port=0x%x given up: odd=%u unreadable=%u\n",
                        port->port, port->odd, p->bad);
        hap_convert(p, port, now, r->strength);
        for (unsigned motor = 0; motor < 2 && !route->muted; ++motor)
            if (p->values[motor] > value[motor])
                value[motor] = (uint8_t)p->values[motor];
    }
    for (unsigned motor = 0; motor < 2; ++motor)
        if (value[motor] > r->recent_haptic[motor])
            r->recent_haptic[motor] = value[motor];
    ds4_rumble_haptics_log(r, &tap, now);
}

/* Reads the served pad's last sample. When the reader has none, nothing is
 * known, and the age of the relay's value limits what is written. */
static void
ds4_rumble_listen(Ds4Rumble *r, uint64_t now)
{
    ScePadData pad;
    uint32_t seq = 0;
    if (r->slot < 0 || wireless_ds4_remote_reader_read_slot(r->reader_pid, r->reader_args,
            (unsigned)r->slot, &pad, sizeof pad, &seq) != 0)
        return;
    int before = r->silent, other = r->inputs && pad.count != r->count;
    r->count = pad.count;
    /* Another connection: the old link may be gone, not a word to it. */
    if (ds4_rumble_input(r, pad.timestamp, now) || other) {
        r->slot = -1;           /* taken up again at the next check */
        r->pad = 0;
        r->next_check = 0;
        ds4_bt_writer_pad(0);   /* and stays silent until then */
    }
    ds4_bt_writer_input(r->session_on && r->inputs >= 2, r->input_at == now);
    if (before != r->silent) {
        if (r->pad)
            ds4_bt_writer_silent(r->silent);
        poords4_log("[PoorDS4] DS4 RUMBLE pad input %s\n", r->silent ? "stopped" : "back");
    }
}

/* Finds out what kind of pad is served, and only then gives it to the writer:
 * a look at the Bluetooth chip for a pad that is not there leaves a read
 * waiting, and that takes the first packet of the next one that connects. The
 * answer to a command of the game's relay tells it too. Without one a command
 * is sent here. */
static void
ds4_rumble_identify(Ds4Rumble *r, uint64_t now)
{
    PoorDS4RumbleStatus source;
    if (r->slot < 0 || r->kind != DS4_RUMBLE_UNKNOWN ||
        wireless_ds4_reader_rumble_status_slot(r->reader_pid, r->reader_args, (unsigned)r->slot, &source) != 0 ||
        source.session != r->session || source.epoch != r->epoch)
        return;
    ds4_rumble_kind(r, &source);
    if (r->kind == DS4_RUMBLE_UNKNOWN) {
        if (now < r->ask_at || r->relay_busy || source.observed < source.published)
            return;
        uint64_t sequence;
        r->ask_at = now + DS4_RUMBLE_CHECK_MS;
        r->asked = wireless_ds4_reader_rumble_submit_slot(r->reader_pid, r->reader_args, (unsigned)r->slot, 0, 0,
                                                          &source, &sequence) == 0;
        return;
    }
    poords4_log("[PoorDS4] DS4 RUMBLE connection=%u is %s\n", r->pad,
                r->kind == DS4_RUMBLE_KNOWN ? "a DualShock 4" :
                r->kind == DS4_RUMBLE_OTHER ? "another controller: rumble waits" :
                "not known, the reader takes no commands: rumble waits");
    if (r->kind == DS4_RUMBLE_KNOWN) {
        ds4_bt_writer_silent(r->silent);
        ds4_bt_writer_pad(r->pad);
    }
}

/* Whether the relay should hold back: until that command is answered, and while
 * the pad is no DualShock 4. It takes the refusal of its own command for a
 * failure, and vibration would be over for the session when the DualShock 4 is
 * back. The served pad is the only one, or has been one all along. */
static int
ds4_rumble_holds_relay(uint64_t now)
{
    const Ds4Rumble *r = &g_ds4_rumble;
    return r->on && r->slot >= 0 && (r->kind == DS4_RUMBLE_OTHER ||
        (r->kind == DS4_RUMBLE_UNKNOWN && r->asked && now / UINT64_C(1000000) < r->ask_at));
}

/* From every wait of the supervisor. */
static void
ds4_rumble_service(pid_t reader_pid, intptr_t reader_args, uint64_t now)
{
    Ds4Rumble *r = &g_ds4_rumble;
    PoorDS4RumbleStatus source[POORDS4_MAX_SLOTS];
    unsigned mask = 0;
    if (!r->on)
        return;
    ds4_bt_writer_tick();
    ds4_rumble_adjust(r, now);
    if (now < r->next_check)
        return;
    r->next_check = now + DS4_RUMBLE_CHECK_MS;
    r->reader_pid = reader_pid;
    r->reader_args = reader_args;
    for (unsigned i = 0; i < POORDS4_MAX_SLOTS && reader_pid > 0 && reader_args; ++i) {
        int result = wireless_ds4_reader_rumble_status_slot(reader_pid, reader_args, i, &source[i]);
        if (result == -2)       /* no reading this time: nothing is known to have changed */
            return;
        if (result == 0 && source[i].connected)
            mask |= 1u << i;
    }
    unsigned before = r->connected;
    int changed = ds4_rumble_choose(r, source, mask);
    if (changed)
        ds4_bt_writer_pad(0);
    ds4_rumble_listen(r, now);
    if (!r->session_on)
        ds4_rumble_identify(r, now);
    if (changed || before != r->connected)
        poords4_log("[PoorDS4] DS4 RUMBLE pads=%u serving slot=%d connection=%u\n",
                    r->connected, r->slot, r->pad);
}

static uint64_t
ds4_rumble_us(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000u + (uint64_t)ts.tv_nsec / 1000u;
}

/* On every turn of the session loop, now in nanoseconds. routes NULL: the
 * session is over. */
static void
ds4_rumble_feed(const PoorDS4GameRumbleRelay *routes, const PoorDS4GameBridgeStatus *status, uint64_t now)
{
    Ds4Rumble *r = &g_ds4_rumble;
    uint8_t large, small, haptic[2];
    if (!r->on)
        return;
    uint64_t began = ds4_rumble_us();
    ds4_rumble_listen(r, now / UINT64_C(1000000));
    r->session_on = routes != NULL;
    r->relay_busy = 0;
    for (unsigned i = 0; routes && i < POORDS4_MAX_SLOTS; ++i)
        r->relay_busy |= routes[i].pending && (int)routes[i].source_slot == r->slot;
    if (routes)
        ds4_rumble_identify(r, now / UINT64_C(1000000));
    const PoorDS4GameRumbleRelay *route = ds4_rumble_route(r, routes, now);
    PoorDS4GameOutputCommand command = {0};
    uint64_t published = 0;
    int read = route && wireless_ds4_game_rumble_request(route->game_pid, route->game_args,
                                                         route->slot, &command, &published) == 0;
    ds4_rumble_request(r, route, read, &command, published, now);
    if (r->large > r->recent_plain[0])
        r->recent_plain[0] = r->large;
    if (r->small > r->recent_plain[1])
        r->recent_plain[1] = r->small;
    ds4_rumble_haptics(r, routes, status, now / UINT64_C(1000000), haptic);
    large = r->haptics ? hap_plain(r->large, r->strength) : r->large;
    small = r->haptics ? hap_plain(r->small, r->strength) : r->small;
    if (routes && now / UINT64_C(1000000) < r->sample_until) {
        uint8_t sample = hap_plain(DS4_HAPTICS_SAMPLE, r->strength);
        large = large > sample ? large : sample;
        small = small > sample ? small : sample;
    }
    large = large > haptic[0] ? large : haptic[0];
    small = small > haptic[1] ? small : haptic[1];
    for (unsigned i = 0; i < 2; ++i)
        if (haptic[i] > r->top_haptic[i])
            r->top_haptic[i] = haptic[i];
    uint8_t test[2];
    if (ds4_motors_turn(&r->motors, routes && r->pad && r->kind == DS4_RUMBLE_KNOWN && !r->silent && g_btw.serving,
                        now / UINT64_C(1000000), test)) {
        large = test[0];
        small = test[1];
    }
    ds4_bt_writer_feed(large, small);
    if ((large || small) && !r->moving)
        r->starts++;
    r->moving = large || small;
    if (large > r->top_large)
        r->top_large = large;
    if (small > r->top_small)
        r->top_small = small;
    uint64_t took = ds4_rumble_us() - began;
    if (took > r->slowest_us)
        r->slowest_us = (unsigned)took;
    if (!routes) {
        poords4_log("[PoorDS4] DS4 RUMBLE session vibrations=%u strongest=%u/%u route_failed=%d slowest_us=%u\n",
                    r->starts, r->top_large, r->top_small, r->route_failed, r->slowest_us);
        r->slowest_us = 0;
        for (unsigned i = 0; i < POORDS4_HAPTIC_PORTS; ++i)
            if (r->port[i].handle)
                poords4_log("[PoorDS4] DS4 HAPTICS session port=0x%x frames=%u blocks=%u strongest=%u%% motors=%u/%u\n",
                            r->port[i].handle, r->port[i].frames, r->port[i].blocks,
                            r->port[i].strongest * 100u / 32767u, r->top_haptic[0], r->top_haptic[1]);
        memset(r->port, 0, sizeof r->port);
        r->haptics_state = 0;
        r->haptics_log = 0;
        r->top_haptic[0] = r->top_haptic[1] = 0;
        r->starts = 0;
        r->route_failed = 0;
        r->top_large = r->top_small = 0;
    }
}

/* Whether this reader slot's DualShock 4 has stopped sending input. The system
 * goes on giving its last sample for many seconds, with whatever was held. */
static int
ds4_rumble_input_ended(unsigned slot)
{
    const Ds4Rumble *r = &g_ds4_rumble;
    return r->on && r->slot == (int)slot && r->kind == DS4_RUMBLE_KNOWN && r->silent;
}

/* As soon as the supervisor knows that it must end. Never waits. */
static void
ds4_rumble_quit(void)
{
    if (g_ds4_rumble.on)
        ds4_bt_writer_quit();
}

static void
ds4_rumble_stop(void)
{
    if (!g_ds4_rumble.on)
        return;
    ds4_bt_writer_stop();
    g_ds4_rumble.on = 0;
}

#endif
#endif
