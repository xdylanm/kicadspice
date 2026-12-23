## Context

`_stop_one` posts to `/api/shutdown`, then polls `serves_root` for up to 15 s and returns true at the first false. `serves_root` is false for any `OSError`, including the resets, drops and timeouts of a port that is closing.

On Windows a refused loopback connection takes about 2 s to be reported, longer than the 1 s probe timeout, so a probe of a closed port times out and never reports "refused". Most of the time a stop took was that timeout.

## Goals / Non-Goals

**Goals:**
- After a successful stop, a request to the port is refused (or reaches another server).
- Stopping gets no slower.

**Non-Goals:**
- Waiting for the server's process to exit.
- Retrying requests in `ServerLink` after anything but a refusal.

## Decisions

**Test the port by binding it.** `_stop_one` returns true once `port_free` can bind the port, which fails for as long as the server's listening socket is open. It is immediate on every platform, and it is the test `start_server` already uses to choose a port.
- *Alternative: connect until the connection is refused.* On Windows this needs a probe timeout above 2 s and adds about a second to every stop.

**Another server on the port also means stopped.** If the port cannot be bound, the launcher asks it for its root. An HTTP answer that is not this root (another root, an error status, something that is not kicadspice's JSON) comes from another program. A failed or timed-out request proves nothing, so the launcher keeps waiting until the deadline. `serves_root` keeps its meaning for its other callers (list, start, the MCP server's check), which ask whether a server is usable now.

**Remove the record after the port closes.** The server closes its port before it removes its registry record. The old 1 s timeout hid that gap. `_stop_one` now calls `unregister_server` with the server's own token, so it cannot remove a newer server's record, and the server's own removal is then a no-op.

**No retry of a reset GET in `ServerLink`.** With this fix a stop made by the launcher leaves no window for it. What remains is a server that stops between the MCP server's check and its request. That is rare and the next call works, so it does not justify a second retry rule.

## Risks / Trade-offs

- [Another program that does not speak HTTP takes the port within moments of the server closing it] → Stopping reports failure after 15 s. The next command drops the stale record.
- [Stopping returns sooner, so the server's process may still be cleaning up for a moment] → It was never guaranteed to have exited. A new server for the root can start at once, since the port is free.
