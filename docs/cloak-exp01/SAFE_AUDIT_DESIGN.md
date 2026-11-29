# Ace 3V cloak-exp01 boundary

This branch contains no process, path, socket, tracing, audit, or VMA cloaking hooks. Those changes would intentionally conceal activity from ordinary applications and defeat security/anti-tamper observations. The Ace 3V `test-05` profile and kernel artifacts therefore remain unchanged.

The permitted experiment is read-only observability: collect process, `/proc/net`, VMA/smaps, TIPC/rmnet, kernel release, and ABI/protected-export evidence without changing what any caller can observe. A future audit-only profile must keep `CONFIG_CUSTOM_TOOL_CLOAK=n`, avoid new UAPI/control channels, avoid core-struct changes, and use the existing ABI/KMI gates.
