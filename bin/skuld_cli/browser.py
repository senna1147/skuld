"""The default browser: `skuld browser` opens it, `skuld browser set <name>` chooses it.

The choice lives in ~/.config/skuld/browser (one word). SUPER+B runs `skuld browser`, and
`set` also makes the browser the handler for web links in ~/.config/mimeapps.list, so links
from other apps open in the same place.
"""

import os
import shutil

from skuld_cli.core import CONFIG, Problem, info

# name -> (command, desktop file)
BROWSERS = {
    "brave": ("brave", "brave-browser.desktop"),
    "firefox": ("firefox", "firefox.desktop"),
    "chromium": ("chromium", "chromium.desktop"),
}
CHOICE = CONFIG / "skuld" / "browser"
MIMEAPPS = CONFIG / "mimeapps.list"
WEB_TYPES = ("x-scheme-handler/http", "x-scheme-handler/https", "text/html")


def chosen():
    """The browser to open: the recorded choice if it is installed, else the first installed."""
    try:
        name = CHOICE.read_text().strip()
    except OSError:
        name = ""
    if name in BROWSERS and shutil.which(BROWSERS[name][0]):
        return name
    for name, (command, _desktop) in BROWSERS.items():
        if shutil.which(command):
            return name
    return None


def set_web_handler(desktop):
    """Point the web MIME types at DESKTOP in mimeapps.list, keeping every other line."""
    try:
        lines = MIMEAPPS.read_text().splitlines()
    except OSError:
        lines = []
    out, section, done = [], None, set()
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if section == "[Default Applications]":
                out.extend(f"{t}={desktop}" for t in WEB_TYPES if t not in done)
                done.update(WEB_TYPES)
            section = stripped
        elif section == "[Default Applications]" and stripped.split("=", 1)[0] in WEB_TYPES:
            key = stripped.split("=", 1)[0]
            out.append(f"{key}={desktop}")
            done.add(key)
            continue
        out.append(line)
    if section == "[Default Applications]":
        out.extend(f"{t}={desktop}" for t in WEB_TYPES if t not in done)
    elif "[Default Applications]" not in (l.strip() for l in lines):
        if out and out[-1].strip():
            out.append("")
        out.append("[Default Applications]")
        out.extend(f"{t}={desktop}" for t in WEB_TYPES)
    MIMEAPPS.parent.mkdir(parents=True, exist_ok=True)
    MIMEAPPS.write_text("\n".join(out) + "\n")


def cmd_browser(args):
    if args.action == "set":
        name = args.name
        if not name:
            raise Problem(f"name a browser: skuld browser set <{'|'.join(BROWSERS)}>")
        if name not in BROWSERS:
            raise Problem(f"unknown browser '{name}': use one of {', '.join(BROWSERS)}")
        CHOICE.parent.mkdir(parents=True, exist_ok=True)
        CHOICE.write_text(name + "\n")
        set_web_handler(BROWSERS[name][1])
        info(f"default browser: {name}")
        if not shutil.which(BROWSERS[name][0]):
            info(f"{name} is not installed yet: `skuld apps add {name}` or pacman will install it")
        return
    name = chosen()
    if args.action == "show":
        print(name or "none")
        return
    if not name:
        raise Problem("no browser is installed: `skuld apps add brave`, or install firefox or chromium")
    command = BROWSERS[name][0]
    os.execvp(command, [command, *([args.name] if args.name else [])])
