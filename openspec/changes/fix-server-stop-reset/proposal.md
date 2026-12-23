## Why

The launcher reports a server as stopped after the first failed request to it. On Windows a port that is closing can still accept a connection and then reset or drop it, so that failure does not prove the server is gone. A request sent right after "Stopped" can then fail with a connection reset, which the MCP server does not retry because the request may have been executed (#167). It has caused a false CI failure.

## What Changes

- Stopping a server reports success only once the server no longer listens on its port, or another server answers there. A reset, dropped or timed-out request no longer counts as stopped.
- The launcher removes the stopped server's registry record if the server has not done so yet.
- The MCP server still repeats only a refused request.

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `ui-launcher`: "List and stop servers" says when a server counts as stopped.

## Impact

- `src/kicadspice/launcher.py` (`_stop_one`), used by `kicadspice ui --stop` with and without `--all`.
- Tests: `tests/test_launcher.py`.
- No new dependencies and no change to commands or output.
