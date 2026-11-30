CC ?= cc
AR ?= ar
OUT ?= ../../artifacts/hwbp-pool/host
CFLAGS ?= -O2 -g
WARN = -std=c11 -Wall -Wextra -Werror -fstack-protector-strong -D_FORTIFY_SOURCE=2
.PHONY: all test clean
all: $(OUT)/ace3v-hwbp-pool $(OUT)/libhwbp_pool.a
$(OUT):
	mkdir -p "$@"
$(OUT)/hwbp_pool.o: hwbp_pool.c hwbp_pool.h | $(OUT)
	$(CC) $(CFLAGS) $(WARN) -c hwbp_pool.c -o "$@"
$(OUT)/libhwbp_pool.a: $(OUT)/hwbp_pool.o
	$(AR) rcsD "$@" "$<"
$(OUT)/ace3v-hwbp-pool: main.c hwbp_pool.h $(OUT)/libhwbp_pool.a
	$(CC) $(CFLAGS) $(WARN) main.c $(OUT)/libhwbp_pool.a -o "$@"
$(OUT)/test_pool: test_pool.c hwbp_pool.c hwbp_pool.h | $(OUT)
	$(CC) $(CFLAGS) $(WARN) -DHWBP_POOL_TESTING -pthread test_pool.c hwbp_pool.c -o "$@"
test: all $(OUT)/test_pool
	$(OUT)/test_pool
	@status=0; $(OUT)/ace3v-hwbp-pool --self-test || status=$$?; \
	  if [ "$$status" != 0 ] && [ "$$status" != 77 ]; then exit "$$status"; fi; \
	  echo "HWBP_REAL_EXIT=$$status (77=SKIP, not hardware PASS)"
clean:
	rm -f "$(OUT)/hwbp_pool.o" "$(OUT)/libhwbp_pool.a" "$(OUT)/ace3v-hwbp-pool" "$(OUT)/test_pool"
