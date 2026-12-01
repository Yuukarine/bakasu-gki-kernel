/* tools/ace3v-scope-adapter/ace3v_scope_adapter.c */
#define _GNU_SOURCE
#include "ace3v_scope_adapter.h"

#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/hw_breakpoint.h>
#include <linux/memfd.h>
#include <linux/perf_event.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/uio.h>
#include <sys/un.h>
#include <unistd.h>

#ifdef __aarch64__
#include <asm/perf_regs.h>
#define SCOPE_ARM64_REG_MASK ((1ULL << PERF_REG_ARM64_MAX) - 1ULL)
#define SCOPE_ARM64_REG_COUNT PERF_REG_ARM64_MAX
#else
#define SCOPE_ARM64_REG_MASK 0ULL
#define SCOPE_ARM64_REG_COUNT 0U
#endif

#ifdef ACE3V_SCOPE_TEST_MOCK
int prctl(int option, unsigned long arg2, unsigned long arg3,
	  unsigned long arg4, unsigned long arg5);
#else
#include <sys/prctl.h>
#endif

#define SCOPE_SEALS (F_SEAL_WRITE | F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_SEAL)
#define SCOPE_TRACKED_UID_CAP 16U

static atomic_flag g_uid_track_lock = ATOMIC_FLAG_INIT;
static uid_t g_tracked_uids[SCOPE_TRACKED_UID_CAP];
static bool g_tracked_uid_active[SCOPE_TRACKED_UID_CAP];

static void uid_track_lock(void)
{
	while (atomic_flag_test_and_set_explicit(&g_uid_track_lock, memory_order_acquire))
		;
}

static void uid_track_unlock(void)
{
	atomic_flag_clear_explicit(&g_uid_track_lock, memory_order_release);
}

static void uid_track_mark(uid_t uid)
{
	uid_track_lock();
	for (size_t i = 0; i < SCOPE_TRACKED_UID_CAP; i++) {
		if (g_tracked_uid_active[i] && g_tracked_uids[i] == uid) {
			uid_track_unlock();
			return;
		}
	}
	for (size_t i = 0; i < SCOPE_TRACKED_UID_CAP; i++) {
		if (!g_tracked_uid_active[i]) {
			g_tracked_uids[i] = uid;
			g_tracked_uid_active[i] = true;
			break;
		}
	}
	uid_track_unlock();
}

static bool uid_track_take(uid_t uid)
{
	bool found = false;

	uid_track_lock();
	for (size_t i = 0; i < SCOPE_TRACKED_UID_CAP; i++) {
		if (g_tracked_uid_active[i] && g_tracked_uids[i] == uid) {
			g_tracked_uid_active[i] = false;
			g_tracked_uids[i] = 0;
			found = true;
			break;
		}
	}
	uid_track_unlock();
	return found;
}

static int scope_prctl_allow_exist(enum ace3v_scope_cmd cmd, unsigned long arg3, bool *added_out)
{
	if (added_out)
		*added_out = false;
	if (prctl(ACE3V_SCOPE_PRCTL_OPTION, (unsigned long)cmd, arg3, 0, 0) == 0) {
		if (added_out)
			*added_out = true;
		return 0;
	}
	return errno == EEXIST ? 0 : -errno;
}

static int scope_prctl_allow_enoent(enum ace3v_scope_cmd cmd, unsigned long arg3)
{
	if (prctl(ACE3V_SCOPE_PRCTL_OPTION, (unsigned long)cmd, arg3, 0, 0) == 0)
		return 0;
	return errno == ENOENT ? 0 : -errno;
}

int scope_self_cloak_init(uid_t dedicated_uid, pid_t target_game_pid)
{
	bool added_pid = false;
	bool added_uid = false;
	int err;

	err = scope_prctl_allow_exist(ACE3V_SCOPE_CMD_ADD_PID, (unsigned long)getpid(), &added_pid);
	if (err)
		return err;

	if (dedicated_uid > 0) {
		err = scope_prctl_allow_exist(ACE3V_SCOPE_CMD_ADD_UID,
					      (unsigned long)dedicated_uid, &added_uid);
		if (err) {
			if (added_pid)
				(void)scope_prctl_allow_enoent(ACE3V_SCOPE_CMD_DEL_PID,
							       (unsigned long)getpid());
			return err;
		}
	}

	if (target_game_pid > 0) {
		err = scope_prctl_allow_exist(ACE3V_SCOPE_CMD_ADD_TARGET_MM,
					      (unsigned long)target_game_pid, NULL);
		if (err) {
			if (added_uid)
				(void)scope_prctl_allow_enoent(ACE3V_SCOPE_CMD_DEL_UID,
							       (unsigned long)dedicated_uid);
			if (added_pid)
				(void)scope_prctl_allow_enoent(ACE3V_SCOPE_CMD_DEL_PID,
							       (unsigned long)getpid());
			return err;
		}
	}

	if (added_uid)
		uid_track_mark(dedicated_uid);
	return 0;
}

int scope_self_cloak_add_port(uint16_t port)
{
	if (!port)
		return -EINVAL;
	return scope_prctl_allow_exist(ACE3V_SCOPE_CMD_ADD_PORT, (unsigned long)port, NULL);
}

int scope_self_cloak_del_port(uint16_t port)
{
	if (!port)
		return -EINVAL;
	return scope_prctl_allow_enoent(ACE3V_SCOPE_CMD_DEL_PORT, (unsigned long)port);
}

int scope_self_cloak_status(struct ace3v_scope_status *out)
{
	if (!out)
		return -EINVAL;
	memset(out, 0, sizeof(*out));
	if (prctl(ACE3V_SCOPE_PRCTL_OPTION, (unsigned long)ACE3V_SCOPE_CMD_GET_STATUS,
		  (unsigned long)(uintptr_t)out, 0, 0) != 0)
		return -errno;
	return 0;
}

int scope_self_cloak_cleanup(uid_t dedicated_uid, pid_t target_game_pid)
{
	int first_err = 0;
	int err;

	if (target_game_pid > 0) {
		err = scope_prctl_allow_enoent(ACE3V_SCOPE_CMD_DEL_TARGET_MM,
					       (unsigned long)target_game_pid);
		if (err && !first_err)
			first_err = err;
	}
	if (dedicated_uid > 0 && uid_track_take(dedicated_uid)) {
		err = scope_prctl_allow_enoent(ACE3V_SCOPE_CMD_DEL_UID,
					       (unsigned long)dedicated_uid);
		if (err && !first_err)
			first_err = err;
	}
	err = scope_prctl_allow_enoent(ACE3V_SCOPE_CMD_DEL_PID, (unsigned long)getpid());
	if (err && !first_err)
		first_err = err;
	return first_err;
}

int scope_hwbp_arm64_pool_init(struct hwbp_pool *pool)
{
	return hwbp_pool_init(pool);
}

int scope_hwbp_arm64_pool_add(struct hwbp_pool *pool, enum hwbp_kind kind,
			      uintptr_t address, unsigned length, bool one_shot,
			      struct hwbp_handle *handle)
{
	return hwbp_pool_add(pool, kind, address, length, one_shot, handle);
}

int scope_hwbp_arm64_pool_release(struct hwbp_pool *pool, struct hwbp_handle handle)
{
	return hwbp_pool_release(pool, handle);
}

int scope_hwbp_arm64_pool_stats(struct hwbp_pool *pool, struct hwbp_stats *stats)
{
	return hwbp_pool_stats(pool, stats);
}

int scope_hwbp_arm64_pool_destroy(struct hwbp_pool *pool)
{
	return hwbp_pool_destroy(pool);
}

int scope_hwbp_arm64_watch_open(struct scope_hwbp_watch *w, pid_t target_tid,
				enum hwbp_kind kind, uintptr_t address,
				unsigned length, size_t ring_pages)
{
	struct perf_event_attr attr;
	long page_sz;
	size_t mmap_len;
	void *base;
	int fd;

	if (!w || target_tid <= 0 || !address || !ring_pages ||
	    (ring_pages & (ring_pages - 1U)) != 0 ||
	    (kind != HWBP_EXEC && kind != HWBP_WRITE && kind != HWBP_READ_WRITE))
		return -EINVAL;
	if (kind == HWBP_EXEC) {
		if (length != 4 || (address & 3U))
			return -EINVAL;
	} else if ((length != 1 && length != 2 && length != 4 && length != 8) ||
		   (address & (length - 1U))) {
		return -EINVAL;
	}

	page_sz = sysconf(_SC_PAGESIZE);
	if (page_sz <= 0)
		return -EINVAL;
	if (ring_pages > (SIZE_MAX / (size_t)page_sz) - 1U)
		return -EOVERFLOW;

	memset(w, 0, sizeof(*w));
	w->fd = -1;
	memset(&attr, 0, sizeof(attr));
	attr.size = sizeof(attr);
	attr.type = PERF_TYPE_BREAKPOINT;
	attr.bp_type = kind == HWBP_EXEC ? HW_BREAKPOINT_X :
		       kind == HWBP_WRITE ? HW_BREAKPOINT_W : HW_BREAKPOINT_RW;
	attr.bp_addr = (uint64_t)address;
	attr.bp_len = length;
	attr.sample_period = 1;
	attr.wakeup_events = 1;
	attr.disabled = 1;
	attr.pinned = 1;
	attr.exclude_kernel = 1;
	attr.exclude_hv = 1;
	attr.remove_on_exec = 1; /* valid with sigtrap=0 and enable_on_exec=0 */
	attr.sample_type = PERF_SAMPLE_IP | PERF_SAMPLE_TID | PERF_SAMPLE_TIME | PERF_SAMPLE_ADDR;
	if (SCOPE_ARM64_REG_MASK != 0) {
		attr.sample_type |= PERF_SAMPLE_REGS_USER;
		attr.sample_regs_user = SCOPE_ARM64_REG_MASK;
	}

	fd = (int)syscall(SYS_perf_event_open, &attr, target_tid, -1, -1, PERF_FLAG_FD_CLOEXEC);
	if (fd < 0)
		return -errno;

	mmap_len = (1U + ring_pages) * (size_t)page_sz;
	base = mmap(NULL, mmap_len, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
	if (base == MAP_FAILED) {
		int err = -errno;
		close(fd);
		return err;
	}
	if (ioctl(fd, PERF_EVENT_IOC_ENABLE, 0) < 0) {
		int err = -errno;
		munmap(base, mmap_len);
		close(fd);
		return err;
	}

	w->fd = fd;
	w->mmap_base = base;
	w->mmap_len = mmap_len;
	w->page_size = (size_t)page_sz;
	w->data_size = ring_pages * (size_t)page_sz;
	w->reg_mask = SCOPE_ARM64_REG_MASK;
	w->slot_kind = (unsigned)kind;
	return 0;
}

static void ring_copy(const uint8_t *ring, size_t data_size, uint64_t offset,
		      void *dst, size_t len)
{
	size_t pos = (size_t)(offset & (data_size - 1U));
	size_t first = data_size - pos;

	if (first >= len) {
		memcpy(dst, ring + pos, len);
	} else {
		memcpy(dst, ring + pos, first);
		memcpy((uint8_t *)dst + first, ring, len - first);
	}
}

int scope_hwbp_arm64_watch_poll(struct scope_hwbp_watch *w,
				struct scope_hwbp_sample *out,
				size_t max_samples)
{
	struct perf_event_mmap_page *meta;
	const uint8_t *data_ring;
	uint64_t head, tail;
	size_t produced = 0;
	int err = 0;
	uint8_t rec_buf[512];

	if (!w || w->fd < 0 || !w->mmap_base || (!out && max_samples > 0))
		return -EINVAL;

	meta = (struct perf_event_mmap_page *)w->mmap_base;
	data_ring = (const uint8_t *)w->mmap_base + w->page_size;
	head = __atomic_load_n(&meta->data_head, __ATOMIC_ACQUIRE);
	tail = meta->data_tail;

	while (tail < head && produced < max_samples) {
		struct perf_event_header hdr;
		ring_copy(data_ring, w->data_size, tail, &hdr, sizeof(hdr));
		if (hdr.size < sizeof(hdr)) {
			if (produced == 0)
				err = -EIO;
			break;
		}
		if (tail + hdr.size > head)
			break;

		if (hdr.type == PERF_RECORD_LOST || hdr.type == PERF_RECORD_LOST_SAMPLES) {
			uint64_t lost = 1;
			if (produced > 0)
				break;
			if (hdr.size <= sizeof(rec_buf)) {
				ring_copy(data_ring, w->data_size, tail, rec_buf, hdr.size);
				if (hdr.type == PERF_RECORD_LOST && hdr.size >= sizeof(hdr) + 16U)
					memcpy(&lost, rec_buf + sizeof(hdr) + 8U, sizeof(lost));
				else if (hdr.type == PERF_RECORD_LOST_SAMPLES && hdr.size >= sizeof(hdr) + 8U)
					memcpy(&lost, rec_buf + sizeof(hdr), sizeof(lost));
			}
			w->lost_events += lost;
			tail += hdr.size;
			err = -EOVERFLOW;
			break;
		}

		if (hdr.size > sizeof(rec_buf)) {
			if (produced > 0)
				break;
			w->oversize_events++;
			tail += hdr.size;
			err = -EMSGSIZE;
			break;
		}

		if (hdr.type == PERF_RECORD_SAMPLE) {
			struct scope_hwbp_sample s;
			size_t off = sizeof(hdr);
			uint64_t abi = 0;
			uint32_t i;

			memset(&s, 0, sizeof(s));
			ring_copy(data_ring, w->data_size, tail, rec_buf, hdr.size);
			if (off + 24 <= hdr.size) {
				memcpy(&s.ip, rec_buf + off, 8);
				off += 8;
				memcpy(&s.pid, rec_buf + off, 4);
				memcpy(&s.tid, rec_buf + off + 4, 4);
				off += 8;
				memcpy(&s.time_ns, rec_buf + off, 8);
				off += 8;
			}
			if (off + 8 <= hdr.size) {
				memcpy(&s.addr, rec_buf + off, 8);
				off += 8;
			}
#ifdef __aarch64__
			if (w->reg_mask != 0 && off + 8 <= hdr.size) {
				memcpy(&abi, rec_buf + off, 8);
				off += 8;
				if (abi != 0) {
					for (i = 0; i < SCOPE_ARM64_REG_COUNT && i < 33 && off + 8 <= hdr.size; i++) {
						memcpy(&s.regs[i], rec_buf + off, 8);
						off += 8;
						s.reg_count++;
					}
				}
			}
#else
			(void)abi;
			(void)i;
#endif
			out[produced++] = s;
		}
		tail += hdr.size;
	}

	__atomic_store_n(&meta->data_tail, tail, __ATOMIC_RELEASE);
	return err < 0 ? err : (int)produced;
}

void scope_hwbp_arm64_watch_close(struct scope_hwbp_watch *w)
{
	if (!w)
		return;
	if (w->mmap_base && w->mmap_base != MAP_FAILED)
		munmap(w->mmap_base, w->mmap_len);
	if (w->fd >= 0)
		close(w->fd);
	memset(w, 0, sizeof(*w));
	w->fd = -1;
}

void scope_module_cache_init(struct scope_module_cache *cache)
{
	if (!cache)
		return;
	memset(cache, 0, sizeof(*cache));
}

void scope_module_cache_invalidate(struct scope_module_cache *cache, pid_t pid)
{
	size_t i;

	if (!cache)
		return;
	for (i = 0; i < SCOPE_MOD_CACHE_CAP; i++) {
		if (pid <= 0 || cache->entries[i].pid == pid)
			cache->entries[i].valid = false;
	}
}

static bool scope_module_cache_lookup(const struct scope_module_cache *cache, pid_t pid,
				      const char *module_name, uintptr_t *base_out)
{
	size_t i;

	if (!cache)
		return false;
	for (i = 0; i < SCOPE_MOD_CACHE_CAP; i++) {
		if (cache->entries[i].valid &&
		    cache->entries[i].pid == pid &&
		    strcmp(cache->entries[i].name, module_name) == 0) {
			*base_out = cache->entries[i].base;
			return true;
		}
	}
	return false;
}

static void scope_module_cache_store(struct scope_module_cache *cache, pid_t pid,
				     const char *module_name, uintptr_t chosen)
{
	size_t i;

	if (!cache || strlen(module_name) >= sizeof(cache->entries[0].name))
		return;
	i = cache->next_slot % SCOPE_MOD_CACHE_CAP;
	cache->next_slot = (i + 1) % SCOPE_MOD_CACHE_CAP;
	cache->entries[i].pid = pid;
	snprintf(cache->entries[i].name, sizeof(cache->entries[i].name), "%s", module_name);
	cache->entries[i].base = chosen;
	cache->entries[i].valid = true;
}

int scope_cached_module_base(struct scope_module_cache *cache, pid_t pid,
			     const char *module_name, uintptr_t *base_out)
{
	char maps_path[64];
	char *line = NULL;
	size_t cap = 0;
	ssize_t nread;
	FILE *f;
	uintptr_t zero_off_base = 0;
	uintptr_t fallback_base = 0;
	bool found_zero = false;
	bool found_any = false;
	int read_err = 0;

	if (!cache || pid <= 0 || !module_name || !*module_name || !base_out)
		return -EINVAL;

	if (scope_module_cache_lookup(cache, pid, module_name, base_out))
		return 0;

	snprintf(maps_path, sizeof(maps_path), "/proc/%d/maps", (int)pid);
	f = fopen(maps_path, "re");
	if (!f)
		return -errno;

	while ((nread = getline(&line, &cap, f)) >= 0) {
		unsigned long long start = 0, end = 0, offset = 0;
		char perms[8] = {0};
		int path_pos = -1;
		char *path;
		size_t plen;
		const char *base_name;
		static const char del_suffix[] = " (deleted)";
		const size_t del_len = sizeof(del_suffix) - 1U;

		while (nread > 0 && (line[nread - 1] == '\n' || line[nread - 1] == '\r'))
			line[--nread] = '\0';

		if (sscanf(line, "%llx-%llx %7s %llx %*x:%*x %*u %n",
			   &start, &end, perms, &offset, &path_pos) < 4 ||
		    path_pos < 0)
			continue;

		path = line + path_pos;
		while (*path == ' ' || *path == '\t')
			path++;
		if (!*path)
			continue;

		plen = strlen(path);
		if (plen > del_len && strcmp(path + plen - del_len, del_suffix) == 0)
			path[plen - del_len] = '\0';

		base_name = strrchr(path, '/');
		base_name = base_name ? base_name + 1 : path;
		if (strcmp(base_name, module_name) == 0) {
			if (offset == 0) {
				zero_off_base = (uintptr_t)start;
				found_zero = true;
				break;
			}
			if (!found_any) {
				fallback_base = (uintptr_t)start;
				found_any = true;
			}
		}
	}
	if (ferror(f))
		read_err = errno ? -errno : -EIO;
	free(line);
	fclose(f);

	if (!found_zero && !found_any)
		return read_err ? read_err : -ENOENT;

	uintptr_t chosen = found_zero ? zero_off_base : fallback_base;
	scope_module_cache_store(cache, pid, module_name, chosen);
	*base_out = chosen;
	return 0;
}

int scope_kernel_find_module(struct scope_module_cache *cache, pid_t pid,
			     const char *module_name, uintptr_t *base_out)
{
	struct ace3v_scope_mod_query q;
	size_t nlen;
	int err;

	if (pid <= 0 || !module_name || !*module_name || !base_out)
		return -EINVAL;
	nlen = strlen(module_name);
	if (nlen >= sizeof(q.name))
		return -ENAMETOOLONG;
	if (geteuid() != 0)
		return -EINVAL;

	if (scope_module_cache_lookup(cache, pid, module_name, base_out))
		return 0;

	memset(&q, 0, sizeof(q));
	q.pid = (int32_t)pid;
	q.flags = 0;
	memcpy(q.name, module_name, nlen + 1U);

	if (prctl(ACE3V_SCOPE_PRCTL_OPTION, (unsigned long)ACE3V_SCOPE_CMD_FIND_MODULE,
		  (unsigned long)(uintptr_t)&q, 0, 0) == 0) {
		if (!q.start || q.end < q.start)
			return -ENOENT;
		scope_module_cache_store(cache, pid, module_name, (uintptr_t)q.start);
		*base_out = (uintptr_t)q.start;
		return 0;
	}

	err = errno ? -errno : -EIO;
	return err;
}

int scope_kernel_find_module_or_fallback(struct scope_module_cache *cache, pid_t pid,
					 const char *module_name, uintptr_t *base_out)
{
	int err;

	if (!cache || pid <= 0 || !module_name || !*module_name || !base_out)
		return -EINVAL;
	err = scope_kernel_find_module(cache, pid, module_name, base_out);
	if (err == 0)
		return 0;
	if (err == -EINVAL || err == -ENOSYS)
		return scope_cached_module_base(cache, pid, module_name, base_out);
	return err;
}

ssize_t scope_batch_vm_read(pid_t pid, struct scope_vm_read_op *ops, size_t count)
{
	struct iovec local_vec[128];
	struct iovec remote_vec[128];
	ssize_t total_read = 0;
	size_t offset = 0;

	if (pid <= 0 || (!ops && count > 0))
		return -EINVAL;
	for (size_t i = 0; i < count; i++)
		ops[i].ok = 0;

	while (offset < count) {
		size_t chunk = count - offset;
		size_t valid = 0;
		size_t map_idx[128];
		ssize_t n;

		if (chunk > 128)
			chunk = 128;

		for (size_t i = 0; i < chunk; i++) {
			struct scope_vm_read_op *op = &ops[offset + i];
			if (!op->remote_addr || !op->local_buf || !op->size)
				continue;
			local_vec[valid].iov_base = op->local_buf;
			local_vec[valid].iov_len = op->size;
			remote_vec[valid].iov_base = (void *)op->remote_addr;
			remote_vec[valid].iov_len = op->size;
			map_idx[valid] = offset + i;
			valid++;
		}
		if (valid > 0) {
			n = process_vm_readv(pid, local_vec, (unsigned long)valid,
					     remote_vec, (unsigned long)valid, 0);
			if (n < 0)
				return errno ? -errno : -EIO;
			if (n > SSIZE_MAX - total_read)
				return -EOVERFLOW;
			total_read += n;
			size_t rem = (size_t)n;
			for (size_t j = 0; j < valid; j++) {
				size_t need = local_vec[j].iov_len;
				if (rem >= need) {
					ops[map_idx[j]].ok = 1;
					rem -= need;
				} else {
					break;
				}
			}
		}
		offset += chunk;
	}
	return total_read;
}

ssize_t scope_kernel_batch_read(pid_t pid, struct scope_vm_read_op *ops, size_t count)
{
	struct ace3v_scope_read_op kops[ACE3V_SCOPE_READ_MAX_OPS];
	size_t map_idx[ACE3V_SCOPE_READ_MAX_OPS];
	ssize_t total_read = 0;
	size_t offset = 0;

	if (pid <= 0 || (!ops && count > 0))
		return -EINVAL;
	for (size_t i = 0; i < count; i++) {
		ops[i].ok = 0;
		if (ops[i].size > ACE3V_SCOPE_READ_MAX_OP_BYTES)
			return -EMSGSIZE;
	}
	if (geteuid() != 0)
		return -EINVAL;

	while (offset < count) {
		size_t chunk = count - offset;
		size_t valid = 0;

		if (chunk > ACE3V_SCOPE_READ_MAX_OPS)
			chunk = ACE3V_SCOPE_READ_MAX_OPS;

		memset(kops, 0, sizeof(kops));
		for (size_t i = 0; i < chunk; i++) {
			struct scope_vm_read_op *op = &ops[offset + i];
			if (!op->remote_addr || !op->local_buf || !op->size)
				continue;
			kops[valid].remote_addr = (uint64_t)op->remote_addr;
			kops[valid].local_buf = (uint64_t)(uintptr_t)op->local_buf;
			kops[valid].size = (uint64_t)op->size;
			map_idx[valid] = offset + i;
			valid++;
		}

		if (valid > 0) {
			struct ace3v_scope_read_batch batch = {
				.count = (uint32_t)valid,
				.flags = (uint32_t)pid,
				.ops_ptr = (uint64_t)(uintptr_t)kops,
			};

			if (prctl(ACE3V_SCOPE_PRCTL_OPTION, (unsigned long)ACE3V_SCOPE_CMD_READ_MEM,
				  (unsigned long)(uintptr_t)&batch, 0, 0) != 0)
				return errno ? -errno : -EIO;
			for (size_t j = 0; j < valid; j++) {
				if (kops[j].bytes_read > (uint64_t)(SSIZE_MAX - total_read))
					return -EOVERFLOW;
				total_read += (ssize_t)kops[j].bytes_read;
				if (kops[j].err == 0 && kops[j].bytes_read == kops[j].size)
					ops[map_idx[j]].ok = 1;
			}
		}
		offset += chunk;
	}
	return total_read;
}

ssize_t scope_kernel_batch_read_or_fallback(pid_t pid, struct scope_vm_read_op *ops, size_t count)
{
	ssize_t ret;

	if (pid <= 0 || (!ops && count > 0))
		return -EINVAL;
	ret = scope_kernel_batch_read(pid, ops, count);
	if (ret == -EINVAL || ret == -ENOSYS)
		return scope_batch_vm_read(pid, ops, count);
	return ret;
}

static int send_sock_exact(int sock_fd, const uint8_t *buf, size_t len)
{
	size_t off = 0;

	while (off < len) {
		ssize_t n = send(sock_fd, buf + off, len - off, MSG_NOSIGNAL);
		if (n < 0) {
			if (errno == EINTR)
				continue;
			return -errno;
		}
		if (n == 0)
			return -EIO;
		off += (size_t)n;
	}
	return 0;
}

static int write_fd_exact(int fd, const uint8_t *buf, size_t len)
{
	size_t off = 0;

	while (off < len) {
		ssize_t n = write(fd, buf + off, len - off);
		if (n < 0) {
			if (errno == EINTR)
				continue;
			return -errno;
		}
		if (n == 0)
			return -EIO;
		off += (size_t)n;
	}
	return 0;
}

int scope_pc_stream_send_fd(int sock_fd, const void *data, uint32_t len)
{
	uint8_t hdr[4];
	int err;

	if (sock_fd < 0 || (!data && len > 0) || len > ACE3V_SCOPE_FRAME_LIMIT)
		return -EINVAL;

	hdr[0] = (uint8_t)(len >> 24);
	hdr[1] = (uint8_t)(len >> 16);
	hdr[2] = (uint8_t)(len >> 8);
	hdr[3] = (uint8_t)len;

	err = send_sock_exact(sock_fd, hdr, sizeof(hdr));
	if (err || len == 0)
		return err;
	return send_sock_exact(sock_fd, (const uint8_t *)data, len);
}

static int connect_pathname_unix(const char *unix_sock_path)
{
	struct sockaddr_un addr;
	int fd;
	size_t path_len;

	if (!unix_sock_path || !*unix_sock_path)
		return -EINVAL;
	path_len = strlen(unix_sock_path);
	if (path_len >= sizeof(addr.sun_path))
		return -ENAMETOOLONG;

	fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
	if (fd < 0)
		return -errno;

	memset(&addr, 0, sizeof(addr));
	addr.sun_family = AF_UNIX;
	memcpy(addr.sun_path, unix_sock_path, path_len + 1);
	if (connect(fd, (struct sockaddr *)&addr,
		    (socklen_t)(offsetof(struct sockaddr_un, sun_path) + path_len + 1)) < 0) {
		int err = -errno;
		close(fd);
		return err;
	}
	return fd;
}

int scope_pc_stream_send(const char *unix_sock_path, const void *data, uint32_t len)
{
	int fd;
	int err;

	if (!data && len > 0)
		return -EINVAL;
	if (len > ACE3V_SCOPE_FRAME_LIMIT)
		return -EMSGSIZE;

	fd = connect_pathname_unix(unix_sock_path);
	if (fd < 0)
		return fd;
	err = scope_pc_stream_send_fd(fd, data, len);
	close(fd);
	return err;
}

int scope_create_sealed_memfd(const char *name, const void *data, uint32_t len)
{
	int fd;
	int err;

	if (!name || !*name || (!data && len > 0) || len > ACE3V_SCOPE_FRAME_LIMIT)
		return -EINVAL;

	fd = memfd_create(name, MFD_CLOEXEC | MFD_ALLOW_SEALING);
	if (fd < 0)
		return -errno;

	if (len > 0) {
		err = write_fd_exact(fd, (const uint8_t *)data, len);
		if (err) {
			close(fd);
			return err;
		}
	}
	if (fcntl(fd, F_ADD_SEALS, SCOPE_SEALS) < 0) {
		err = -errno;
		close(fd);
		return err;
	}
	return fd;
}

int scope_pc_stream_send_memfd(const char *unix_sock_path, int memfd)
{
	struct stat st;
	char fd_path[64];
	char link_target[256];
	uint8_t chunk[4096];
	uint8_t hdr[4];
	ssize_t link_len;
	int seals;
	int sock_fd;
	int err = 0;
	size_t done = 0;
	uint32_t len;

	if (memfd < 0)
		return -EINVAL;
	snprintf(fd_path, sizeof(fd_path), "/proc/self/fd/%d", memfd);
	link_len = readlink(fd_path, link_target, sizeof(link_target));
	if (link_len < 7 || memcmp(link_target, "/memfd:", 7) != 0)
		return -EINVAL;
	seals = fcntl(memfd, F_GET_SEALS);
	if (seals < 0 || (seals & SCOPE_SEALS) != SCOPE_SEALS)
		return -EINVAL;
	if (fstat(memfd, &st) < 0 || !S_ISREG(st.st_mode) ||
	    st.st_size < 0 || st.st_size > ACE3V_SCOPE_FRAME_LIMIT)
		return -EINVAL;

	len = (uint32_t)st.st_size;
	sock_fd = connect_pathname_unix(unix_sock_path);
	if (sock_fd < 0)
		return sock_fd;

	hdr[0] = (uint8_t)(len >> 24);
	hdr[1] = (uint8_t)(len >> 16);
	hdr[2] = (uint8_t)(len >> 8);
	hdr[3] = (uint8_t)len;
	err = send_sock_exact(sock_fd, hdr, sizeof(hdr));

	while (!err && done < len) {
		size_t want = len - done;
		ssize_t got;
		if (want > sizeof(chunk))
			want = sizeof(chunk);
		got = pread(memfd, chunk, want, (off_t)done);
		if (got < 0) {
			if (errno == EINTR)
				continue;
			err = -errno;
			break;
		}
		if (got == 0) {
			err = -EIO;
			break;
		}
		err = send_sock_exact(sock_fd, chunk, (size_t)got);
		if (!err)
			done += (size_t)got;
	}

	close(sock_fd);
	return err;
}
