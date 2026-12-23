## 1. Regression tests (fail before the fix)

- [ ] 1.1 A stub server that resets every connection for a while and then closes: `_stop_one` returns true only after it has closed
- [ ] 1.2 A stub that keeps resetting past the deadline: `_stop_one` returns false
- [ ] 1.3 A stopped server's record is removed, and a newer server's record for the same root is kept
- [ ] 1.4 Another server answering on the port counts as stopped

## 2. Implementation

- [ ] 2.1 `_stop_one` waits until the port can be bound or another server answers on it, then removes the record

## 3. Verification

- [ ] 3.1 Run the launcher, MCP, CLI and plugin tests, and repeat `test_link_starts_a_server_and_finds_it_again` 10 times
- [ ] 3.2 Measure the time a stop takes before and after
- [ ] 3.3 `openspec validate fix-server-stop-reset --strict`
