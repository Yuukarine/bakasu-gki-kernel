// SPDX-License-Identifier: GPL-2.0-only
#include <linux/capability.h>
#include <linux/cred.h>
#include <linux/dcache.h>
#include <linux/fs.h>
#include <linux/hashtable.h>
#include <linux/highmem.h>
#include <linux/limits.h>
#include <linux/maple_tree.h>
#include <linux/mm.h>
#include <linux/pgtable.h>
#include <linux/pid.h>
#include <linux/rcupdate.h>
#include <linux/sched.h>
#include <linux/sched/mm.h>
#include <linux/sched/signal.h>
#include <linux/sched/task.h>
#include <linux/slab.h>
#include <linux/spinlock.h>
#include <linux/string.h>
#include <linux/uaccess.h>
#include <linux/uidgid.h>
#include <linux/workqueue.h>
#include <net/sock.h>
#include "ace3v_scope.h"

#define SCOPE_HASH_BITS		6
#define SCOPE_MAX_ENTRIES	1024U

struct scope_pid_entry {
	struct hlist_node node;
	struct rcu_head rcu;
	struct work_struct free_work;
	struct task_struct *task;
	struct pid *pid;
};

struct scope_uid_entry {
	struct hlist_node node;
	struct rcu_head rcu;
	kuid_t uid;
};

struct scope_port_entry {
	struct hlist_node node;
	struct rcu_head rcu;
	u16 port;
};

struct scope_mm_entry {
	struct hlist_node node;
	struct rcu_head rcu;
	struct work_struct free_work;
	struct task_struct *task;
	struct mm_struct *mm;
};

static DEFINE_HASHTABLE(pid_ht, SCOPE_HASH_BITS);
static DEFINE_HASHTABLE(uid_ht, SCOPE_HASH_BITS);
static DEFINE_HASHTABLE(port_ht, SCOPE_HASH_BITS);
static DEFINE_HASHTABLE(mm_ht, SCOPE_HASH_BITS);
static DEFINE_SPINLOCK(scope_lock);

static u32 pid_count;
static u32 uid_count;
static u32 port_count;
static u32 mm_count;

static void scope_pid_free_work(struct work_struct *work)
{
	struct scope_pid_entry *e = container_of(work, struct scope_pid_entry, free_work);

	put_pid(e->pid);
	put_task_struct(e->task);
	kfree(e);
}

static void scope_pid_rcu_free(struct rcu_head *rcu)
{
	struct scope_pid_entry *e = container_of(rcu, struct scope_pid_entry, rcu);

	queue_work(system_unbound_wq, &e->free_work);
}

static void scope_mm_free_work(struct work_struct *work)
{
	struct scope_mm_entry *e = container_of(work, struct scope_mm_entry, free_work);

	mmdrop(e->mm);
	put_task_struct(e->task);
	kfree(e);
}

static void scope_mm_rcu_free(struct rcu_head *rcu)
{
	struct scope_mm_entry *e = container_of(rcu, struct scope_mm_entry, rcu);

	queue_work(system_unbound_wq, &e->free_work);
}

static void scope_uid_rcu_free(struct rcu_head *rcu)
{
	struct scope_uid_entry *e = container_of(rcu, struct scope_uid_entry, rcu);

	kfree(e);
}

static void scope_port_rcu_free(struct rcu_head *rcu)
{
	struct scope_port_entry *e = container_of(rcu, struct scope_port_entry, rcu);

	kfree(e);
}

static int scope_add_task_pid(struct task_struct *task, struct pid *pid)
{
	struct scope_pid_entry *e, *cur;
	unsigned long flags;
	int err = 0;

	e = kzalloc(sizeof(*e), GFP_KERNEL);
	if (!e)
		return -ENOMEM;

	get_task_struct(task);
	get_pid(pid);
	e->task = task;
	e->pid = pid;
	INIT_WORK(&e->free_work, scope_pid_free_work);

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(pid_ht, cur, node, (unsigned long)task) {
		if (cur->task == task) {
			err = -EEXIST;
			goto unlock;
		}
	}
	if (pid_count >= SCOPE_MAX_ENTRIES) {
		err = -ENOSPC;
		goto unlock;
	}
	hash_add_rcu(pid_ht, &e->node, (unsigned long)task);
	pid_count++;
unlock:
	spin_unlock_irqrestore(&scope_lock, flags);
	if (err)
		scope_pid_free_work(&e->free_work);
	return err;
}

static int scope_del_task_pid(struct task_struct *task)
{
	struct scope_pid_entry *cur;
	unsigned long flags;
	int err = -ENOENT;

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(pid_ht, cur, node, (unsigned long)task) {
		if (cur->task != task)
			continue;
		hash_del_rcu(&cur->node);
		pid_count--;
		call_rcu(&cur->rcu, scope_pid_rcu_free);
		err = 0;
		break;
	}
	spin_unlock_irqrestore(&scope_lock, flags);
	return err;
}

static int scope_add_uid_val(kuid_t uid)
{
	struct scope_uid_entry *e, *cur;
	unsigned long flags;
	int err = 0;

	e = kzalloc(sizeof(*e), GFP_KERNEL);
	if (!e)
		return -ENOMEM;
	e->uid = uid;

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(uid_ht, cur, node, __kuid_val(uid)) {
		if (uid_eq(cur->uid, uid)) {
			err = -EEXIST;
			goto unlock;
		}
	}
	if (uid_count >= SCOPE_MAX_ENTRIES) {
		err = -ENOSPC;
		goto unlock;
	}
	hash_add_rcu(uid_ht, &e->node, __kuid_val(uid));
	uid_count++;
unlock:
	spin_unlock_irqrestore(&scope_lock, flags);
	if (err)
		kfree(e);
	return err;
}

static int scope_del_uid_val(kuid_t uid)
{
	struct scope_uid_entry *cur;
	unsigned long flags;
	int err = -ENOENT;

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(uid_ht, cur, node, __kuid_val(uid)) {
		if (!uid_eq(cur->uid, uid))
			continue;
		hash_del_rcu(&cur->node);
		uid_count--;
		call_rcu(&cur->rcu, scope_uid_rcu_free);
		err = 0;
		break;
	}
	spin_unlock_irqrestore(&scope_lock, flags);
	return err;
}

static int scope_add_port_val(u16 port)
{
	struct scope_port_entry *e, *cur;
	unsigned long flags;
	int err = 0;

	if (!port)
		return -EINVAL;

	e = kzalloc(sizeof(*e), GFP_KERNEL);
	if (!e)
		return -ENOMEM;
	e->port = port;

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(port_ht, cur, node, port) {
		if (cur->port == port) {
			err = -EEXIST;
			goto unlock;
		}
	}
	if (port_count >= SCOPE_MAX_ENTRIES) {
		err = -ENOSPC;
		goto unlock;
	}
	hash_add_rcu(port_ht, &e->node, port);
	port_count++;
unlock:
	spin_unlock_irqrestore(&scope_lock, flags);
	if (err)
		kfree(e);
	return err;
}

static int scope_del_port_val(u16 port)
{
	struct scope_port_entry *cur;
	unsigned long flags;
	int err = -ENOENT;

	if (!port)
		return -EINVAL;

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(port_ht, cur, node, port) {
		if (cur->port != port)
			continue;
		hash_del_rcu(&cur->node);
		port_count--;
		call_rcu(&cur->rcu, scope_port_rcu_free);
		err = 0;
		break;
	}
	spin_unlock_irqrestore(&scope_lock, flags);
	return err;
}

static int scope_add_mm_target(struct task_struct *task, struct mm_struct *mm)
{
	struct scope_mm_entry *e, *cur;
	unsigned long flags;
	int err = 0;

	e = kzalloc(sizeof(*e), GFP_KERNEL);
	if (!e)
		return -ENOMEM;

	get_task_struct(task);
	mmgrab(mm); /* pins mm metadata only; caller drops mm_users immediately */
	e->task = task;
	e->mm = mm;
	INIT_WORK(&e->free_work, scope_mm_free_work);

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(mm_ht, cur, node, (unsigned long)mm) {
		if (cur->mm == mm) {
			err = -EEXIST;
			goto unlock;
		}
	}
	if (mm_count >= SCOPE_MAX_ENTRIES) {
		err = -ENOSPC;
		goto unlock;
	}
	hash_add_rcu(mm_ht, &e->node, (unsigned long)mm);
	mm_count++;
unlock:
	spin_unlock_irqrestore(&scope_lock, flags);
	if (err)
		scope_mm_free_work(&e->free_work);
	return err;
}

static int scope_del_mm_target(struct mm_struct *mm)
{
	struct scope_mm_entry *cur;
	unsigned long flags;
	int err = -ENOENT;

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(mm_ht, cur, node, (unsigned long)mm) {
		if (cur->mm != mm)
			continue;
		hash_del_rcu(&cur->node);
		mm_count--;
		call_rcu(&cur->rcu, scope_mm_rcu_free);
		err = 0;
		break;
	}
	spin_unlock_irqrestore(&scope_lock, flags);
	return err;
}

static struct task_struct *scope_resolve_pid(pid_t nr)
{
	struct pid *pid;
	struct task_struct *task;

	if (nr <= 0)
		return NULL;
	pid = find_get_pid(nr);
	if (!pid)
		return NULL;
	task = get_pid_task(pid, PIDTYPE_TGID);
	if (!task)
		task = get_pid_task(pid, PIDTYPE_PID);
	put_pid(pid);
	return task;
}

int ace3v_scope_register_current(u16 local_port)
{
	struct pid *pid;
	int err;

	if (!current->mm)
		return -EINVAL;
	pid = get_task_pid(current, PIDTYPE_PID);
	if (!pid)
		return -ESRCH;
	err = scope_add_task_pid(current, pid);
	put_pid(pid);
	if (err)
		return err;

	err = scope_add_mm_target(current, current->mm);
	if (err && err != -EEXIST) {
		scope_del_task_pid(current);
		return err;
	}
	err = scope_add_uid_val(current_uid());
	if (err && err != -EEXIST) {
		scope_del_mm_target(current->mm);
		scope_del_task_pid(current);
		return err;
	}
	if (local_port) {
		err = scope_add_port_val(local_port);
		if (err && err != -EEXIST) {
			scope_del_mm_target(current->mm);
			scope_del_task_pid(current);
			return err;
		}
	}
	return 0;
}

bool ace3v_scope_registered_current(void)
{
	struct scope_pid_entry *e;
	bool found = false;

	rcu_read_lock();
	hash_for_each_possible_rcu(pid_ht, e, node, (unsigned long)current) {
		if (e->task == current) {
			found = true;
			break;
		}
	}
	rcu_read_unlock();
	return found;
}

void ace3v_scope_task_cleanup(struct task_struct *task)
{
	struct scope_pid_entry *pe;
	struct scope_mm_entry *me;
	struct hlist_node *tmp;
	unsigned long flags;
	int bkt;

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(pid_ht, pe, node, (unsigned long)task) {
		if (pe->task != task)
			continue;
		hash_del_rcu(&pe->node);
		pid_count--;
		call_rcu(&pe->rcu, scope_pid_rcu_free);
		break;
	}
	hash_for_each_safe(mm_ht, bkt, tmp, me, node) {
		if (me->task != task)
			continue;
		hash_del_rcu(&me->node);
		mm_count--;
		call_rcu(&me->rcu, scope_mm_rcu_free);
	}
	spin_unlock_irqrestore(&scope_lock, flags);
}

void ace3v_scope_unregister_current(void)
{
	ace3v_scope_task_cleanup(current);
}

bool ace3v_scope_is_restricted_caller(void)
{
	return from_kuid_munged(current_user_ns(), current_uid()) >= 10000 &&
	       !capable(CAP_SYS_ADMIN);
}

static bool scope_uid_matched_rcu(kuid_t uid)
{
	struct scope_uid_entry *e;

	hash_for_each_possible_rcu(uid_ht, e, node, __kuid_val(uid)) {
		if (uid_eq(e->uid, uid))
			return true;
	}
	return false;
}

static bool scope_task_matched_rcu(struct task_struct *task)
{
	struct scope_pid_entry *e;
	struct task_struct *leader = task->group_leader;

	hash_for_each_possible_rcu(pid_ht, e, node, (unsigned long)task) {
		if (e->task == task)
			return true;
	}
	if (leader && leader != task) {
		hash_for_each_possible_rcu(pid_ht, e, node, (unsigned long)leader) {
			if (e->task == leader)
				return true;
		}
	}
	return false;
}

bool ace3v_scope_task_hidden(struct task_struct *task)
{
	bool hidden;

	if (!task || same_thread_group(task, current))
		return false;
	if (!ace3v_scope_is_restricted_caller())
		return false;

	rcu_read_lock();
	hidden = scope_task_matched_rcu(task) ||
		 scope_uid_matched_rcu(task_uid(task));
	rcu_read_unlock();
	return hidden;
}

bool ace3v_scope_sock_hidden(struct sock *sk, bool check_port)
{
	struct scope_port_entry *pe;
	bool hidden = false;
	u16 port;

	if (!sk || !ace3v_scope_is_restricted_caller())
		return false;

	rcu_read_lock();
	if (check_port) {
		port = sk->sk_num;
		if (port) {
			hash_for_each_possible_rcu(port_ht, pe, node, port) {
				if (pe->port == port) {
					hidden = true;
					goto out;
				}
			}
		}
	}
	if (sk_fullsock(sk) && scope_uid_matched_rcu(sock_i_uid(sk)))
		hidden = true;
out:
	rcu_read_unlock();
	return hidden;
}

static bool scope_mm_matched(struct mm_struct *mm)
{
	struct scope_mm_entry *e;
	bool found = false;

	if (!mm)
		return false;

	rcu_read_lock();
	hash_for_each_possible_rcu(mm_ht, e, node, (unsigned long)mm) {
		if (e->mm == mm) {
			found = true;
			break;
		}
	}
	rcu_read_unlock();
	return found;
}

static bool scope_caller_authorized(void)
{
	bool ok;

	if (!uid_eq(current_uid(), GLOBAL_ROOT_UID))
		return false;
	if (ace3v_scope_registered_current())
		return true;

	rcu_read_lock();
	ok = scope_task_matched_rcu(current);
	rcu_read_unlock();
	return ok;
}

static int scope_resolve_target_mm(pid_t nr, struct mm_struct **mm_out)
{
	struct task_struct *task;
	struct mm_struct *mm;

	task = scope_resolve_pid(nr);
	if (!task)
		return -ESRCH;

	mm = get_task_mm(task);
	put_task_struct(task);
	if (!mm)
		return -EINVAL;

	if (!scope_mm_matched(mm)) {
		mmput(mm);
		return -EPERM;
	}

	*mm_out = mm;
	return 0;
}

static bool scope_copy_mapped_pfn(unsigned long pfn, unsigned long addr,
				  void *kbuf, size_t chunk)
{
	void *kaddr;

	if (!pfn_valid(pfn))
		return false;
	kaddr = kmap_local_page(pfn_to_page(pfn));
	memcpy(kbuf, (const char *)kaddr + (addr & ~PAGE_MASK), chunk);
	kunmap_local(kaddr);
	return true;
}

static int scope_read_user_chunk(struct mm_struct *mm, unsigned long uaddr,
				 void *kbuf, size_t chunk)
{
	struct vm_area_struct *vma;
	unsigned long addr;
	pgd_t *pgd, pgdval;
	p4d_t *p4d, p4dval;
	pud_t *pud, pudval;
	pmd_t *pmd, pmdval;
	pte_t *ptep, pte;
	spinlock_t *ptl;
	bool valid = false;
	int ret;

	addr = untagged_addr(uaddr);
	ret = mmap_read_lock_killable(mm);
	if (ret)
		return ret;

	vma = vma_lookup(mm, addr);
	if (!vma || (vma->vm_flags & (VM_IO | VM_PFNMAP)) ||
	    !(vma->vm_flags & (VM_READ | VM_EXEC)))
		goto out_fault;

	pgd = pgd_offset(mm, addr);
	pgdval = READ_ONCE(*pgd);
	if (pgd_none(pgdval) || unlikely(pgd_bad(pgdval)))
		goto out_fault;

	p4d = p4d_offset(pgd, addr);
	p4dval = READ_ONCE(*p4d);
	if (p4d_none(p4dval) || unlikely(p4d_bad(p4dval)))
		goto out_fault;

	pud = pud_offset(p4d, addr);
	pudval = READ_ONCE(*pud);
	if (pud_none(pudval))
		goto out_fault;
	if (pud_leaf(pudval)) {
		ptl = pud_lock(mm, pud);
		pudval = READ_ONCE(*pud);
		if (pud_leaf(pudval)) {
			if (pud_present(pudval)
#ifdef pud_valid
			    && pud_valid(pudval)
#endif
			) {
#ifdef pud_pfn
				valid = scope_copy_mapped_pfn(
					pud_pfn(pudval) + ((addr & ~PUD_MASK) >> PAGE_SHIFT),
					addr, kbuf, chunk);
#endif
			}
			spin_unlock(ptl);
			mmap_read_unlock(mm);
			return valid ? 0 : -EFAULT;
		}
		spin_unlock(ptl);
		pudval = READ_ONCE(*pud);
	}
	if (pud_none(pudval) || pud_leaf(pudval) || !pud_present(pudval) ||
	    unlikely(pud_bad(pudval)))
		goto out_fault;

	pmd = pmd_offset(pud, addr);
	pmdval = READ_ONCE(*pmd);
	if (pmd_none(pmdval))
		goto out_fault;
	if (pmd_leaf(pmdval)) {
		ptl = pmd_lock(mm, pmd);
		pmdval = READ_ONCE(*pmd);
		if (pmd_leaf(pmdval)) {
			if (pmd_present(pmdval)
#ifdef pte_valid
			    && pte_valid(pmd_pte(pmdval))
#endif
			) {
#ifdef pmd_pfn
				valid = scope_copy_mapped_pfn(
					pmd_pfn(pmdval) + ((addr & ~PMD_MASK) >> PAGE_SHIFT),
					addr, kbuf, chunk);
#endif
			}
			spin_unlock(ptl);
			mmap_read_unlock(mm);
			return valid ? 0 : -EFAULT;
		}
		spin_unlock(ptl);
		pmdval = READ_ONCE(*pmd);
	}
	if (pmd_none(pmdval) || pmd_leaf(pmdval) || !pmd_present(pmdval) ||
	    unlikely(pmd_bad(pmdval)))
		goto out_fault;

	ptep = pte_offset_map_lock(mm, &pmdval, addr, &ptl);
	pte = ptep_get(ptep);
	if (pte_present(pte)
#ifdef pte_valid
	    && pte_valid(pte)
#endif
	)
		valid = scope_copy_mapped_pfn(pte_pfn(pte), addr, kbuf, chunk);
	pte_unmap_unlock(ptep, ptl);
	mmap_read_unlock(mm);
	return valid ? 0 : -EFAULT;

out_fault:
	mmap_read_unlock(mm);
	return -EFAULT;
}

static long scope_cmd_read_mem(unsigned long arg3)
{
	struct ace3v_scope_read_batch batch;
	struct ace3v_scope_read_op *ops = NULL;
	struct mm_struct *mm = NULL;
	void *kbuf = NULL;
	long ret = 0;
	u32 i;

	if (!scope_caller_authorized())
		return -EPERM;
	if (!arg3)
		return -EINVAL;
	if (copy_from_user(&batch, (const void __user *)arg3, sizeof(batch)))
		return -EFAULT;
	if (!batch.count || batch.count > ACE3V_SCOPE_READ_MAX_OPS || !batch.ops_ptr)
		return -EINVAL;
	if (!batch.flags || batch.flags > (u32)INT_MAX)
		return -EINVAL;

	ret = scope_resolve_target_mm((pid_t)batch.flags, &mm);
	if (ret)
		return ret;

	ops = kcalloc(batch.count, sizeof(*ops), GFP_KERNEL);
	kbuf = kmalloc(PAGE_SIZE, GFP_KERNEL);
	if (!ops || !kbuf) {
		ret = -ENOMEM;
		goto out;
	}
	if (copy_from_user(ops, (const void __user *)(unsigned long)batch.ops_ptr,
			   batch.count * sizeof(*ops))) {
		ret = -EFAULT;
		goto out;
	}

	for (i = 0; i < batch.count; i++) {
		u64 done = 0;
		u64 size = ops[i].size;

		ops[i].bytes_read = 0;
		ops[i].err = 0;
		if (!size)
			continue;
		if (size > ACE3V_SCOPE_READ_MAX_OP_BYTES) {
			ops[i].err = -EINVAL;
			continue;
		}
		if (!ops[i].remote_addr || !ops[i].local_buf ||
		    ops[i].remote_addr + size < ops[i].remote_addr ||
		    ops[i].local_buf + size < ops[i].local_buf ||
		    ops[i].remote_addr + size > ULONG_MAX) {
			ops[i].err = -EFAULT;
			continue;
		}

		while (done < size) {
			unsigned long cur = (unsigned long)(ops[i].remote_addr + done);
			size_t page_off = cur & ~PAGE_MASK;
			size_t chunk = min_t(size_t, (size_t)(size - done), PAGE_SIZE - page_off);
			int chunk_ret = scope_read_user_chunk(mm, cur, kbuf, chunk);

			if (chunk_ret) {
				ops[i].err = chunk_ret;
				break;
			}
			if (copy_to_user((void __user *)(unsigned long)(ops[i].local_buf + done),
					 kbuf, chunk)) {
				ops[i].err = -EFAULT;
				break;
			}
			done += chunk;
		}
		ops[i].bytes_read = done;
		if (ops[i].err == -EINTR) {
			ret = -EINTR;
			break;
		}
	}

	if (copy_to_user((void __user *)(unsigned long)batch.ops_ptr,
			 ops, batch.count * sizeof(*ops)) && !ret)
		ret = -EFAULT;

out:
	kfree(kbuf);
	kfree(ops);
	mmput(mm);
	return ret;
}

static long scope_cmd_find_module(unsigned long arg3)
{
	struct ace3v_scope_mod_query q;
	struct mm_struct *mm = NULL;
	struct vm_area_struct *vma;
	u64 zero_start = 0, zero_end = 0;
	u64 any_start = 0, any_end = 0;
	bool found_zero = false, found_any = false;
	size_t nlen;
	long ret;

	if (!scope_caller_authorized())
		return -EPERM;
	if (!arg3)
		return -EINVAL;
	if (copy_from_user(&q, (const void __user *)arg3, sizeof(q)))
		return -EFAULT;
	if (q.pid <= 0 || q.flags)
		return -EINVAL;
	nlen = strnlen(q.name, sizeof(q.name));
	if (!nlen || nlen >= sizeof(q.name))
		return -EINVAL;

	ret = scope_resolve_target_mm((pid_t)q.pid, &mm);
	if (ret)
		return ret;

	ret = mmap_read_lock_killable(mm);
	if (ret) {
		mmput(mm);
		return ret;
	}

	{
		MA_STATE(mas, &mm->mm_mt, 0, 0);

		while ((vma = mas_find(&mas, ULONG_MAX)) != NULL) {
			struct dentry *dentry;
			bool match;

			if (!vma->vm_file)
				continue;
			dentry = vma->vm_file->f_path.dentry;
			if (!dentry)
				continue;
			spin_lock(&dentry->d_lock);
			match = (strcmp(dentry->d_name.name, q.name) == 0);
			spin_unlock(&dentry->d_lock);
			if (!match)
				continue;

			if (vma->vm_pgoff == 0) {
				zero_start = vma->vm_start;
				zero_end = vma->vm_end;
				found_zero = true;
				break;
			}
			if (!found_any) {
				any_start = vma->vm_start;
				any_end = vma->vm_end;
				found_any = true;
			}
		}
	}

	mmap_read_unlock(mm);
	mmput(mm);

	if (!found_zero && !found_any)
		return -ENOENT;

	q.start = found_zero ? zero_start : any_start;
	q.end = found_zero ? zero_end : any_end;
	if (copy_to_user((void __user *)arg3, &q, sizeof(q)))
		return -EFAULT;
	return 0;
}

bool ace3v_scope_mm_scoped(struct mm_struct *mm)
{
	if (!ace3v_scope_is_restricted_caller())
		return false;

	return scope_mm_matched(mm);
}

static void scope_reset_all(void)
{
	struct scope_pid_entry *pe;
	struct scope_uid_entry *ue;
	struct scope_port_entry *pte;
	struct scope_mm_entry *me;
	struct hlist_node *tmp;
	unsigned long flags;
	int bkt;

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_safe(pid_ht, bkt, tmp, pe, node) {
		hash_del_rcu(&pe->node);
		call_rcu(&pe->rcu, scope_pid_rcu_free);
	}
	hash_for_each_safe(uid_ht, bkt, tmp, ue, node) {
		hash_del_rcu(&ue->node);
		call_rcu(&ue->rcu, scope_uid_rcu_free);
	}
	hash_for_each_safe(port_ht, bkt, tmp, pte, node) {
		hash_del_rcu(&pte->node);
		call_rcu(&pte->rcu, scope_port_rcu_free);
	}
	hash_for_each_safe(mm_ht, bkt, tmp, me, node) {
		hash_del_rcu(&me->node);
		call_rcu(&me->rcu, scope_mm_rcu_free);
	}
	pid_count = 0;
	uid_count = 0;
	port_count = 0;
	mm_count = 0;
	spin_unlock_irqrestore(&scope_lock, flags);
}

long ace3v_scope_prctl(unsigned long cmd, unsigned long arg3,
		       unsigned long arg4, unsigned long arg5)
{
	struct task_struct *task;
	struct mm_struct *mm;
	struct pid *pid;
	struct ace3v_scope_status st;
	unsigned long flags;
	kuid_t kuid;
	long ret;

	if (!uid_eq(current_uid(), GLOBAL_ROOT_UID))
		return -EINVAL;
	if (arg4 || arg5)
		return -EINVAL;

	switch (cmd) {
	case ACE3V_SCOPE_CMD_ADD_PID:
		task = scope_resolve_pid((pid_t)arg3);
		if (!task)
			return -ESRCH;
		pid = get_task_pid(task, PIDTYPE_PID);
		if (!pid) {
			put_task_struct(task);
			return -ESRCH;
		}
		ret = scope_add_task_pid(task, pid);
		put_pid(pid);
		put_task_struct(task);
		return ret;

	case ACE3V_SCOPE_CMD_DEL_PID:
		task = scope_resolve_pid((pid_t)arg3);
		if (!task)
			return -ESRCH;
		ret = scope_del_task_pid(task);
		put_task_struct(task);
		return ret;

	case ACE3V_SCOPE_CMD_ADD_UID:
		kuid = make_kuid(current_user_ns(), (uid_t)arg3);
		if (!uid_valid(kuid))
			return -EINVAL;
		return scope_add_uid_val(kuid);

	case ACE3V_SCOPE_CMD_DEL_UID:
		kuid = make_kuid(current_user_ns(), (uid_t)arg3);
		if (!uid_valid(kuid))
			return -EINVAL;
		return scope_del_uid_val(kuid);

	case ACE3V_SCOPE_CMD_ADD_PORT:
		if (!arg3 || arg3 > U16_MAX)
			return -EINVAL;
		return scope_add_port_val((u16)arg3);

	case ACE3V_SCOPE_CMD_DEL_PORT:
		if (!arg3 || arg3 > U16_MAX)
			return -EINVAL;
		return scope_del_port_val((u16)arg3);

	case ACE3V_SCOPE_CMD_ADD_TARGET_MM:
		task = scope_resolve_pid((pid_t)arg3);
		if (!task)
			return -ESRCH;
		mm = get_task_mm(task);
		if (!mm) {
			put_task_struct(task);
			return -EINVAL;
		}
		ret = scope_add_mm_target(task, mm);
		mmput(mm);
		put_task_struct(task);
		return ret;

	case ACE3V_SCOPE_CMD_DEL_TARGET_MM:
		task = scope_resolve_pid((pid_t)arg3);
		if (!task)
			return -ESRCH;
		mm = get_task_mm(task);
		if (!mm) {
			put_task_struct(task);
			return -EINVAL;
		}
		ret = scope_del_mm_target(mm);
		mmput(mm);
		put_task_struct(task);
		return ret;

	case ACE3V_SCOPE_CMD_GET_STATUS:
		if (!arg3)
			return -EINVAL;
		spin_lock_irqsave(&scope_lock, flags);
		st.version = ACE3V_SCOPE_STATUS_VERSION;
		st.pid_count = pid_count;
		st.uid_count = uid_count;
		st.port_count = port_count;
		st.mm_count = mm_count;
		st.session_count = pid_count;
		spin_unlock_irqrestore(&scope_lock, flags);
		if (copy_to_user((void __user *)arg3, &st, sizeof(st)))
			return -EFAULT;
		return 0;

	case ACE3V_SCOPE_CMD_RESET_ALL:
		scope_reset_all();
		return 0;

	case ACE3V_SCOPE_CMD_READ_MEM:
		return scope_cmd_read_mem(arg3);

	case ACE3V_SCOPE_CMD_FIND_MODULE:
		return scope_cmd_find_module(arg3);

	default:
		return -EINVAL;
	}
}
