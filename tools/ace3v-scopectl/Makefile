CC ?= cc
CFLAGS ?= -O2
OUT_HOST ?= ../../artifacts/scope-exp01/host
OUT_ANDROID ?= ../../artifacts/scope-exp01/android-arm64
NDK_ROOT ?= ../../.tmp/android-ndk-r27d
ANDROID_CC ?= $(NDK_ROOT)/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android30-clang
COMMON_FLAGS := -std=c11 -Wall -Wextra -Werror -fstack-protector-strong -D_FORTIFY_SOURCE=2

.PHONY: all android host clean

all: $(if $(wildcard $(ANDROID_CC)),android,host)

host: $(OUT_HOST)/ace3v-scopectl

$(OUT_HOST)/ace3v-scopectl: ace3v-scopectl.c
	mkdir -p $(OUT_HOST)
	$(CC) $(CFLAGS) $(COMMON_FLAGS) $< -o $@

android: $(OUT_ANDROID)/ace3v-scopectl

$(OUT_ANDROID)/ace3v-scopectl: ace3v-scopectl.c
	test -x "$(ANDROID_CC)"
	mkdir -p $(OUT_ANDROID)
	"$(ANDROID_CC)" -static $(CFLAGS) $(COMMON_FLAGS) -Wl,-z,relro,-z,now -Wl,--build-id=sha1 $< -o $@

clean:
	$(RM) $(OUT_HOST)/ace3v-scopectl $(OUT_ANDROID)/ace3v-scopectl
