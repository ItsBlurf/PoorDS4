/* SPDX-License-Identifier: GPL-3.0-or-later */
#pragma once

#include <stddef.h>
#include <stdint.h>
#include <sys/types.h>

int poords4_web_start(void);
void poords4_web_shutdown(void);
int poords4_web_closing(void);
int poords4_web_stop_requested(void);
void poords4_web_pump(pid_t reader, intptr_t reader_args, pid_t game, intptr_t bridge_args);
int poords4_web_sample(char *summary, size_t capacity, int save);
