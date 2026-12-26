/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once
#include <fcntl.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

/* Fixed local paths only. Never follow the final component or replace a
 * good report with a partial write. There is no network or upload step. */
static inline ssize_t
read_text(const char *path, char *buffer, size_t capacity, time_t *modified)
{
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return -1;
    struct stat st;
    ssize_t length = -1;
    if (fstat(fd, &st) == 0 && S_ISREG(st.st_mode) &&
        st.st_size > 0 && (uint64_t)st.st_size < capacity) {
        length = read(fd, buffer, (size_t)st.st_size);
        if (length != st.st_size || memchr(buffer, 0, (size_t)length))
            length = -1;
    }
    if (close(fd) != 0) return -1;
    if (length >= 0 && modified) *modified = st.st_mtime;
    if (length >= 0) buffer[length] = '\0';
    return length;
}

static inline int
save_public_text(const char *path, const char *data, int length)
{
    if (length <= 0) return -1;
    char tmp[128];
    int n = snprintf(tmp, sizeof(tmp), "%s.%d.tmp", path, (int)getpid());
    if (n < 0 || (size_t)n >= sizeof(tmp)) return -1;
    int fd = open(tmp, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600);
    if (fd < 0) return -1;
    int ok = write(fd, data, (size_t)length) == length;
    if (close(fd) == 0 && ok && rename(tmp, path) == 0) return 0;
    (void)unlink(tmp);
    return -1;
}
