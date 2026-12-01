/* tools/ace3v-scope-adapter/ace3v_scope_adapter.h */
#ifndef ACE3V_SCOPE_ADAPTER_H
#define ACE3V_SCOPE_ADAPTER_H

#if !defined(_POSIX_C_SOURCE) && !defined(_GNU_SOURCE) && !defined(_XOPEN_SOURCE)
#define _POSIX_C_SOURCE 200809L
#endif
#include <signal.h>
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
#define ACE3V_SCOPE_READ_MAX_OPS	128U
#define ACE3V_SCOPE_READ_MAX_OP_BYTES	65536U
#define ACE3V_SCOPE_MOD_NAME_MAX	128U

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
	ACE3V_SCOPE_CMD_READ_MEM = 11,
	ACE3V_SCOPE_CMD_FIND_MODULE = 12,
};

struct ace3v_scope_status {
	uint32_t version;
	uint32_t pid_count;
	uint32_t uid_count;
	uint32_t port_count;
	uint32_t mm_count;
	uint32_t session_count;
};

struct ace3v_scope_read_op {
	uint64_t remote_addr;
	uint64_t local_buf;
	uint64_t size;
	uint64_t bytes_read;
	int32_t err;
	uint32_t reserved;
};

struct ace3v_scope_read_batch {
	uint32_t count;
	uint32_t flags;
	uint64_t ops_ptr;
};

struct ace3v_scope_mod_query {
	int32_t pid;
	uint32_t flags;
	char name[ACE3V_SCOPE_MOD_NAME_MAX];
	uint64_t start;
	uint64_t end;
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

/* Cached module base + kernel-assisted or process_vm_readv batch reads. */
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
/* Strict zero-/procfs kernel module lookup via prctl(CMD_FIND_MODULE); fail-closed (no fallback). */
int scope_kernel_find_module(struct scope_module_cache *cache, pid_t pid,
			     const char *module_name, uintptr_t *base_out);
/* Explicit host/unpatched diagnostic wrapper: falls back to /proc/<pid>/maps ONLY on -EINVAL/-ENOSYS. */
int scope_kernel_find_module_or_fallback(struct scope_module_cache *cache, pid_t pid,
					 const char *module_name, uintptr_t *base_out);
/* Returns total bytes read across all chunks, or -errno if any chunk syscall fails. */
ssize_t scope_batch_vm_read(pid_t pid, struct scope_vm_read_op *ops, size_t count);
/* Strict zero-GUP kernel read via prctl(CMD_READ_MEM); fail-closed (no process_vm_readv fallback). */
ssize_t scope_kernel_batch_read(pid_t pid, struct scope_vm_read_op *ops, size_t count);
/* Explicit host/unpatched diagnostic wrapper: falls back to process_vm_readv ONLY on -EINVAL/-ENOSYS. */
ssize_t scope_kernel_batch_read_or_fallback(pid_t pid, struct scope_vm_read_op *ops, size_t count);

/* Pathname AF_UNIX framed transport (MSG_NOSIGNAL) + 4-seal memfd handoff (<= 65536B). */
int scope_pc_stream_send_fd(int sock_fd, const void *data, uint32_t len);
int scope_pc_stream_send(const char *unix_sock_path, const void *data, uint32_t len);
int scope_create_sealed_memfd(const char *name, const void *data, uint32_t len);
int scope_pc_stream_send_memfd(const char *unix_sock_path, int memfd);

#ifdef __cplusplus
}
#endif

#endif
