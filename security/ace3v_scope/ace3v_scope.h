/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef _ACE3V_SCOPE_H
#define _ACE3V_SCOPE_H

#include <linux/errno.h>
#include <linux/types.h>

struct task_struct;

#ifdef CONFIG_ACE3V_SCOPE
/* Internal callers only; no exported symbols, UAPI or arbitrary-PID admission.
 * One session per registering task, optional local port (0 means none).
 * Registration may sleep; cleanup is non-sleeping and safe under tasklist_lock.
 */
int ace3v_scope_register_current(u16 local_port);
void ace3v_scope_unregister_current(void);
bool ace3v_scope_registered_current(void);
void ace3v_scope_task_cleanup(struct task_struct *task);
#else
static inline int ace3v_scope_register_current(u16 local_port)
{
	return -EOPNOTSUPP;
}
static inline void ace3v_scope_unregister_current(void) { }
static inline bool ace3v_scope_registered_current(void) { return false; }
static inline void ace3v_scope_task_cleanup(struct task_struct *task) { }
#endif
#endif
