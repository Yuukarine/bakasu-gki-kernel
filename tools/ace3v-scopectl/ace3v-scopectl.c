/* tools/ace3v-scopectl/ace3v-scopectl.c */
#define _GNU_SOURCE
#include <errno.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef ACE3V_SCOPE_TEST_MOCK
int prctl(int option, unsigned long arg2, unsigned long arg3,
	  unsigned long arg4, unsigned long arg5);
#else
#include <sys/prctl.h>
#endif

#define ACE3V_SCOPE_PRCTL_OPTION	0x41434533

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

struct cmd_spec {
	const char *name;
	enum ace3v_scope_cmd cmd;
	unsigned long min_val;
	unsigned long max_val;
	int needs_arg;
};

static const struct cmd_spec CMD_TABLE[] = {
	{ "add-pid",    ACE3V_SCOPE_CMD_ADD_PID,       1, (unsigned long)INT_MAX, 1 },
	{ "del-pid",    ACE3V_SCOPE_CMD_DEL_PID,       1, (unsigned long)INT_MAX, 1 },
	{ "add-uid",    ACE3V_SCOPE_CMD_ADD_UID,       0, (unsigned long)UINT32_MAX, 1 },
	{ "del-uid",    ACE3V_SCOPE_CMD_DEL_UID,       0, (unsigned long)UINT32_MAX, 1 },
	{ "add-port",   ACE3V_SCOPE_CMD_ADD_PORT,      1, 65535UL, 1 },
	{ "del-port",   ACE3V_SCOPE_CMD_DEL_PORT,      1, 65535UL, 1 },
	{ "add-target", ACE3V_SCOPE_CMD_ADD_TARGET_MM, 1, (unsigned long)INT_MAX, 1 },
	{ "del-target", ACE3V_SCOPE_CMD_DEL_TARGET_MM, 1, (unsigned long)INT_MAX, 1 },
	{ "status",     ACE3V_SCOPE_CMD_GET_STATUS,    0, 0, 0 },
	{ "reset",      ACE3V_SCOPE_CMD_RESET_ALL,     0, 0, 0 },
};

static int parse_u64_range(const char *s, unsigned long lo, unsigned long hi,
			   unsigned long *out)
{
	char *end = NULL;
	unsigned long long val;

	if (!s || *s == '\0' || *s == '-')
		return -1;
	errno = 0;
	val = strtoull(s, &end, 10);
	if (errno != 0 || !end || *end != '\0')
		return -1;
	if (val < lo || val > hi)
		return -1;
	*out = (unsigned long)val;
	return 0;
}

static void usage(const char *prog)
{
	fprintf(stderr,
		"usage: %s <add-pid|del-pid|add-uid|del-uid|add-port|del-port|add-target|del-target> <val>\n"
		"       %s <status|reset>\n",
		prog, prog);
}

int main(int argc, char **argv)
{
	const struct cmd_spec *spec = NULL;
	unsigned long arg3 = 0;
	struct ace3v_scope_status st;
	size_t i;

	if (argc < 2) {
		usage(argv[0]);
		return 2;
	}

	for (i = 0; i < sizeof(CMD_TABLE) / sizeof(CMD_TABLE[0]); i++) {
		if (strcmp(argv[1], CMD_TABLE[i].name) == 0) {
			spec = &CMD_TABLE[i];
			break;
		}
	}
	if (!spec) {
		usage(argv[0]);
		return 2;
	}

	if (spec->needs_arg) {
		if (argc != 3 ||
		    parse_u64_range(argv[2], spec->min_val, spec->max_val, &arg3) != 0) {
			fprintf(stderr, "invalid argument for %s\n", spec->name);
			return 2;
		}
	} else {
		if (argc != 2) {
			usage(argv[0]);
			return 2;
		}
		if (spec->cmd == ACE3V_SCOPE_CMD_GET_STATUS) {
			memset(&st, 0, sizeof(st));
			arg3 = (unsigned long)(uintptr_t)&st;
		}
	}

	if (prctl(ACE3V_SCOPE_PRCTL_OPTION, (unsigned long)spec->cmd, arg3, 0, 0) != 0) {
		fprintf(stderr, "ace3v-scopectl %s failed: %s\n",
			spec->name, strerror(errno));
		return 1;
	}

	if (spec->cmd == ACE3V_SCOPE_CMD_GET_STATUS) {
		printf("{\"version\":%u,\"pid_count\":%u,\"uid_count\":%u,"
		       "\"port_count\":%u,\"mm_count\":%u,\"session_count\":%u}\n",
		       st.version, st.pid_count, st.uid_count,
		       st.port_count, st.mm_count, st.session_count);
	}
	return 0;
}
