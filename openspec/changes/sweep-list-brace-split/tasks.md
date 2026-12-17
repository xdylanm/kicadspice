## 1. Nesting-aware split

- [ ] 1.1 Add `splitTopLevel` to `web/static/sweep.js` and use it in `setListText`; verify with a Node-run test in `tests/test_web_sweep.py` that `1k, {max(n,m)*1k}, 4k` gives three items, nested and parenthesised commas stay put, a stray `}` does not hide later commas, and `listText` → `setListText` round-trips
- [ ] 1.2 Use the helper in `shortValue` (`web/static/family.js`); verify with a test in `tests/test_web_family.py` that `{max(a, 0.12345)}` is shown unchanged and `0.56234132519, 1n` still shortens to `0.562, 1n`

## 2. Verification

- [ ] 2.1 Run the full pytest suite (with ngspice 47) and verify it passes with nothing skipped
