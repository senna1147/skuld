from skuld_cli.core import *
from skuld_cli.apply import SESSION_LOG, apply, bar_commands, bars, build, in_session, running_bars
from skuld_cli.apps import artcraft_catalog, artcraft_installed, package_installed
from skuld_cli.plugins import load_enabled, missing_packages, cmd_plugin_update
from skuld_cli.themes import current_theme

def migration_marks():
    return STATE / "migrations"


def pending_migrations():
    if not MIGRATIONS.is_dir():
        return []
    return [m for m in sorted(MIGRATIONS.glob("*.sh")) if not (migration_marks() / m.name).exists()]


def cmd_migrate(args):
    """Run migrations/<unix-ts>.sh not yet marked as done for this user. Exit status 75 from a
    migration means "not now": it stays pending and the run continues."""
    pending = pending_migrations()
    if args.pending:
        for m in pending:
            print(m.name)
        return
    migration_marks().mkdir(parents=True, exist_ok=True)
    if args.seed:                     # fresh install: nothing to migrate from
        for m in pending:
            (migration_marks() / m.name).touch()
        return
    for m in pending:
        info(f"migration {m.name}")
        code = subprocess.run(["bash", "-euo", "pipefail", str(m)],
                              env={**os.environ, "SKULD_PATH": str(ROOT)}).returncode
        if code == 75:
            warn(f"{m.name} deferred")
            continue
        if code != 0:
            raise Problem(f"migration {m.name} failed with status {code}; fix it and run `skuld migrate`")
        (migration_marks() / m.name).touch()


def refresh_keyrings():
    """Update the pacman keyrings before an upgrade.

    An archlinux-keyring older than the mirrors is the usual cause of "unknown key" from
    `pacman -Syu`, and the [skuld] key lives in its own package: import both instead of
    leaving the user with a failed update."""
    if not shutil.which("pacman"):
        return
    sudo = [] if os.geteuid() == 0 else ["sudo"]
    # The keys that ship with archlinux-keyring and skuld-keyring can be trusted again
    # without the network, which is what gets an "unknown key" upgrade moving.
    keys = ["archlinux"]
    if Path("/usr/share/pacman/keyrings/skuld.gpg").is_file():
        keys.append("skuld")
    subprocess.run([*sudo, "pacman-key", "--populate", *keys],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if package_installed("archlinux-keyring"):
        if subprocess.run([*sudo, "pacman", "-Sy", "--needed", "--noconfirm",
                           "archlinux-keyring"]).returncode != 0:
            warn("could not refresh archlinux-keyring; trying the upgrade anyway")


UPDATE_CACHE = CACHE / "update-check.json"
UPDATE_CACHE_TTL = 1800
UPDATE_REPO_API = "https://api.github.com/repos/senna1147/skuld/releases/tags/repo"
UPDATE_WAYBAR_SIGNAL = getattr(signal, "SIGRTMIN", 34) + 8


def _vercmp(a, b):
    """Compare two pacman-style version strings (>0 if a > b, 0 if equal, <0 if a < b)."""
    if shutil.which("vercmp"):
        try:
            r = subprocess.run(["vercmp", a, b], capture_output=True, text=True, timeout=2)
            if r.returncode == 0 and r.stdout.strip().lstrip("-").isdigit():
                return int(r.stdout.strip())
        except (OSError, subprocess.SubprocessError):
            pass
    parts = lambda s: [int(x) for x in re.findall(r"\d+", s)]
    pa, pb = parts(a), parts(b)
    return (pa > pb) - (pa < pb)


def _installed_skuld_pkgver():
    if not shutil.which("pacman"):
        return None
    try:
        r = subprocess.run(["pacman", "-Q", "skuld"], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    fields = r.stdout.strip().split()
    return fields[1] if len(fields) >= 2 else None


def _remote_skuld_pkgver(api_url=UPDATE_REPO_API):
    req = urllib.request.Request(
        api_url,
        headers={"User-Agent": "skuld", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (OSError, ValueError, urllib.error.URLError):
        return None
    best = None
    for asset in data.get("assets") or []:
        name = asset.get("name") or ""
        m = re.fullmatch(r"skuld-(\d[^/]*)-any\.pkg\.tar\.zst", name)
        if m:
            ver = m.group(1)
            if best is None or _vercmp(ver, best) > 0:
                best = ver
    return best


def _current_update_id():
    if (ROOT / ".git").exists():
        try:
            r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                               capture_output=True, text=True, timeout=3)
            if r.returncode == 0 and r.stdout.strip():
                return f"git:{r.stdout.strip()}"
        except (OSError, subprocess.SubprocessError):
            return None
    if PACKAGED:
        ver = _installed_skuld_pkgver()
        return f"pkg:{ver}" if ver else None
    return None


def check_skuld_update(use_cache=True):
    """Check whether a newer Skuld build is available without requiring root or extra tools."""
    cur_id = _current_update_id()
    if not cur_id:
        return {"available": False}
    if use_cache and UPDATE_CACHE.is_file():
        try:
            cached = json.loads(UPDATE_CACHE.read_text())
            if (isinstance(cached, dict)
                    and cached.get("root") == str(ROOT)
                    and cached.get("id") == cur_id
                    and time.time() - float(cached.get("checked_at", 0)) < UPDATE_CACHE_TTL):
                return cached
        except (OSError, ValueError):
            pass

    result = None
    if cur_id.startswith("git:"):
        head = cur_id.split(":", 1)[1]
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        try:
            r = subprocess.run(["git", "-C", str(ROOT), "ls-remote", "origin", "HEAD"],
                               capture_output=True, text=True, timeout=5, env=env)
        except (OSError, subprocess.SubprocessError):
            r = None
        if r and r.returncode == 0 and r.stdout.strip():
            remote = r.stdout.strip().splitlines()[0].split()[0]
            available = False
            if remote != head:
                anc = subprocess.run(
                    ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", remote, "HEAD"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3,
                )
                available = anc.returncode != 0
            result = {
                "available": available,
                "current": version(),
                "latest": remote[:7],
                "source": "git",
            }
    elif cur_id.startswith("pkg:"):
        current = cur_id.split(":", 1)[1]
        latest = _remote_skuld_pkgver()
        if latest:
            result = {
                "available": _vercmp(latest, current) > 0,
                "current": current,
                "latest": latest,
                "source": "pacman",
            }

    if result is None:
        return {"available": False}
    payload = {**result, "root": str(ROOT), "id": cur_id, "checked_at": time.time()}
    try:
        UPDATE_CACHE.parent.mkdir(parents=True, exist_ok=True)
        tmp = UPDATE_CACHE.with_name(f".{UPDATE_CACHE.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(payload))
        tmp.replace(UPDATE_CACHE)
    except OSError:
        pass
    return payload


def update_waybar_payload(status):
    """Format a check_skuld_update() result as Waybar custom-module JSON."""
    if status and status.get("available"):
        cur = status.get("current", "?")
        lat = status.get("latest", "?")
        return {
            "text": "󰚰",
            "tooltip": f"Skuld update available: {cur} → {lat}\nClick to run skuld update",
            "class": "available",
        }
    return {"text": "", "tooltip": "", "class": "empty"}


def refresh_update_indicator():
    UPDATE_CACHE.unlink(missing_ok=True)
    if in_session():
        for pid in running_bars():
            try:
                os.kill(pid, UPDATE_WAYBAR_SIGNAL)
            except ProcessLookupError:
                pass


def upgrade_packages():
    refresh_keyrings()
    cmd = ["pacman", "-Syu"]
    if subprocess.run(cmd if os.geteuid() == 0 else ["sudo", *cmd]).returncode != 0:
        raise Problem("pacman -Syu failed; nothing else was changed. If it mentions an "
                      "unknown key: sudo pacman-key --init && sudo pacman-key --populate "
                      "archlinux skuld")


def upgrade_aur():
    helper = next((h for h in ("yay", "paru") if shutil.which(h)), None)
    if helper and os.geteuid() != 0 and subprocess.run([helper, "-Sua"]).returncode != 0:
        warn(f"{helper} could not update every AUR package; continuing")


def cmd_update(args):
    """Update the project layer, then let the NEW code migrate and apply.
    A checkout is pulled; a packaged install upgrades the whole system with pacman
    (on Skuld a snapshot is taken first, see skuld-snapshot). --system upgrades the
    packages on a checkout too, and the AUR packages on both."""
    system = getattr(args, "system", False)
    if getattr(args, "check", False):
        print(json.dumps(update_waybar_payload(check_skuld_update())))
        return 0
    if getattr(args, "terminal", False):
        in_terminal("update", *(["--system"] if system else []))
        return 0
    before = version()
    pacman = shutil.which("pacman")
    if system and not pacman:
        raise Problem("--system needs pacman")
    if pacman and (system or (PACKAGED and not (ROOT / ".git").exists())):
        upgrade_packages()
    if system:
        upgrade_aur()
    if (ROOT / ".git").exists():
        if subprocess.run(["git", "-C", str(ROOT), "pull", "--ff-only"]).returncode != 0:
            raise Problem("git pull failed (local changes in the project checkout?)")
    elif not (PACKAGED and pacman):
        raise Problem(f"{ROOT} is neither a git checkout nor a packaged install; nothing to update")
    me = str(ROOT / "bin" / "skuld")
    for step in (["migrate"], ["apply"], ["hook", "post-update"]):
        if subprocess.run([me, *step]).returncode != 0:
            raise Problem(f"`skuld {' '.join(step)}` failed after the update")
    refresh_update_indicator()
    info(f"{before} -> {version()}")
    if system and not Path("/usr/lib/modules", os.uname().release).is_dir():
        info("the kernel was updated: restart the computer when you can")


def cmd_dotfiles(args):
    """Personal configuration lives in the user's own repo; skuld only records and applies it."""
    record = USER / "dotfiles"
    if not args.url:
        print(record.read_text().strip() if record.is_file() else "no dotfiles repo set (skuld dotfiles <git-url>)")
        return
    if not shutil.which("chezmoi"):
        raise Problem("chezmoi is not installed (it is in install/packages/dev.packages)")
    USER.mkdir(parents=True, exist_ok=True)
    record.write_text(args.url + "\n")
    if subprocess.run(["chezmoi", "init", "--apply", args.url]).returncode != 0:
        raise Problem("chezmoi could not apply the dotfiles repo")
    apply()


# ── ArtCraft apps (optional) ──────────────────────────────────────────────────

def claude_paths():
    """(config dir, config file) of Claude Code, honouring CLAUDE_CONFIG_DIR."""
    custom = os.environ.get("CLAUDE_CONFIG_DIR")
    if custom:
        return Path(custom), Path(custom) / ".claude.json"
    return HOME / ".claude", HOME / ".claude.json"


# These apps refuse to start their MCP server without a folder to work in.
MCP_FOLDERS = {"anicraft": "AniCraft", "figcraft": "FigCraft",
               "texturecraft": "TextureCraft", "wordcraft": "WordCraft"}


def mcp_args(app):
    """Arguments of `<app>-cli` for its MCP server; creates the folder the app may use."""
    if app not in MCP_FOLDERS:
        return ["mcp"]
    folder = user_dir("DOCUMENTS", "Documents") / "ArtCraft" / "Agents" / MCP_FOLDERS[app]
    folder.mkdir(parents=True, exist_ok=True)
    return ["mcp", "--automation-read-root", str(folder), "--automation-write-root", str(folder)]


def install_skills(folder, apps, force):
    for src in sorted(AGENT_SKILLS.glob("*/SKILL.md")) if AGENT_SKILLS.is_dir() else []:
        name = src.parent.name
        if name == "artcraft" and not apps:
            continue
        dest = folder / name / "SKILL.md"
        text = src.read_text()
        if dest.is_file() and dest.read_text() == text:
            continue
        if dest.exists() and not force:
            info(f"skill '{name}': kept your {dest} (skuld agents --force replaces it)")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text)
        info(f"skill '{name}': written to {dest}")


def outdated_server(app, entry, force):
    """Whether to write the server: it is new, replaced on request, or the entry an older
    Skuld wrote without the folder the app needs, which never started."""
    if entry is None or force:
        return True
    return app in MCP_FOLDERS and entry.get("command") == f"{app}-cli" and entry.get("args") == ["mcp"]


def register_json(config_file, apps, force, new=None):
    """Add the MCP servers to a JSON config that keeps them under `mcpServers`."""
    try:
        config = json.loads(config_file.read_text()) if config_file.is_file() else dict(new or {})
        if not isinstance(config, dict) or not isinstance(config.setdefault("mcpServers", {}), dict):
            raise ValueError("not a JSON object")
    except (OSError, ValueError) as e:
        warn(f"{config_file} is not readable JSON ({e}): MCP servers not registered")
        return
    servers, added = config["mcpServers"], []
    for app in apps:
        entry = {"type": "stdio", "command": f"{app}-cli", "args": mcp_args(app)}
        if servers.get(app) != entry and outdated_server(app, servers.get(app), force):
            servers[app] = entry
            added.append(app)
    if added:
        tmp = config_file.with_name(config_file.name + ".skuld-tmp")
        config_file.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n")
        if config_file.is_file():
            shutil.copymode(config_file, tmp)
        tmp.replace(config_file)
        info(f"MCP servers registered in {config_file}: {', '.join(added)}")


def register_codex(apps, force):
    """Codex keeps its servers in TOML, so its own command writes them."""
    config_file = Path(os.environ.get("CODEX_HOME") or HOME / ".codex") / "config.toml"
    try:
        servers = tomllib.loads(config_file.read_text()).get("mcp_servers", {}) if config_file.is_file() else {}
    except (OSError, ValueError) as e:
        warn(f"{config_file} is not readable TOML ({e}): MCP servers not registered")
        return
    added = []
    for app in apps:
        command, args, old = f"{app}-cli", mcp_args(app), servers.get(app)
        if old and (old.get("command"), old.get("args")) == (command, args):
            continue
        if outdated_server(app, old, force):
            r = quiet(["codex", "mcp", "add", app, "--", command, *args])
            if r and r.returncode == 0:
                added.append(app)
            else:
                warn(f"codex could not register the MCP server '{app}'")
    if added:
        info(f"MCP servers registered in {config_file}: {', '.join(added)}")


def agents_setup(force=False):
    """Give each coding agent the skuld skill and, for every installed ArtCraft app, the
    artcraft skill and the app's MCP server. Existing skills and servers are the user's: kept.

    Claude Code is always prepared; Codex and Muse only when they are installed. Muse reads
    Claude Code's skills too, so only Codex needs a copy in ~/.agents/skills."""
    config_dir, config_file = claude_paths()
    apps = [app for app, _, _ in artcraft_catalog()
            if shutil.which(f"{app}-cli")] if ARTCRAFT.is_file() else []
    codex, muse = shutil.which("codex"), shutil.which("muse")

    install_skills(config_dir / "skills", apps, force)
    if codex:
        install_skills(HOME / ".agents" / "skills", apps, force)
    if not apps:
        return
    register_json(config_file, apps, force)
    if codex:
        register_codex(apps, force)
    if muse:
        register_json(xdg("XDG_CONFIG_HOME", ".config") / "muse" / "settings.json", apps, force,
                      new={"schema_version": 1})


def cmd_agents(args):
    agents_setup(force=args.force)


SKULD_KEY = "7338A967F6B18881E1EED7449D5FD7A94CDBC0B0"


def keyring_problem():
    """A [skuld] section that requires signatures needs the key in the keyring.

    This is the failure that turns `pacman -Syu` into "unknown key": catch it in doctor,
    where the fix can be printed, instead of during an update."""
    try:
        text = Path("/etc/pacman.conf").read_text()
    except OSError:
        return None
    section = re.search(r"^\[skuld\][^\n]*\n(.*?)(?=^\[|\Z)", text, re.M | re.S)
    if not section or "Required" not in section.group(1):
        return None
    if not Path("/usr/share/pacman/keyrings/skuld.gpg").is_file():
        return "[skuld] requires signatures but skuld-keyring is not installed " \
               "(sudo pacman -S skuld-keyring)"
    r = quiet(["pacman-key", "--list-keys", SKULD_KEY])
    if not (r and r.returncode == 0):
        return "the [skuld] signing key is missing from the keyring " \
               "(sudo pacman-key --populate skuld)"
    return None


def undefined_names():
    """Globals that a skuld_cli function loads but no module defines: a NameError waiting to
    happen, found without running the code."""
    import builtins, dis, importlib, pkgutil, types
    import skuld_cli

    def loads(code):
        for ins in dis.get_instructions(code):
            if ins.opname == "LOAD_GLOBAL":
                yield ins.argval
        for const in code.co_consts:
            if isinstance(const, types.CodeType):
                yield from loads(const)

    problems = []
    for info in pkgutil.iter_modules(skuld_cli.__path__):
        mod = importlib.import_module(f"skuld_cli.{info.name}")
        funcs = []
        for obj in vars(mod).values():
            if isinstance(obj, types.FunctionType) and obj.__module__ == mod.__name__:
                funcs.append((obj.__name__, obj.__code__))
            elif isinstance(obj, type) and obj.__module__ == mod.__name__:
                funcs += [(f"{obj.__name__}.{n}", v.__code__) for n, v in vars(obj).items()
                          if isinstance(v, types.FunctionType)]
        for name, code in funcs:
            for g in sorted(set(loads(code))):
                if g not in vars(mod) and not hasattr(builtins, g):
                    problems.append(f"skuld_cli/{info.name}.py: {name} uses '{g}', which is not defined")
    return problems


def session_project():
    """The Skuld project the desktop loads, by the rule of config/hypr/hyprland.lua."""
    if os.environ.get("SKULD_PATH"):
        return Path(os.environ["SKULD_PATH"])
    checkout = HOME / ".local" / "share" / "skuld"
    return checkout if (checkout / "default" / "hypr" / "skuld.lua").is_file() else Path("/usr/share/skuld")


def cmd_doctor(args):
    problems = undefined_names()
    desktop = session_project()
    if desktop.is_dir() and desktop.resolve() != ROOT.resolve():
        problems.append(
            f"this skuld runs from {ROOT}, but the desktop (keybinds, menus, login) loads "
            f"{desktop}: they can differ in themes and commands. To use {ROOT} everywhere: "
            f"ln -sfn {ROOT} {HOME}/.local/share/skuld (move an old checkout there aside "
            f"first), then log out and in")
    keyring = keyring_problem()
    if keyring:
        problems.append(keyring)
    if SESSION_LOG.is_file() and "Traceback" in SESSION_LOG.read_text():
        problems.append(f"the last login failed a step, see {SESSION_LOG}")
    plugins, errors = load_enabled(strict=False)
    problems += errors
    base = bars()
    if not base:
        problems.append("no base bar in default/waybar or ~/.config/waybar")
    for p in plugins:
        missing = missing_packages(p.packages)
        if missing:
            problems.append(f"plugin '{p.name}': missing packages {' '.join(missing)}")
        try:
            defs = p.waybar_defs()
        except Problem as e:
            problems.append(str(e))
            defs = {}
        for w in p.waybar:
            if w["bar"] not in base:
                problems.append(f"plugin '{p.name}': bar '{w['bar']}' does not exist")
            if w["module"] not in defs:
                problems.append(f"plugin '{p.name}': '{w['module']}' not defined in waybar.jsonc")
        if (p.dir / "bin").is_dir():
            for f in (p.dir / "bin").iterdir():
                if f.is_file() and not os.access(f, os.X_OK):
                    problems.append(f"plugin '{p.name}': bin/{f.name} is not executable")
    if not errors:
        try:
            for path, content in build(plugins, current_theme()).items():
                if not path.is_file() or path.read_text() != content:
                    problems.append(f"{path} is out of date, run `skuld apply`")
        except Problem as e:
            problems.append(str(e))
    if any(p.hypr for p in plugins):
        if not HYPR_CONF.is_file() or "skuld" not in HYPR_CONF.read_text():
            problems.append(f"{HYPR_CONF} does not load {HYPR_OUT}")
    if in_session():
        expected = {c[2] for c in bar_commands()}
        running = set(running_bars().values())
        if running != expected:
            problems.append("the running bars do not use the generated config, run `skuld bar restart`")
    for msg in problems:
        print(f"✗ {msg}")
    if not problems:
        print(f"✓ all good ({len(plugins)} plugin(s), {len(base)} bar(s))")
    return 1 if problems else 0


def cmd_dev(args):
    """Run a skuld command in an isolated temporary config/state sandbox."""
    import tempfile

    base_dir = Path(args.dir) if args.dir else Path(tempfile.mkdtemp(prefix="skuld-dev-"))
    cfg_dir = base_dir / "config"
    state_dir = base_dir / "state"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    state_dir.mkdir(parents=True, exist_ok=True)

    if not args.clean and (CONFIG / "skuld").is_dir() and not (cfg_dir / "skuld").exists():
        shutil.copytree(CONFIG / "skuld", cfg_dir / "skuld", symlinks=True)

    cmd_args = list(args.cmd) if args.cmd else ["apply", "--no-reload"]
    if cmd_args[0] == "apply" and "--no-reload" not in cmd_args:
        cmd_args.append("--no-reload")

    env = os.environ.copy()
    env["SKULD_CONFIG_DIR"] = str(cfg_dir)
    env["SKULD_STATE_DIR"] = str(state_dir)

    exe = Path(sys.argv[0]).resolve()
    try:
        r = subprocess.run([sys.executable, str(exe), *cmd_args], env=env)
        if args.keep or args.dir:
            info(f"sandbox kept at {base_dir}")
            info(f"  SKULD_CONFIG_DIR={cfg_dir}")
            info(f"  SKULD_STATE_DIR={state_dir}")
        return r.returncode
    finally:
        if not args.keep and not args.dir:
            shutil.rmtree(base_dir, ignore_errors=True)


