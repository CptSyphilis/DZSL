from __future__ import annotations

import os
import random
import shutil
import sys
import time

from dzsl.core.constants import VERSION

LOGO = r"""
 ██████╗ ███████╗███████╗██╗
 ██╔══██╗╚══███╔╝██╔════╝██║
 ██║  ██║  ███╔╝ ███████╗██║
 ██║  ██║ ███╔╝  ╚════██║██║
 ██████╔╝███████╗███████║███████╗
 ╚═════╝ ╚══════╝╚══════╝╚══════╝"""

COMMANDS = [
    ("(none)", "Open DZSL"),
    ("connect HOST:PORT", "Open DZSL and join a server"),
    ("connect HOST PORT", "Same, port separate"),
    ("dzsl://connect/HOST/PORT", "Open a DZSL link"),
]

OPTIONS = [
    ("-c, --connect HOST:PORT", "Same as connect"),
    ("-h, --help", "Show this help"),
    ("-v, --version", "Show version"),
    ("--no-anim", "Show help without the intro"),
]


def _style(enabled):
    def wrap(code):
        return (lambda text: f"\033[{code}m{text}\033[0m") if enabled else (lambda text: text)
    return wrap("1;32"), wrap("1"), wrap("36"), wrap("2")


def help_text(color=False):
    green, bold, cyan, dim = _style(color)
    width = max(len(name) for name, _ in COMMANDS + OPTIONS) + 3

    def rows(items):
        return "\n".join(f"   {cyan(name.ljust(width))}{dim(desc)}" for name, desc in items)

    return "\n".join([
        green(LOGO.strip("\n")),
        f" {bold('DayZ Server Launcher for Linux')} {dim('·')} v{VERSION}",
        "",
        f" {bold('USAGE')}",
        f"   dzsl {dim('[command]')}",
        "",
        f" {bold('COMMANDS')}",
        rows(COMMANDS),
        "",
        f" {bold('OPTIONS')}",
        rows(OPTIONS),
        "",
        f" {bold('EXAMPLES')}",
        f"   {cyan('dzsl connect 51.255.77.214:2302')}",
        "",
        f" {dim('https://dayzlinux.com')}",
        "",
    ])


def handle(argv):
    args = argv[1:]
    if any(a in ("-h", "--help", "help") for a in args):
        color = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
        if color and "--no-anim" not in args:
            _intro()
        sys.stdout.write(help_text(color))
        return 0
    if any(a in ("-v", "--version") for a in args):
        print(f"DZSL {VERSION}")
        return 0
    return None


def _intro():
    size = shutil.get_terminal_size((0, 0))
    if size.columns < 80 or size.lines < 26:
        return
    from dzsl import intro
    out = sys.stdout
    try:
        intro.play()
        rnd = random.Random(3)
        logo = LOGO.strip("\n").split("\n")
        out.write("\033[?25l")
        for level, glitch in ((1.0, 0.6), (0.0, 0), (0.7, 0.4), (0.0, 0), (1.0, 0.2), (0.3, 0.1), (1.0, 0.05)):
            g = int(200 * level)
            lines = [
                "".join(ch if ch == " " or rnd.random() > glitch else rnd.choice("▓▒░█") for ch in row)
                for row in logo
            ]
            out.write("\n".join(f"\033[1;38;2;0;{g};0m{line}\033[0m\033[K" for line in lines) + "\n")
            out.flush()
            time.sleep(0.07)
            out.write(f"\033[{len(logo)}F")
        out.write("\033[J")
    except KeyboardInterrupt:
        out.write("\033[0m\033[J")
    finally:
        out.write("\033[?25h")
        out.flush()
