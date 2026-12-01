CC ?= cc
AR ?= ar
CFLAGS ?= -O2
OUT_HOST ?= ../../artifacts/scope-exp01/host
OUT_ANDROID ?= ../../artifacts/scope-exp01/android-arm64
NDK_ROOT ?= ../../.tmp/android-ndk-r27d
ANDROID_BIN := $(NDK_ROOT)/toolchains/llvm/prebuilt/linux-x86_64/bin
ANDROID_CC ?= $(ANDROID_BIN)/aarch64-linux-android30-clang
ANDROID_AR ?= $(ANDROID_BIN)/llvm-ar
COMMON_FLAGS := -std=c11 -Wall -Wextra -Werror -fstack-protector-strong -D_FORTIFY_SOURCE=2 -I. -I../ace3v-hwbp-pool

.PHONY: all android host clean

all: $(if $(wildcard $(ANDROID_CC)),android,host)

host: $(OUT_HOST)/libace3v_scope_adapter.a $(OUT_HOST)/ace3v-scope-adapter-smoke

$(OUT_HOST)/libace3v_scope_adapter.a: ace3v_scope_adapter.c ../ace3v-hwbp-pool/hwbp_pool.c
	mkdir -p $(OUT_HOST)
	$(CC) $(CFLAGS) $(COMMON_FLAGS) -c ace3v_scope_adapter.c -o $(OUT_HOST)/ace3v_scope_adapter.o
	$(CC) $(CFLAGS) $(COMMON_FLAGS) -c ../ace3v-hwbp-pool/hwbp_pool.c -o $(OUT_HOST)/hwbp_pool.o
	$(AR) rcs $@ $(OUT_HOST)/ace3v_scope_adapter.o $(OUT_HOST)/hwbp_pool.o

$(OUT_HOST)/ace3v-scope-adapter-smoke: smoke_android.c $(OUT_HOST)/libace3v_scope_adapter.a
	$(CC) $(CFLAGS) $(COMMON_FLAGS) $< $(OUT_HOST)/libace3v_scope_adapter.a -o $@

android: $(OUT_ANDROID)/libace3v_scope_adapter.a $(OUT_ANDROID)/ace3v-scope-adapter-smoke

$(OUT_ANDROID)/libace3v_scope_adapter.a: ace3v_scope_adapter.c ../ace3v-hwbp-pool/hwbp_pool.c
	test -x "$(ANDROID_CC)"
	mkdir -p $(OUT_ANDROID)
	"$(ANDROID_CC)" $(CFLAGS) $(COMMON_FLAGS) -c ace3v_scope_adapter.c -o $(OUT_ANDROID)/ace3v_scope_adapter.o
	"$(ANDROID_CC)" $(CFLAGS) $(COMMON_FLAGS) -c ../ace3v-hwbp-pool/hwbp_pool.c -o $(OUT_ANDROID)/hwbp_pool.o
	"$(ANDROID_AR)" rcsD $@ $(OUT_ANDROID)/ace3v_scope_adapter.o $(OUT_ANDROID)/hwbp_pool.o

$(OUT_ANDROID)/ace3v-scope-adapter-smoke: smoke_android.c $(OUT_ANDROID)/libace3v_scope_adapter.a
	test -x "$(ANDROID_CC)"
	"$(ANDROID_CC)" -static $(CFLAGS) $(COMMON_FLAGS) -Wl,-z,relro,-z,now -Wl,--build-id=sha1 $< $(OUT_ANDROID)/libace3v_scope_adapter.a -o $@

clean:
	$(RM) $(OUT_HOST)/ace3v_scope_adapter.o $(OUT_HOST)/hwbp_pool.o $(OUT_HOST)/libace3v_scope_adapter.a $(OUT_HOST)/ace3v-scope-adapter-smoke \
	      $(OUT_ANDROID)/ace3v_scope_adapter.o $(OUT_ANDROID)/hwbp_pool.o $(OUT_ANDROID)/libace3v_scope_adapter.a $(OUT_ANDROID)/ace3v-scope-adapter-smoke
