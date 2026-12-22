## 1. Implementation

- [x] 1.1 In `cli._prepare`, write the netlist copy as `kicadspice-netlist.cir` and the harness as `kicadspice-harness.cir` in the run's temporary directory
- [x] 1.2 Note in `run_ngspice`'s docstring that raw and log are named after the netlist, so callers give an ASCII file name
- [x] 1.3 Check the other `run_ngspice` callers (sweeps, web UI, MCP, stimulus preview) and anything that relied on the old names

## 2. Tests

- [x] 2.1 Update tests that assert `<stem>.harness.cir` or `<tmp>/<netlist name>`
- [x] 2.2 Unit test: for a netlist named with `μ` and CJK characters, with and without sources, every path on the ngspice command line has an ASCII file name (any platform), for single runs and for sweep points
- [x] 2.3 End-to-end test: the opa_ckts project renamed `opa μ 放大器` exports and runs op, tran and ac with kicad-cli and ngspice
- [x] 2.4 Run the full suite (the strict xfail `test_study_runs_with_non_cp1252_temp_dir` still xfails) and `openspec validate --specs --strict`
