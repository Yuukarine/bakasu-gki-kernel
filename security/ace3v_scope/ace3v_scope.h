/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef _ACE3V_SCOPE_H
#define _ACE3V_SCOPE_H

#include <linux/errno.h>
#include <linux/types.h>

#define ACE3V_SCOPE_PRCTL_OPTION	0x41434533
#define ACE3V_SCOPE_STATUS_VERSION	1U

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
	__u32 version;
	__u32 pid_count;
	__u32 uid_count;
	__u32 port_count;
	__u32 mm_count;
	__u32 session_count;
};

struct mm_struct;
struct sock;
struct task_struct;

#ifdef CONFIG_ACE3V_SCOPE
int ace3v_scope_register_current(u16 local_port);
void ace3v_scope_unregister_current(void);
bool ace3v_scope_registered_current(void);
void ace3v_scope_task_cleanup(struct task_struct *task);

bool ace3v_scope_is_restricted_caller(void);
bool ace3v_scope_task_hidden(struct task_struct *task);
bool ace3v_scope_sock_hidden(struct sock *sk, bool check_port);
bool ace3v_scope_mm_scoped(struct mm_struct *mm);
long ace3v_scope_prctl(unsigned long cmd, unsigned long arg3,
		       unsigned long arg4, unsigned long arg5);
#else
static inline int ace3v_scope_register_current(u16 local_port)
{
	return -EOPNOTSUPP;
}
static inline void ace3v_scope_unregister_current(void) { }
static inline bool ace3v_scope_registered_current(void) { return false; }
static inline void ace3v_scope_task_cleanup(struct task_struct *task) { }
static inline bool ace3v_scope_is_restricted_caller(void) { return false; }
static inline bool ace3v_scope_task_hidden(struct task_struct *task) { return false; }
static inline bool ace3v_scope_sock_hidden(struct sock *sk, bool check_port) { return false; }
static inline bool ace3v_scope_mm_scoped(struct mm_struct *mm) { return false; }
static inline long ace3v_scope_prctl(unsigned long cmd, unsigned long arg3,
				     unsigned long arg4, unsigned long arg5)
{
	return -EINVAL;
}
#endif
#endif
