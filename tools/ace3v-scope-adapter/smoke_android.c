/* tools/ace3v-scope-adapter/smoke_android.c */
#define _GNU_SOURCE
#include "ace3v_scope_adapter.h"

#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static int run_self_check(void)
{
	struct scope_module_cache cache;
	struct hwbp_pool pool;
	struct hwbp_stats stats;
	struct scope_vm_read_op op;
	uint64_t magic = 0x1122334455667788ULL;
	uint64_t observed = 0;
	int memfd;
	ssize_t nread;

	scope_module_cache_init(&cache);
	scope_module_cache_invalidate(&cache, getpid());

	memset(&op, 0, sizeof(op));
	op.remote_addr = (uintptr_t)&magic;
	op.local_buf = &observed;
	op.size = sizeof(observed);
	nread = scope_batch_vm_read(getpid(), &op, 1);
	if (nread != (ssize_t)sizeof(observed) || !op.ok || observed != magic)
		return 1;

	memfd = scope_create_sealed_memfd("ace3v-adapter-smoke", &magic, sizeof(magic));
	if (memfd < 0)
		return 2;
	close(memfd);

	if (scope_hwbp_arm64_pool_init(&pool) != 0)
		return 3;
	if (scope_hwbp_arm64_pool_stats(&pool, &stats) != 0) {
		scope_hwbp_arm64_pool_destroy(&pool);
		return 4;
	}
	scope_hwbp_arm64_pool_destroy(&pool);
	return 0;
}

int main(int argc, char **argv)
{
	if (argc > 1 && strcmp(argv[1], "--self-check") == 0)
		return run_self_check();

	if (argc == 999) {
		/* Reference remaining adapter entry points for full static archive link coverage. */
		struct ace3v_scope_status st;
		struct scope_hwbp_watch w;
		struct scope_hwbp_sample sample;
		struct hwbp_pool pool;
		struct hwbp_handle h;
		uintptr_t base = 0;

		(void)scope_self_cloak_init(0, 0);
		(void)scope_self_cloak_add_port(0);
		(void)scope_self_cloak_del_port(0);
		(void)scope_self_cloak_status(&st);
		(void)scope_self_cloak_cleanup(0, 0);
		(void)scope_hwbp_arm64_pool_init(&pool);
		(void)scope_hwbp_arm64_pool_add(&pool, HWBP_EXEC, 0, 4, true, &h);
		(void)scope_hwbp_arm64_pool_release(&pool, h);
		(void)scope_hwbp_arm64_step_pc(NULL, 4);
		(void)scope_hwbp_arm64_watch_open(&w, 1, HWBP_EXEC, 4, 4, 1);
		(void)scope_hwbp_arm64_watch_poll(&w, &sample, 1);
		scope_hwbp_arm64_watch_close(&w);
		(void)scope_cached_module_base(NULL, 1, "libc.so", &base);
		(void)scope_pc_stream_send("/nonexistent", &base, sizeof(base));
		(void)scope_pc_stream_send_memfd("/nonexistent", -1);
	}

	printf("ace3v_scope_adapter prctl=0x%x status_v%u_bytes=%zu frame_limit=%u\n",
	       ACE3V_SCOPE_PRCTL_OPTION, ACE3V_SCOPE_STATUS_VERSION,
	       sizeof(struct ace3v_scope_status), ACE3V_SCOPE_FRAME_LIMIT);
	return 0;
}
