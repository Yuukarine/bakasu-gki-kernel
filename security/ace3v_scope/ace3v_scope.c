// SPDX-License-Identifier: GPL-2.0-only
/* Internal bookkeeping only. Nothing hides tasks, sockets, mappings or audits. */
#include <linux/cred.h>
#include <linux/hashtable.h>
#include <linux/pid.h>
#include <linux/rcupdate.h>
#include <linux/sched.h>
#include <linux/sched/mm.h>
#include <linux/sched/task.h>
#include <linux/slab.h>
#include <linux/spinlock.h>
#include <linux/workqueue.h>
#include "ace3v_scope.h"

#define SCOPE_HASH_BITS 6
#define SCOPE_MAX_SESSIONS 1024U

struct scope_session {
	struct hlist_node pid_node;
	struct hlist_node uid_node;
	struct hlist_node port_node;
	struct hlist_node mm_node;
	struct rcu_head rcu;
	struct work_struct free_work;
	struct task_struct *task;
	struct pid *pid;
	struct mm_struct *mm;
	kuid_t uid;
	u16 local_port;
};

/* PID index uses a referenced task identity, NOT a recyclable numeric PID.
 * de_thread() may change current's PID during exec; task identity stays stable.
 * The PID and mm references also prevent stale object identity reuse.
 */
static DEFINE_HASHTABLE(pid_ht, SCOPE_HASH_BITS);
static DEFINE_HASHTABLE(uid_ht, SCOPE_HASH_BITS);
static DEFINE_HASHTABLE(port_ht, SCOPE_HASH_BITS);
static DEFINE_HASHTABLE(mm_ht, SCOPE_HASH_BITS);
static DEFINE_SPINLOCK(scope_lock);
static unsigned int session_count;

static void scope_free_work(struct work_struct *work)
{
	struct scope_session *s = container_of(work, struct scope_session, free_work);

	/* All potentially final reference drops occur in process context, after
	 * an RCU grace period; never while holding scope_lock or inside RCU.
	 */
	mmdrop(s->mm);
	put_pid(s->pid);
	put_task_struct(s->task);
	kfree(s);
}

static void scope_rcu_free(struct rcu_head *rcu)
{
	struct scope_session *s = container_of(rcu, struct scope_session, rcu);

	queue_work(system_unbound_wq, &s->free_work);
}

int ace3v_scope_register_current(u16 local_port)
{
	struct scope_session *s, *existing;
	unsigned long flags;
	int error = 0;

	if (!current->mm)
		return -EINVAL;
	s = kzalloc(sizeof(*s), GFP_KERNEL);
	if (!s)
		return -ENOMEM;
	s->task = current;
	get_task_struct(s->task);
	s->pid = get_task_pid(current, PIDTYPE_PID);
	s->mm = current->mm;
	mmgrab(s->mm); /* pins metadata, NOT mm_users/address space mappings */
	s->uid = current_uid();
	s->local_port = local_port;
	INIT_WORK(&s->free_work, scope_free_work);

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(pid_ht, existing, pid_node, (unsigned long)current) {
		if (existing->task == current) {
			error = -EEXIST;
			goto unlock;
		}
	}
	if (session_count >= SCOPE_MAX_SESSIONS) {
		error = -ENOSPC;
		goto unlock;
	}
	hash_add_rcu(pid_ht, &s->pid_node, (unsigned long)s->task);
	hash_add_rcu(uid_ht, &s->uid_node, __kuid_val(s->uid));
	if (local_port)
		hash_add_rcu(port_ht, &s->port_node, local_port);
	hash_add_rcu(mm_ht, &s->mm_node, (unsigned long)s->mm);
	session_count++;
unlock:
	spin_unlock_irqrestore(&scope_lock, flags);
	if (error)
		scope_free_work(&s->free_work); /* not published; no RCU wait needed */
	return error;
}

bool ace3v_scope_registered_current(void)
{
	struct scope_session *s;
	bool found = false;

	rcu_read_lock();
	hash_for_each_possible_rcu(pid_ht, s, pid_node, (unsigned long)current) {
		if (s->task == current) {
			found = true;
			break;
		}
	}
	rcu_read_unlock();
	return found;
}

void ace3v_scope_task_cleanup(struct task_struct *task)
{
	struct scope_session *s;
	unsigned long flags;

	spin_lock_irqsave(&scope_lock, flags);
	hash_for_each_possible(pid_ht, s, pid_node, (unsigned long)task) {
		if (s->task != task)
			continue;
		hash_del_rcu(&s->pid_node);
		hash_del_rcu(&s->uid_node);
		if (s->local_port)
			hash_del_rcu(&s->port_node);
		hash_del_rcu(&s->mm_node);
		session_count--;
		call_rcu(&s->rcu, scope_rcu_free);
		break;
	}
	spin_unlock_irqrestore(&scope_lock, flags);
}

void ace3v_scope_unregister_current(void)
{
	ace3v_scope_task_cleanup(current);
}
