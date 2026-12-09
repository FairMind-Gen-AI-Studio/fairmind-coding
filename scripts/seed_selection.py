#!/usr/bin/env python3
"""Save the selection the person approved for a seed, and compare it with the
project's repositories as they are now.

    seed_selection.py save --project ID --repositories FILE [--repo OWNER/NAME ...]
                           [--no-repositories] [--undecided OWNER/NAME ...] [--keep-repositories]
                           [--unlisted OWNER/NAME ...]
                           --tracker NAME|none [--root ID ...] --days N
                           [--document KEY ...] [--file FILE]
                           [--read FILE] [--first FILE] [--timeout S]
    seed_selection.py show --project ID --repositories FILE [--file FILE]
    seed_selection.py pull --project ID --repositories FILE --read OUT [--first FILE]
                           [--file FILE] [--timeout S]

`--repositories` is the `repositories.json` of `project_repos.py`; its `ok`
rows are the candidates. `save` stores, under the project, the chosen
repositories (`--repo`, matched to `repo` case-insensitively; all candidates
when absent) and the declined ones, both as `git_remote` in the file's order;
`--no-repositories` chooses none (every candidate is declined) and is a usage error
together with `--repo`. A repository that is not among the current candidates (it
was `unreadable` this run, or is no longer in the project) keeps its saved state,
chosen or declined, after the candidates' own, so a run that could not see it
never forgets it. `--undecided` (repeatable) leaves an `ok` repository in neither list, so `show` still
offers it as new; it is a usage error for a repository that is also a `--repo` or is not an
`ok` row, and an undecided repository is never chosen. What each combination saves for the
current candidates: no flag, all chosen; `--repo`, those chosen and the rest declined;
`--no-repositories`, none chosen and all declined except the `--undecided` ones;
`--undecided` alone, none chosen, the named ones in neither list and the rest declined.
`--unlisted` (repeatable) names an `ok` repository the person was not shown: it is
treated as one this run could not see, so it keeps its saved state (or stays in neither
list) whatever the other flags say; it is a usage error together with a `--repo` or an
`--undecided` of the same repository. `--keep-repositories` copies
`repositories` and `declined` from the saved entry unchanged (an `ok` repository in neither
stays undecided) and is a usage error with `--repo`, `--no-repositories` or `--undecided`, or
when nothing was saved. It also stores the tracker
(`none` stores null and takes no `--root`), its roots, the window in days and
the document keys as given, deduplicated. Other projects in
the file are not touched.

The file (default `.fairmind/brain-seed/selection.json`, schema
`brain-seed-selection/1`) is `{"schema", "projects": {<project>: {repositories,
declined, tracker, roots, days, documents}}}`. A file that does not parse, or
carries another schema, is never overwritten.

`show` prints `{saved, same_as_last_time, new_repositories, gone_repositories}`:
`saved` is the project's entry or null; `same_as_last_time` holds the `repo`
(`owner/name`) of every current `ok` repository the entry chose, in file order
(`[]` with no entry); `new_repositories` are current `ok` repositories the
entry neither chose nor declined (`{name, repo, git_remote}`); and
`gone_repositories` are chosen ones no longer among the current `ok` rows.
`git_remote` is compared case-insensitively. A missing file is not an error.

The project's own copy of the selection is kept by FairMind, under the same
FairMind MCP entry the session uses (its address and key are read the way the
plugin's hooks read them; the key is handed to `_brain_mcp` and to nothing else,
and is never printed, stored or put in an exception). `pull` is the read: ONE
call carrying the project id and nothing else, made before the person says yes.
It writes OUT, `{schema, project, server, version, selection, is_active, message,
consumed}`, and prints what `show` prints plus `{source, server, version, message,
is_active}` (`version` is FairMind's, null unless `server` is `ok`). `--first FILE` also keeps the run's FIRST read there (written once,
never replaced by a later read): the lists a write after a conflict keeps. `server` is `ok`, `absent` (FairMind holds none),
`older` (a server without the tool), `refused` (`message` has its words),
`unreachable` or `no_route` (this project has no MCP entry a script can use).
With `ok` the selection compared is FairMind's (`source` "server"); with any
other value it is this checkout's (`source` "local"), read only then: a checkout's copy
that cannot be read never stops the read of FairMind's, and when it is needed and cannot
be read `pull` compares against none and prints `local_unreadable: true`. `pull` never
writes the selection file.

`save --read OUT` is the write, made after the yes and only with a read of THIS
run: it refuses (exit 2) when OUT is missing, is not a read of this project or has
been used already. A write carries the plain values (`repositories`, `declined`,
`tracker`, `roots`, `days`, `documents`, never a schema, a version or a stamp)
and, after an `ok` read, the `version` that read returned as `base_version`;
FairMind refuses it when the stored version moved. It spends OUT before it calls,
so one read allows one write. A conflict writes nothing, here or there, prints
`{project, server: "conflict", version}` and exits 4: the caller reads again and
asks the person again; this script never retries a write by itself. Every other
outcome writes this checkout's copy too and prints `server`: `saved` (with
`created`, `is_active`, `version`), `older`, `refused` (with `message`: FairMind's
words, a missing write scope in plain words, never a protocol prefix or a tool
name; only for an answer that says nothing was written: a tool error, "Access
denied", or FairMind's "... refused" words), `unreachable` (the call provably sent
nothing), `unknown` (it may have reached FairMind and the answer was lost or
unreadable, or FairMind said its write failed: nothing is known about what is
stored), `no_route`, or `skipped` (the read was not `ok` or `absent`, so
nothing was called; `reason` is the read's status). With `--first`, the lists of
`--keep-repositories` and of a repository this run could not see are those of the
first read, not of the read in use. Values of `--root` and `--document` are
trimmed. Without `--read` it keeps this
checkout's copy only, as before. A checkout's copy that cannot be read is never
overwritten and never stops a write to FairMind: the outcome is printed with
`local_written: false` (exit 6); with no write to FairMind it is exit 3.

Exit codes: 0 ok, 2 usage (a missing, used or foreign read included), 3
unreadable input, 4 a conflict, 5 output not writable and nothing was sent, 6
FairMind answered but this checkout's copy could not be written: stdout still
carries the outcome, with `local_written: false`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time

import _brain_mcp
import _mcp_config
from _fm_ignore import makedirs_ignored
from _plugin_policy import _atomic_write_json

SCHEMA = "brain-seed-selection/1"
READ_SCHEMA = "brain-seed-selection-read/1"
TOOL = "Brain_import_selection"
DEFAULT_FILE = os.path.join(".fairmind", "brain-seed", "selection.json")
DEFAULT_TIMEOUT_S = 30.0
EXIT_USAGE, EXIT_UNREADABLE, EXIT_CONFLICT, EXIT_WRITE, EXIT_LOCAL = 2, 3, 4, 5, 6
READ_AGAIN = "read the selection again first (seed_selection.py pull)"
UNKNOWN_TOOL = re.compile(r"\bunknown tool\b", re.IGNORECASE)
NO_WRITE_ACCESS = "this FairMind key cannot write; ask for a key with write access"
UNREADABLE_ANSWER = "FairMind's answer could not be read"
UNKNOWN_OUTCOME = "it is not known whether FairMind kept the choices"
WRITE_SCOPE = re.compile(r"write scope", re.IGNORECASE)
# What the MCP layer puts in front of a tool error's own words.
PROTOCOL_PREFIX = re.compile(r"^\s*Error calling tool '[^']*':\s*(?:\d{3}:\s*)?")
TOOL_NAME = re.compile(r"\b(?:Brain_)?import_selection\b")
# The answers to a write that say nothing was written. Any other words (the
# service boundary's "... write failed" among them) may follow a partial write.
NOT_WRITTEN = re.compile(r"^\s*(?:Brain import selection refused\b|Access denied\b)")
OLDER_SERVER = "this FairMind server does not keep these choices yet"
UNREACHABLE = "FairMind could not be reached"
FIELDS = ("repositories", "declined", "tracker", "roots", "days", "documents")


class Usage(Exception):
    pass


class Unreadable(Exception):
    pass


class WriteError(Exception):
    pass


class LocalNotWritten(Exception):
    """The server's outcome stands, but this checkout's copy could not be written."""

    def __init__(self, document):
        super().__init__("local copy not written")
        self.document = document


class Conflict(Exception):
    """FairMind refused the write: the stored selection changed since the read."""

    def __init__(self, document):
        super().__init__("conflict")
        self.document = document


def _write_json(path, document):
    try:
        makedirs_ignored(os.path.dirname(path) or ".")
        _atomic_write_json(path, document, prefix=".fm-selection-", mode=0o644,
                           indent=2, sort_keys=True, trailing_newline=True)
    except OSError as err:
        raise WriteError("cannot write %s: %s"
                         % (path, err.strerror or err.__class__.__name__))


def _load(path, what):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        raise Unreadable("cannot read %s %s as JSON" % (what, path))


def _read_selection(path):
    if not os.path.exists(path):
        return {"schema": SCHEMA, "projects": {}}
    document = _load(path, "the selection")
    if (not isinstance(document, dict) or document.get("schema") != SCHEMA
            or not isinstance(document.get("projects"), dict)):
        raise Unreadable("the selection %s is not a seed selection of this "
                         "plugin; it was left as it is" % path)
    return document


def _candidates(path):
    rows = _load(path, "the repositories")
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise Unreadable("%s is not a list of repositories" % path)
    return [r for r in rows
            if r.get("status") == "ok" and isinstance(r.get("git_remote"), str)]


def _key(remote):
    # The server compares remotes with casefold(); so does this.
    return remote.casefold()


# The server's IMPORT_SELECTION_MAX_DAYS: a longer window is refused there.
MAX_DAYS = 3650


def _positive(text):
    try:
        value = int(text)
    except ValueError:
        value = 0
    if not 1 <= value <= MAX_DAYS:
        raise argparse.ArgumentTypeError(
            "--days must be an integer from 1 to %d" % MAX_DAYS)
    return value


def _unique(items):
    return list(dict.fromkeys(items))


def _names(names, known):
    """The lower-cased `owner/name` of each of `names`, every one an `ok`
    repository of the project."""
    for name in names or []:
        if name.lower() not in known:
            raise Usage("%s is not a repository of the project that can be "
                        "seeded" % name)
    return {name.lower() for name in names or []}


def _unseen(earlier, field, present):
    """The saved `git_remote`s of `field` that no current candidate has, in
    saved order: a repository this run could not see keeps its saved state."""
    return [r for r in (earlier or {}).get(field, [])
            if isinstance(r, str) and _key(r) not in present]


def _entry(args, candidates, earlier):
    """The entry `save` stores: the approved choices, as plain values."""
    tracker = args.tracker.strip()
    if not tracker:
        raise Usage("--tracker needs a name, or none")
    if tracker.lower() == "none":
        tracker = None
        if args.root:
            raise Usage("--root needs a tracker; it was given with --tracker none")
    for flag, values in (("--root", args.root), ("--document", args.document)):
        if any(not isinstance(v, str) or not v.strip() for v in values or []):
            raise Usage("%s needs a value, not an empty one" % flag)
    known = {str(c.get("repo", "")).lower() for c in candidates}
    unlisted = _names(args.unlisted, known)
    if unlisted & {name.lower() for name in (args.repo or []) + (args.undecided or [])}:
        raise Usage("a repository is both --unlisted and --repo or --undecided")
    # A repository the person was not shown is one this run could not see.
    candidates = [c for c in candidates if str(c.get("repo", "")).lower() not in unlisted]
    known -= unlisted
    undecided = _names(args.undecided, known)
    if args.keep_repositories:
        if args.repo or args.no_repositories or args.undecided:
            raise Usage("--keep-repositories excludes --repo, --no-repositories and --undecided")
        if earlier is None:
            raise Usage("--keep-repositories needs a saved selection for %s" % args.project)
        repositories = _unseen(earlier, "repositories", set())
        declined = _unseen(earlier, "declined", set())
    else:
        if args.no_repositories:
            if args.repo:
                raise Usage("--no-repositories and --repo exclude each other")
            wanted = set()
        elif args.repo:
            wanted = _names(args.repo, known)
            if wanted & undecided:
                raise Usage("a repository is both --repo and --undecided")
        else:
            wanted = set() if undecided else None

        def picked(c):
            name = str(c.get("repo", "")).lower()
            return name not in undecided and (wanted is None or name in wanted)

        present = {_key(c["git_remote"]) for c in candidates}
        repositories = [c["git_remote"] for c in candidates if picked(c)] \
            + _unseen(earlier, "repositories", present)
        declined = [c["git_remote"] for c in candidates if not picked(c)
                    and str(c.get("repo", "")).lower() not in undecided] \
            + _unseen(earlier, "declined", present)
    return {
        "repositories": repositories,
        "declined": declined,
        "tracker": tracker,
        "roots": _unique([v.strip() for v in args.root or []]),
        "days": args.days,
        "documents": _unique([v.strip() for v in args.document or []]),
    }


def _wire(entry):
    """The body of a write: exactly the six plain values, never a schema, a
    version or a stamp. Remotes are collapsed case-insensitively keeping the
    first spelling; a remote both chosen and declined is refused here, not by
    FairMind."""
    def remotes(values):
        seen = {}
        for value in values:
            seen.setdefault(_key(value), value)
        return list(seen.values())

    repositories, declined = remotes(entry["repositories"]), remotes(entry["declined"])
    if {_key(r) for r in repositories} & {_key(r) for r in declined}:
        raise Usage("a repository is both chosen and declined; it was not sent")
    return {"repositories": repositories, "declined": declined,
            "tracker": entry["tracker"], "roots": _unique(entry["roots"]),
            "days": entry["days"], "documents": _unique(entry["documents"])}


def _git_toplevel(cwd):
    try:
        done = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    out = done.stdout.decode("utf-8", "replace").strip()
    return out if done.returncode == 0 and out else None


def _server():
    cwd = os.getcwd()
    return _mcp_config.fairmind_server(cwd, _git_toplevel(cwd))


def _int(value, floor):
    return isinstance(value, int) and not isinstance(value, bool) and value >= floor


def _plain(selection):
    """`(plain values, version)` of a selection as FairMind serves it (each list
    of `{value, approved_by, approved_at}`, a `version`), or None when it is not
    that shape. The stamps are dropped: the client never writes them."""
    if not isinstance(selection, dict) or not _int(selection.get("version"), 1):
        return None
    plain = {}
    for field in ("repositories", "declined", "roots", "documents"):
        entries = selection.get(field)
        if not isinstance(entries, list) or not all(
                isinstance(e, dict) and isinstance(e.get("value"), str) for e in entries):
            return None
        plain[field] = [e["value"] for e in entries]
    tracker = selection.get("tracker")
    if tracker is not None and not isinstance(tracker, str):
        return None
    if not _int(selection.get("days"), 1):
        return None
    plain["tracker"], plain["days"] = tracker, selection["days"]
    return {field: plain[field] for field in FIELDS}, selection["version"]


def _refusal(text):
    """FairMind's own words for a refusal, as the person may be shown them: a
    missing write scope in the plain words, never the protocol prefix or a tool
    name."""
    text = text if isinstance(text, str) else ""
    if WRITE_SCOPE.search(text):
        return NO_WRITE_ACCESS
    text = TOOL_NAME.sub("this request", PROTOCOL_PREFIX.sub("", text)).strip()
    return text or UNREADABLE_ANSWER


def _door(server, arguments, timeout, writing=False):
    """`(status, data, message)`: `status` is `ok`, `absent`, `conflict`,
    `older`, `refused`, `unknown` or `unreachable`. `data` is the answer for the
    first three; `message` is FairMind's own words for a refusal. `unknown` is
    only for a write that may have reached FairMind (the deadline or a reset
    after the send, an answer that is not a tool result); `unreachable` is a
    call that provably sent nothing, and any failed read."""
    deadline = time.monotonic() + timeout
    try:
        answer = _brain_mcp.call_door(server, TOOL, arguments, deadline=deadline)
    except _brain_mcp.BrainTransportError as err:
        if err.write_scope:
            return "refused", None, NO_WRITE_ACCESS
        if writing and err.sent:
            return "unknown", None, UNKNOWN_OUTCOME
        return "unreachable", None, UNREACHABLE
    if answer.is_error:
        text = (answer.text or "").strip()
        if UNKNOWN_TOOL.search(text):
            return "older", None, OLDER_SERVER
        return "refused", None, _refusal(text)
    data = answer.data if isinstance(answer.data, dict) else {}
    status = data.get("status")
    if status in ("ok", "absent"):
        return status, data, None
    if status == "conflict" and data.get("reason") == "selection_changed":
        return "conflict", data, None
    message = data.get("message")
    if writing and not (isinstance(message, str) and NOT_WRITTEN.match(message)):
        return "unknown", None, UNKNOWN_OUTCOME
    return "refused", None, _refusal(message)


def _local(args):
    saved = _read_selection(args.file)["projects"].get(args.project)
    return saved if isinstance(saved, dict) else None


def _compare(candidates, saved):
    chosen = [r for r in (saved or {}).get("repositories", []) if isinstance(r, str)]
    declined = [r for r in (saved or {}).get("declined", []) if isinstance(r, str)]
    known = {_key(r) for r in chosen + declined}
    present = {_key(c["git_remote"]) for c in candidates}
    return {
        "saved": saved,
        "same_as_last_time": [
            c.get("repo") for c in candidates
            if _key(c["git_remote"]) in {_key(r) for r in chosen}],
        "new_repositories": [
            {"name": c.get("name"), "repo": c.get("repo"),
             "git_remote": c["git_remote"]}
            for c in candidates if _key(c["git_remote"]) not in known],
        "gone_repositories": [r for r in chosen if _key(r) not in present],
    }


def show(args):
    return _compare(_candidates(args.repositories), _local(args))


def _remove(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError as err:
        raise WriteError("cannot clear %s: %s" % (path, err.strerror or err.__class__.__name__))


def pull(args):
    _remove(args.read)
    candidates = _candidates(args.repositories)
    server = _server()
    if server is None:
        status, data, message = "no_route", None, None
    else:
        status, data, message = _door(server, {"project": args.project}, args.timeout)
        if status == "conflict":
            status, message = "refused", UNREADABLE_ANSWER
    plain = version = is_active = None
    if status == "ok":
        parsed = _plain(data.get("selection"))
        if parsed is None:
            status, message = "refused", UNREADABLE_ANSWER
        else:
            (plain, version), is_active = parsed, bool(data.get("is_active"))
    read = {"schema": READ_SCHEMA, "project": args.project, "server": status,
            "version": version, "selection": plain, "is_active": is_active,
            "message": message, "consumed": False}
    _write_json(args.read, read)
    if args.first and not os.path.exists(args.first):
        _write_json(args.first, read)
    unreadable = False
    if status == "ok":
        shown = plain
    else:
        try:
            shown = _local(args)
        except Unreadable:
            shown, unreadable = None, True
    document = _compare(candidates, shown)
    document.update({
        "source": "server" if status == "ok" else "local", "server": status,
        "version": version, "message": message, "is_active": is_active})
    if unreadable:
        document["local_unreadable"] = True
    return document


def _load_read(path, project):
    """The read `pull` left, still unused and of this project, or Usage."""
    try:
        read = _load(path, "read")
    except Unreadable:
        raise Usage(READ_AGAIN)
    if (not isinstance(read, dict) or read.get("schema") != READ_SCHEMA
            or read.get("project") != project or read.get("consumed") is not False
            or read.get("server") not in ("ok", "absent", "older", "refused",
                                          "unreachable", "no_route")):
        raise Usage(READ_AGAIN)
    if read["server"] == "ok" and (
            not _int(read.get("version"), 1) or _plain_of(read.get("selection")) is None):
        raise Usage(READ_AGAIN)
    return read


def _plain_of(selection):
    """A plain entry as `pull` stores it, or None."""
    if not isinstance(selection, dict) or set(selection) != set(FIELDS):
        return None
    return selection


def _local_write(args, document, entry):
    if document is None:  # this checkout's copy could not be read: never overwritten
        raise Unreadable("the selection %s cannot be read; it was left as it is" % args.file)
    document["projects"][args.project] = entry
    _write_json(args.file, document)


def _after_server(args, document, entry, result):
    """Write this checkout's copy once FairMind's outcome is known; a failure of
    any kind here leaves that outcome standing, never hidden."""
    try:
        _local_write(args, document, entry)
    except Exception:  # noqa: BLE001 - the outcome is reported, not a traceback
        result["local_written"] = False
        raise LocalNotWritten(result)


def save(args):
    candidates = _candidates(args.repositories)
    read = _load_read(args.read, args.project) if args.read else None
    # The lists this run started from: its first read, when it kept one. A write
    # after a conflict keeps these, never the other person's.
    first = _load_read(args.first, args.project) if args.first else read
    try:
        document = _read_selection(args.file)
    except Unreadable:
        # FairMind can still be written; this checkout's copy is left as it is.
        if read is None or read["server"] not in ("ok", "absent"):
            raise
        document = None
    earlier = document["projects"].get(args.project) if document else None
    if not isinstance(earlier, dict):
        earlier = None
    if first is not None and first["server"] == "ok":
        earlier = first["selection"]
    entry = _entry(args, candidates, earlier)
    result = {"file": args.file, "project": args.project, "saved": entry}
    if read is None:
        _local_write(args, document, entry)
        return result
    if read["server"] not in ("ok", "absent"):
        _local_write(args, document, entry)
        result.update(server="skipped", reason=read["server"], message=read.get("message"))
        return result
    body = _wire(entry)
    server = _server()
    if server is None:
        _local_write(args, document, entry)
        result.update(server="no_route", message=None)
        return result
    read["consumed"] = True
    _write_json(args.read, read)
    arguments = {"project": args.project, "selection": body}
    if read["server"] == "ok":
        arguments["base_version"] = read["version"]
    # The read is spent from here on and the write may have been sent, so any
    # failure is an outcome nobody knows, never unreadable input.
    try:
        status, data, message = _door(server, arguments, args.timeout, writing=True)
    except Exception:  # noqa: BLE001 - no traceback: it could carry the server entry
        status, data, message = "unknown", None, UNKNOWN_OUTCOME
    if status == "conflict":
        version = data.get("version")
        raise Conflict({"project": args.project, "server": "conflict",
                        "version": version if _int(version, 1) else None})
    parsed = _plain(data.get("selection")) if status == "ok" else None
    if status == "ok" and parsed is None:
        status, message = "unknown", UNKNOWN_OUTCOME
    if status == "absent":
        status, message = "refused", UNREADABLE_ANSWER
    if status == "ok":
        result.update(server="saved", message=None, created=bool(data.get("created")),
                      is_active=bool(data.get("is_active")), version=parsed[1])
    else:
        result.update(server=status, message=message)
    _after_server(args, document, entry, result)
    return result


def _timeout(text):
    try:
        value = float(text)
    except ValueError:
        value = 0.0
    if not value > 0:
        raise argparse.ArgumentTypeError("--timeout must be a positive number of seconds")
    return value


def _parser():
    parser = argparse.ArgumentParser(prog="seed_selection.py", allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("save", "show", "pull"):
        one = sub.add_parser(name, allow_abbrev=False)
        one.add_argument("--project", required=True)
        one.add_argument("--repositories", required=True)
        one.add_argument("--file", default=DEFAULT_FILE)
        if name in ("save", "pull"):
            one.add_argument("--timeout", type=_timeout, default=DEFAULT_TIMEOUT_S)
            one.add_argument("--read", required=name == "pull")
            one.add_argument("--first")
        if name == "save":
            one.add_argument("--repo", action="append")
            one.add_argument("--no-repositories", action="store_true")
            one.add_argument("--undecided", action="append")
            one.add_argument("--keep-repositories", action="store_true")
            one.add_argument("--unlisted", action="append")
            one.add_argument("--tracker", required=True)
            one.add_argument("--root", action="append")
            one.add_argument("--days", required=True, type=_positive)
            one.add_argument("--document", action="append")
    return parser


def _emit(document):
    print(json.dumps(document, ensure_ascii=False, sort_keys=True))


def main(argv=None):
    try:
        args = _parser().parse_args(argv)
    except SystemExit as stop:
        return stop.code if isinstance(stop.code, int) else EXIT_USAGE
    try:
        document = {"save": save, "show": show, "pull": pull}[args.command](args)
    except Conflict as stop:
        _emit(stop.document)
        return EXIT_CONFLICT
    except LocalNotWritten as stop:
        _emit(stop.document)
        return EXIT_LOCAL
    except Usage as err:
        print("seed_selection: %s" % err, file=sys.stderr)
        return EXIT_USAGE
    except Unreadable as err:
        print("seed_selection: %s" % err, file=sys.stderr)
        return EXIT_UNREADABLE
    except WriteError as err:
        print("seed_selection: %s" % err, file=sys.stderr)
        return EXIT_WRITE
    except Exception as err:  # noqa: BLE001 - no traceback: it could carry the server entry
        print("seed_selection: unexpected %s" % err.__class__.__name__, file=sys.stderr)
        return EXIT_UNREADABLE
    _emit(document)
    return 0


if __name__ == "__main__":
    sys.exit(main())
