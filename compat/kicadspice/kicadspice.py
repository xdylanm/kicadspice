"""The last kicadspice release: its command only says that the project is now spiceanalyst."""

import sys

MESSAGE = """\
kicadspice is now called spiceanalyst, and this command no longer does anything.
Install the new package:
    uv tool uninstall kicadspice
    uv tool install spiceanalyst
(or the same with pipx or pip), then run `spiceanalyst` instead of `kicadspice`.
Your study configs work as they are. For the KiCad plugin and other settings, see
https://github.com/xdylanm/spiceanalyst/blob/main/docs/usage.md#upgrading-from-kicadspice
"""


def main() -> int:
    sys.stderr.write(MESSAGE)
    return 1


if __name__ == "__main__":
    sys.exit(main())
