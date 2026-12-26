PS5_HOST ?=
PORT     ?= 9021
TARGET        := PoorDS4.elf
EXP_TARGET    := PoorDS4exp.elf
STATUS_TARGET := PoorDS4-status.elf
STOP_TARGET   := PoorDS4-stop.elf
WEB_PAGE      := .deps/report_page.c

ifndef PS5_PAYLOAD_SDK
$(error PS5_PAYLOAD_SDK is not set)
endif

include $(PS5_PAYLOAD_SDK)/toolchain/prospero.mk

ifeq ($(OS),Windows_NT)
CC := ps5-clang.cmd
STRIP := llvm-strip
endif

DEBUG_FLAGS ?= -g
CFLAGS  += -D__PROSPERO__ -Wall -Wextra -Wshadow -Wunreachable-code \
	-Werror -Wno-unused-but-set-global $(DEBUG_FLAGS) -O2 -fPIC \
	-fno-stack-protector -fno-jump-tables -ffunction-sections -fdata-sections \
	-fdebug-compilation-dir=.
LDFLAGS      += -Wl,--gc-sections,--build-id=sha1
RUNTIME_LIBS := -nodefaultlibs -lc -lkernel_web -lSceLibcInternal
BRIDGE_LIBS  := $(RUNTIME_LIBS) -lSceUserService

COMMON_HEADERS := $(wildcard *.h)
SDK_STARTUP := $(PS5_PAYLOAD_SDK)/target/lib/crt1.o
HOST_CC ?= gcc
PYTHON ?= python3

.PHONY: all audit clean deploy release status stop

all: $(TARGET)

BRIDGE_SOURCES := game_pad_bridge_main.c wireless_ds4.c report_web.c game_pad_bridge_status_main.c
$(TARGET): $(BRIDGE_SOURCES) $(WEB_PAGE) $(COMMON_HEADERS) $(SDK_STARTUP)
	$(CC) $(CFLAGS) -DPOORDS4_AUTO_WATCH=1 -DPOORDS4_WEB \
		-o $@ \
		$(BRIDGE_SOURCES) $(WEB_PAGE) $(LDFLAGS) $(BRIDGE_LIBS)

$(EXP_TARGET): $(TARGET)
	cp -f $(TARGET) $(EXP_TARGET)

status: $(STATUS_TARGET)

$(STATUS_TARGET): game_pad_bridge_status_main.c wireless_ds4.c $(COMMON_HEADERS) $(SDK_STARTUP)
	$(CC) $(CFLAGS) -o $@ game_pad_bridge_status_main.c wireless_ds4.c \
		$(LDFLAGS) $(RUNTIME_LIBS)

$(WEB_PAGE): ../web/index.html ../tools/embed_report_page.py
	$(PYTHON) ../tools/embed_report_page.py $< $@

stop: $(STOP_TARGET)

$(STOP_TARGET): stop_game_pad_bridge_main.c $(SDK_STARTUP)
	$(CC) $(CFLAGS) -o $@ $< $(LDFLAGS) $(RUNTIME_LIBS)

# The beta ships one ELF. The status and stop targets are retained only
# for explicit developer checks and older workflows.
# Exclude debug paths before the linker computes each release build ID.
release:
	$(PYTHON) ../tools/check_sdk.py "$(PS5_PAYLOAD_SDK)"
	$(MAKE) -B DEBUG_FLAGS=-g0 all
	$(STRIP) --strip-debug $(TARGET)

audit:
ifeq ($(OS),Windows_NT)
	powershell -NoProfile -ExecutionPolicy Bypass -File ../tests/static-audit.ps1 -HostCompiler "$(HOST_CC)"
else
	POORDS4_HOST_CC="$(HOST_CC)" $(PYTHON) -m unittest discover -s ../tests -p 'test_*.py' -v
endif

clean:
	rm -f $(TARGET) $(EXP_TARGET) $(STATUS_TARGET) $(STOP_TARGET) PoorDS4-web.elf $(WEB_PAGE)

deploy: $(TARGET)
ifndef PS5_HOST
	$(error PS5_HOST is not set)
endif
	nc -w 8 $(PS5_HOST) $(PORT) < $(TARGET)
