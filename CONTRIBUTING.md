# Contributing to spiceanalyst

Thanks for your interest. spiceanalyst is in beta, so bug reports from real projects are the most useful contribution right now.

## Reporting a bug or asking for a feature

Open an [issue](https://github.com/xdylanm/spiceanalyst/issues/new/choose) and pick the bug report or feature request form. For a bug, the form asks for your operating system and the versions of spiceanalyst, KiCad and ngspice, because many problems depend on them. A small schematic and the study config that show the problem make it much quicker to fix.

## Changing the code

1. **Talk first for anything bigger than a small fix.** Open an issue, or comment on an existing one, so we can agree on the approach before you spend time on it.
2. **Set up a development install.** The [developer guide](docs/developers.md) covers installing the dev extra, ngspice 47 for the simulation tests, Node.js for the web tests, and how to test against each KiCad version.
3. **Work on a branch and open a pull request to `main`.** Every pull request runs the CI checks, and a change merges only once they pass. Pull requests are merged by rebase, so keep each commit focused, with a short subject in the imperative ("Fix the sweep cancel race").
4. **Add or update tests** for the behaviour you change, and run `pytest` before you push.
5. **Update the docs** when user-visible behaviour changes: the [usage guide](docs/usage.md) for the CLI, the config, the web UI and the agent interface, the [HTTP API](docs/api.md) for the server's endpoints, and [`CHANGELOG.md`](CHANGELOG.md) under the unreleased version.

A few conventions:

* spiceanalyst never changes the schematic. It reads the netlist KiCad exports and keeps everything else in its own files beside it. The [design principles](docs/design.md) say more.
* Text files spiceanalyst writes are UTF-8 with LF line endings on every platform.
* The maintainer plans larger changes as OpenSpec proposals in `openspec/`. You don't need to write one; describe the change in its issue or pull request.

## Licence

spiceanalyst is MIT licensed (see [LICENSE](LICENSE)). By contributing, you agree that your contributions are licensed under the same terms.
