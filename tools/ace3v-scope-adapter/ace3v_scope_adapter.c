/* tools/ace3v-scope-adapter/ace3v_scope_adapter.c */
#define _GNU_SOURCE
#include "ace3v_scope_adapter.h"

#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/hw_breakpoint.h>
#include <linux/memfd.h>
#include <linux/perf_event.h>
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
#include <ucontext.h>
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

static int scope_prctl_allow_exist(enum ace3v_scope_cmd cmd, unsigned long arg3)
{
	if (prctl(ACE3V_SCOPE_PRCTL_OPTION, (unsigned long)cmd, arg3, 0, 0) == 0)
		return 0;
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
	int err;

	err = scope_prctl_allow_exist(ACE3V_SCOPE_CMD_ADD_PID, (unsigned long)getpid());
	if (err)
		return err;
	if (dedicated_uid > 0) {
		err = scope_prctl_allow_exist(ACE3V_SCOPE_CMD_ADD_UID, (unsigned long)dedicated_uid);
		if (err)
			return err;
	}
	if (target_game_pid > 0) {
		err = scope_prctl_allow_exist(ACE3V_SCOPE_CMD_ADD_TARGET_MM,
					      (unsigned long)target_game_pid);
		if (err)
			return err;
	}
	return 0;
}

int scope_self_cloak_add_port(uint16_t port)
{
	if (!port)
		return -EINVAL;
	return scope_prctl_allow_exist(ACE3V_SCOPE_CMD_ADD_PORT, (unsigned long)port);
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
	if (dedicated_uid > 0) {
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

int scope_hwbp_arm64_step_pc(void *ucontext, size_t insn_bytes)
{
#ifdef __aarch64__
	ucontext_t *uc = (ucontext_t *)ucontext;
	if (!uc || (insn_bytes != 4 && insn_bytes != 0))
		return -EINVAL;
	uc->uc_mcontext.pc += insn_bytes;
	return 0;
#else
	(void)ucontext;
	(void)insn_bytes;
	return -ENOTSUP;
#endif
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

	if (!w || target_tid <= 0 || !address || !ring_pages || (ring_pages & (ring_pages - 1)) != 0)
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
	attr.exclude_kernel = 1;
	attr.exclude_hv = 1;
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
		if (hdr.size < sizeof(hdr) || tail + hdr.size > head)
			break;
		if (hdr.type == PERF_RECORD_SAMPLE && hdr.size <= sizeof(rec_buf)) {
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
	return (int)produced;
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

int scope_cached_module_base(struct scope_module_cache *cache, pid_t pid,
			     const char *module_name, uintptr_t *base_out)
{
	char maps_path[64];
	char line[512];
	FILE *f;
	size_t i;
	uintptr_t found_base = 0;

	if (!cache || pid <= 0 || !module_name || !*module_name || !base_out)
		return -EINVAL;

	for (i = 0; i < SCOPE_MOD_CACHE_CAP; i++) {
		if (cache->entries[i].valid &&
		    cache->entries[i].pid == pid &&
		    strcmp(cache->entries[i].name, module_name) == 0) {
			*base_out = cache->entries[i].base;
			return 0;
		}
	}

	snprintf(maps_path, sizeof(maps_path), "/proc/%d/maps", (int)pid);
	f = fopen(maps_path, "re");
	if (!f)
		return -errno;

	while (fgets(line, sizeof(line), f)) {
		unsigned long long start = 0, end = 0, offset = 0;
		char perms[8] = {0};
		char path[384] = {0};
		const char *base_name;

		if (sscanf(line, "%llx-%llx %7s %llx %*x:%*x %*u %383[^\n]",
			   &start, &end, perms, &offset, path) < 4)
			continue;
		if (!path[0])
			continue;
		base_name = strrchr(path, '/');
		base_name = base_name ? base_name + 1 : path;
		if (strcmp(base_name, module_name) == 0) {
			found_base = (uintptr_t)start;
			break;
		}
	}
	fclose(f);

	if (!found_base)
		return -ENOENT;

	i = cache->next_slot % SCOPE_MOD_CACHE_CAP;
	cache->next_slot = (i + 1) % SCOPE_MOD_CACHE_CAP;
	cache->entries[i].pid = pid;
	snprintf(cache->entries[i].name, sizeof(cache->entries[i].name), "%s", module_name);
	cache->entries[i].base = found_base;
	cache->entries[i].valid = true;
	*base_out = found_base;
	return 0;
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
				return total_read > 0 ? total_read : -errno;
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

static int write_exact(int fd, const uint8_t *buf, size_t len)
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

	err = write_exact(sock_fd, hdr, sizeof(hdr));
	if (err || len == 0)
		return err;
	return write_exact(sock_fd, (const uint8_t *)data, len);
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
		err = write_exact(fd, (const uint8_t *)data, len);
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
	uint8_t buf[ACE3V_SCOPE_FRAME_LIMIT];
	int seals;
	size_t done = 0;
	uint32_t len;

	if (memfd < 0)
		return -EINVAL;
	seals = fcntl(memfd, F_GET_SEALS);
	if (seals < 0 || (seals & SCOPE_SEALS) != SCOPE_SEALS)
		return -EINVAL;
	if (fstat(memfd, &st) < 0 || !S_ISREG(st.st_mode) ||
	    st.st_size < 0 || st.st_size > ACE3V_SCOPE_FRAME_LIMIT)
		return -EINVAL;

	len = (uint32_t)st.st_size;
	while (done < len) {
		ssize_t got = pread(memfd, buf + done, len - done, (off_t)done);
		if (got < 0) {
			if (errno == EINTR)
				continue;
			return -errno;
		}
		if (got == 0)
			return -EIO;
		done += (size_t)got;
	}
	return scope_pc_stream_send(unix_sock_path, buf, len);
}
