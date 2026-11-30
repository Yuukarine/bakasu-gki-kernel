CC ?= cc
CFLAGS ?= -O2
OUT ?= ../../artifacts/namespace-isolation/bin
.PHONY: all clean android
all: $(OUT)/close-fds
$(OUT)/close-fds: close_fds.c
	mkdir -p $(OUT)
	$(CC) $(CFLAGS) -std=c11 -Wall -Wextra -Werror -fstack-protector-strong -D_FORTIFY_SOURCE=2 $< -o $@
android:
	cd ../.. && bash scripts/build_ace3v_android_tools.sh
clean:
	$(RM) $(OUT)/close-fds
