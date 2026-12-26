/* SPDX-License-Identifier: GPL-3.0-or-later
 * Optional, temporary LAN view of the same public report as the status
 * helper. No web server runs in the game controller process.
 */
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <netinet/in.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#ifdef __PROSPERO__
#include <ps5/payload.h>
extern int32_t sceKernelSendNotificationRequest(int, void *, size_t, int);
#endif

#include "version.h"
extern const unsigned char web_page[];
extern const size_t web_page_size;
extern int poords4_web_sample(char *, size_t);

#ifndef WEB_PORT
#define WEB_PORT 5914
#endif
typedef struct {
    char host[32];
    uint64_t sample_ms;
    int sample_size;
    char sample[2048];
} WebSession;

static uint64_t
ticks(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) return 0;
    return (uint64_t)now.tv_sec * 1000u + (unsigned long)now.tv_nsec / 1000000u;
}

static int
local_address(struct in_addr address)
{
    uint32_t ip = ntohl(address.s_addr);
    return (ip >> 24) == 10 || (ip >> 20) == 0xac1 || (ip >> 16) == 0xc0a8;
}

static int
select_lan(struct in_addr *ip, struct in_addr *mask)
{
#ifdef POORDS4_WEB_HOST_TEST
    ip->s_addr = htonl(INADDR_LOOPBACK);
    mask->s_addr = htonl(0xff000000);
    return local_address(*ip) ? -1 : 0;
#else
    struct ifaddrs *list = NULL;
    int rc = -1;
    if (getifaddrs(&list)) return -1;
    for (struct ifaddrs *item = list; item; item = item->ifa_next) {
        if (!item->ifa_addr || item->ifa_addr->sa_family != AF_INET ||
            !item->ifa_netmask || (item->ifa_flags & IFF_LOOPBACK) ||
            !(item->ifa_flags & IFF_UP)) continue;
        *ip = ((struct sockaddr_in *)item->ifa_addr)->sin_addr;
        *mask = ((struct sockaddr_in *)item->ifa_netmask)->sin_addr;
        if (mask->s_addr && local_address(*ip)) { rc = 0; break; }
    }
    freeifaddrs(list);
    return rc;
#endif
}

static void
notify_user(const char *message)
{
#ifdef __PROSPERO__
    struct { char reserved[45]; char message[3075]; } request = {0};
    snprintf(request.message, sizeof(request.message), "%s", message);
    (void)sceKernelSendNotificationRequest(0, &request, sizeof(request), 0);
#else
    (void)message;
#endif
}

/* One request per connection, one absolute IO deadline. Never let idle
 * browser preconnects hold up the dashboard indefinitely. */
static int
wait_for(int fd, short events, uint64_t deadline)
{
    uint64_t now = ticks();
    if (!now || now >= deadline || deadline - now > 5000) return -1;
    struct pollfd check = { .fd = fd, .events = events };
    return poll(&check, 1, (int)(deadline-now)) > 0 && (check.revents & events) ? 0 : -1;
}

static int
write_response(int fd, const void *data, size_t size, uint64_t deadline)
{
    const unsigned char *bytes = data;
    while (size) {
        if (wait_for(fd, POLLOUT, deadline)) return -1;
        ssize_t sent = send(fd, bytes, size, MSG_NOSIGNAL | MSG_DONTWAIT);
        if (sent <= 0) return -1;
        bytes += sent;
        size -= (size_t)sent;
    }
    return 0;
}

static void
reply(int fd, const char *status, const char *type, const void *body, size_t size)
{
    char header[736];
    int n = snprintf(header, sizeof(header),
        "HTTP/1.1 %s\r\nContent-Type: %s; charset=utf-8\r\nContent-Length: %zu\r\n"
        "Cache-Control: no-store\r\nConnection: close\r\nReferrer-Policy: no-referrer\r\n"
        "X-Content-Type-Options: nosniff\r\nX-Frame-Options: DENY\r\n"
        "Cross-Origin-Resource-Policy: same-origin\r\n"
        "Content-Security-Policy: default-src 'none'; script-src 'unsafe-inline'; "
        "style-src 'unsafe-inline'; connect-src 'self'; img-src data:; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'none'\r\n\r\n",
        status, type, size);
    uint64_t until = ticks() + 3000;
    if (n > 0 && (size_t)n < sizeof(header) && !write_response(fd, header, (size_t)n, until))
        (void)write_response(fd, body, size, until);
}

static void
error_reply(int fd, const char *status)
{
    reply(fd, status, "text/plain", status, strlen(status));
}

static char *
next_line(char **cursor)
{
    char *line = *cursor;
    char *end = strstr(line, "\r\n");
    if (!end) return NULL;
    *end = 0;
    *cursor = end+2;
    return line;
}

/* Only accept a numeric Host matching this listener. No redirects, custom
 * paths, CORS, arbitrary files, or console commands. */
static void
serve_request(int fd, WebSession *session)
{
    char buffer[6144];
    uint64_t until = ticks()+1400;
    size_t used = 0;
    while (used < sizeof(buffer)-1) {
        if (wait_for(fd, POLLIN, until)) return;
        ssize_t n = recv(fd, buffer+used, sizeof(buffer)-1-used, MSG_DONTWAIT);
        if (n <= 0 || memchr(buffer+used, 0, (size_t)n)) return;
        used += (size_t)n;
        buffer[used] = 0;
        if (strstr(buffer, "\r\n\r\n")) break;
    }
    char *cursor = buffer, *line = next_line(&cursor);
    if (!line) { error_reply(fd, "400 Bad Request"); return; }
    int page = !strcmp(line, "GET / HTTP/1.1");
    if (!page && strcmp(line, "GET /api/report HTTP/1.1")) {
        error_reply(fd, "404 Not Found"); return;
    }
    const char *host = NULL, *origin = NULL;
    while ((line = next_line(&cursor)) && *line) {
        char *colon = strchr(line, ':');
        if (!colon || colon == line || strcspn(line, " \t\r\n") < (size_t)(colon-line)) {
            error_reply(fd, "400 Bad Request"); return;
        }
        *colon++ = 0;
        while (*colon == ' ' || *colon == '\t') colon++;
        const char **dest = NULL;
        if (!strcasecmp(line, "Host")) dest = &host;
        if (!strcasecmp(line, "Origin")) dest = &origin;
        if (dest) {
            if (*dest) { error_reply(fd, "400 Bad Request"); return; }
            *dest = colon;
        }
    }
    if (!line || !host || strcmp(host,session->host) ||
        (origin && (strncmp(origin,"http://",7) || strcmp(origin+7,session->host)))) {
        error_reply(fd, "403 Forbidden"); return;
    }
    uint64_t now = ticks();
    if (page) {
        reply(fd,"200 OK","text/html",web_page,web_page_size);
        return;
    }
    /* Multiple tabs share one short-lived snapshot. A failed sample
     * invalidates the previous one instead of serving stale input. */
    if (!session->sample_ms || now - session->sample_ms >= 1000) {
        session->sample_ms = now;
        session->sample_size = poords4_web_sample(session->sample, sizeof(session->sample));
    }
    if (session->sample_size <= 0 || (size_t)session->sample_size >= sizeof(session->sample)) {
        error_reply(fd, "503 Service Unavailable"); return;
    }
    reply(fd, "200 OK", "text/plain", session->sample, (size_t)session->sample_size);
}

static int
serve(void)
{
    struct sockaddr_in addr = {0};
    struct in_addr mask;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(WEB_PORT);
#ifdef __PROSPERO__
    addr.sin_len = sizeof(addr);
#endif
    WebSession session = {0};
    char ip[INET_ADDRSTRLEN];
    if (select_lan(&addr.sin_addr, &mask) ||
        !inet_ntop(AF_INET, &addr.sin_addr, ip, sizeof(ip))) {
        notify_user("PoorDS4 Web: connect the console to a private network first.");
        return 1;
    }
    snprintf(session.host, sizeof(session.host), "%s:%u", ip, (unsigned)WEB_PORT);
    int server = socket(AF_INET, SOCK_STREAM, 0);
    int on = 1;
    if (server < 0 || setsockopt(server, SOL_SOCKET, SO_REUSEADDR, &on, sizeof(on)) ||
        bind(server, (struct sockaddr *)&addr, sizeof(addr)) ||
        listen(server, 8) || fcntl(server, F_SETFL, O_NONBLOCK) < 0) {
        if (server >= 0) close(server);
        notify_user("PoorDS4 Web: port 5914 unavailable. If the panel is open, refresh it.");
        return 1;
    }
    char message[96];
    snprintf(message, sizeof(message), "PoorDS4 Web\nOpen http://%s/ on your phone or PC.", session.host);
    notify_user(message);
    printf("POORDS4_WEB_READY version=%s host=%s\n", POORDS4_VERSION, session.host);
    fflush(stdout);
    for (;;) {
        struct pollfd ready = { .fd = server, .events = POLLIN };
        int rc = poll(&ready, 1, 1000);
        if (rc == 0 || (rc < 0 && errno == EINTR)) continue;
        if (rc < 0 || !(ready.revents & POLLIN)) break;
        struct sockaddr_in peer = {0};
        socklen_t size = sizeof(peer);
        int fd = accept(server, (struct sockaddr *)&peer, &size);
        if (fd < 0) {
            if (errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK) continue;
            break;
        }
        int permitted = peer.sin_family == AF_INET &&
            (peer.sin_addr.s_addr & mask.s_addr) == (addr.sin_addr.s_addr & mask.s_addr);
#ifdef __PROSPERO__
        permitted = permitted && local_address(peer.sin_addr);
#endif
        if (permitted) serve_request(fd, &session);
        close(fd);
    }
    close(server);
    return 0;
}

int
main(void)
{
    int rc = serve();
#ifdef __PROSPERO__
    if (rc) { puts("POORDS4_WEB_UNAVAILABLE"); fflush(stdout); }
    payload_exit(rc);
#endif
    return rc;
}
