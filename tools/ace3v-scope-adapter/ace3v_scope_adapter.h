/* tools/ace3v-scope-adapter/ace3v_scope_adapter.h */
#ifndef ACE3V_SCOPE_ADAPTER_H
#define ACE3V_SCOPE_ADAPTER_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/types.h>
#include "hwbp_pool.h"

#ifdef __cplusplus
extern "C" {
#endif

#define ACE3V_SCOPE_PRCTL_OPTION	0x41434533
#define ACE3V_SCOPE_STATUS_VERSION	1U
#define ACE3V_SCOPE_FRAME_LIMIT		65536U

enum ace3v_scope_cmd {
	ACE3V_SCOPE_CMD_ADD_PID = 1,
	ACE3V_SCOPE_CMD_DEL_PID = 2,
	ACE3V_SCOPE_CMD_ADD_UID = 3,
	ACE3V_SCOPE_CMD_DEL_UID = 4,
	ACE3V_SCOPE_CMD_ADD_PORT = 5,
	ACE3V_SCOPE_CMD_DEL_PORT = 6,
	ACE3V_SCOPE_CMD_ADD_TARGET_MM = 7,
	ACE3V_SCOPE_CMD_DEL_TARGET_MM = 8,
	ACE3V_SCOPE_CMD_GET_STATUS = 9,
	ACE3V_SCOPE_CMD_RESET_ALL = 10,
};

struct ace3v_scope_status {
	uint32_t version;
	uint32_t pid_count;
	uint32_t uid_count;
	uint32_t port_count;
	uint32_t mm_count;
	uint32_t session_count;
};

/* Registers self PID, dedicated UID (>0), and target game mm_struct (>0).
 * Rolls back newly added PID/UID entries if a later step fails, and tracks
 * whether dedicated_uid was added by this process so cleanup only removes
 * self-owned UID entries.
 */
int scope_self_cloak_init(uid_t dedicated_uid, pid_t target_game_pid);
int scope_self_cloak_add_port(uint16_t port);
int scope_self_cloak_del_port(uint16_t port);
int scope_self_cloak_status(struct ace3v_scope_status *out);
int scope_self_cloak_cleanup(uid_t dedicated_uid, pid_t target_game_pid);

/* ARM64 hardware breakpoint pool (6 BRP / 4 WRP) + ring-buffer observer. */
struct scope_hwbp_watch {
	int fd;
	void *mmap_base;
	size_t mmap_len;
	size_t page_size;
	size_t data_size;
	uint64_t reg_mask;
	unsigned slot_kind;
	uint64_t lost_events;
	uint64_t oversize_events;
};

struct scope_hwbp_sample {
	uint64_t ip;
	uint64_t addr;
	uint64_t time_ns;
	uint32_t pid;
	uint32_t tid;
	uint64_t regs[33]; /* ARM64 X0..X29, LR, SP, PC when reg_mask covers 0..32 */
	uint32_t reg_count;
};

int scope_hwbp_arm64_pool_init(struct hwbp_pool *pool);
int scope_hwbp_arm64_pool_add(struct hwbp_pool *pool, enum hwbp_kind kind,
			      uintptr_t address, unsigned length, bool one_shot,
			      struct hwbp_handle *handle);
int scope_hwbp_arm64_pool_release(struct hwbp_pool *pool, struct hwbp_handle handle);
int scope_hwbp_arm64_pool_stats(struct hwbp_pool *pool, struct hwbp_stats *stats);
int scope_hwbp_arm64_pool_destroy(struct hwbp_pool *pool);

int scope_hwbp_arm64_watch_open(struct scope_hwbp_watch *w, pid_t target_tid,
				enum hwbp_kind kind, uintptr_t address,
				unsigned length, size_t ring_pages);
/* Returns >=0 sample count, -EOVERFLOW on PERF_RECORD_LOST, or -EMSGSIZE on oversize records. */
int scope_hwbp_arm64_watch_poll(struct scope_hwbp_watch *w,
				struct scope_hwbp_sample *out,
				size_t max_samples);
void scope_hwbp_arm64_watch_close(struct scope_hwbp_watch *w);

/* Cached module base + chunked scatter-gather process_vm_readv. */
#define SCOPE_MOD_CACHE_CAP 16

struct scope_module_entry {
	pid_t pid;
	char name[128];
	uintptr_t base;
	bool valid;
};

struct scope_module_cache {
	struct scope_module_entry entries[SCOPE_MOD_CACHE_CAP];
	size_t next_slot;
};

struct scope_vm_read_op {
	uintptr_t remote_addr;
	void *local_buf;
	size_t size;
	int ok;
};

void scope_module_cache_init(struct scope_module_cache *cache);
void scope_module_cache_invalidate(struct scope_module_cache *cache, pid_t pid);
int scope_cached_module_base(struct scope_module_cache *cache, pid_t pid,
			     const char *module_name, uintptr_t *base_out);
/* Returns total bytes read across all chunks, or -errno if any chunk syscall fails. */
ssize_t scope_batch_vm_read(pid_t pid, struct scope_vm_read_op *ops, size_t count);

/* Pathname AF_UNIX framed transport (MSG_NOSIGNAL) + 4-seal memfd handoff (<= 65536B). */
int scope_pc_stream_send_fd(int sock_fd, const void *data, uint32_t len);
int scope_pc_stream_send(const char *unix_sock_path, const void *data, uint32_t len);
int scope_create_sealed_memfd(const char *name, const void *data, uint32_t len);
int scope_pc_stream_send_memfd(const char *unix_sock_path, int memfd);

#ifdef __cplusplus
}
#endif

#endif
