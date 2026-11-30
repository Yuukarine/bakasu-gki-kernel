CC ?= cc
CFLAGS ?= -O2
OUT ?= ../../artifacts/namespace-isolation/bin
.PHONY: all clean
all: $(OUT)/close-fds
$(OUT)/close-fds: close_fds.c
	mkdir -p $(OUT)
	$(CC) $(CFLAGS) -std=c11 -Wall -Wextra -Werror -fstack-protector-strong -D_FORTIFY_SOURCE=2 $< -o $@
clean:
	$(RM) $(OUT)/close-fds
