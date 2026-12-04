#!/usr/bin/env python3
"""
studio_tour_url.py — Studio's guided Brain tour link, derived from this
checkout's own Fairmind MCP configuration.

WHAT IT IS FOR. `brain-seed` wants to tell the person, once a run has written
something to the brain, where to see it walked through: Studio's guided tour
at `<studio-origin>/brain?tour=brain-seed`. Studio opens the tour only from
that exact link — it replays even when the tour was seen before, and it
survives login — so the plugin has to print the link itself; nobody types it.

The plugin configures a Fairmind MCP url (`~/.claude.json`, per-project) and
nothing else: it has never had a notion of "Studio's origin". This script
derives one from the other, by the SAME resolver `/fairmind-connect` already
arms through (`_consent_authority.fairmind_delivery_target`, which walks the
same per-project, not-disabled, enabled-Fairmind-key path `_armed_keys` in
`fairmind_connect.py` reports on) — never a second parser of that
configuration, so the two commands cannot come to disagree about what is
configured here:

    https://<prefix>project-context.<domain>/mcp/mcp -> https://<prefix>studio.<domain>

The rule is a literal one on the HOST: whatever precedes `project-context.`
carries straight over to precede `studio.` on the same domain. A host that
does not carry that shape at all — localhost, a custom domain, anything this
plugin was never told how to read — prints NOTHING. This command never
guesses at a Studio address for a host it does not recognize.

THE TOKEN NEVER APPEARS. `fairmind_delivery_target` hands back a bearer
alongside the endpoint; this script reads the endpoint's HOST ONLY and the
token is discarded the moment it is returned. Nothing here logs it, prints it,
or needs to redact it, because it is never put anywhere redaction would have
to reach.

Exit code is always 0: a checkout with no resolvable link is not an error,
it is the ordinary case for an unconnected or differently-hosted repository.
stdout carries the link, one line, or nothing at all.

Stdlib only, like every script in this plugin.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from urllib.parse import urlsplit

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import _consent_authority as S  # noqa: E402

#: The path Studio opens the guided brain-seed tour from. Exact and literal:
#: Studio matches this query string, not a looser "has a tour param" check.
TOUR_PATH = "/brain?tour=brain-seed"

#: The one hostname shape this plugin recognizes. Anchored both ends
#: (`fullmatch`), so a host that merely CONTAINS `project-context.` somewhere
#: inside a longer label does not qualify — the prefix and the domain are
#: everything either side of that one literal, and nothing is left over.
_HOST_RE = re.compile(r"^(?P<prefix>[a-z0-9-]*)project-context\.(?P<domain>[a-z0-9.-]+)$")


def studio_tour_url_from_host(host):
    """The tour link for `host`, or None when `host` is empty or does not
    carry the `<prefix>project-context.<domain>` shape this plugin
    recognizes. Case-insensitive, since hostnames are."""
    if not host:
        return None
    match = _HOST_RE.fullmatch(host.strip().lower())
    if not match:
        return None
    return "https://%sstudio.%s%s" % (
        match.group("prefix"), match.group("domain"), TOUR_PATH)


def studio_tour_url_from_mcp_url(mcp_url):
    """The tour link derived from a Fairmind MCP url's host, or None — on a
    host this plugin does not recognize, or a url with no usable host at
    all. Never raises on a malformed url; an unparsable one is simply not
    recognized."""
    try:
        host = urlsplit(mcp_url).hostname
    except ValueError:
        return None
    return studio_tour_url_from_host(host)


def resolve(cwd):
    """The tour link for the checkout at `cwd`, or None: no git work tree, no
    armed per-project Fairmind MCP (disabled, missing, or no usable
    url+Authorization — exactly what `fairmind_delivery_target` already
    treats as "nothing configured"), or a host this plugin does not
    recognize. Resolved through the SAME helper `/fairmind-connect` arms
    through, so "configured" means the same thing in both commands."""
    toplevel, _common = S._git_rev_parse(cwd)
    if not toplevel:
        return None
    endpoint, _token = S.fairmind_delivery_target(toplevel, toplevel)
    if not endpoint:
        return None
    return studio_tour_url_from_mcp_url(endpoint)


def _parser():
    # `allow_abbrev=False` matches every other parser in this plugin that a
    # skill calls (e.g. `seed_ledger.py`'s): `test_skill_script_calls.py`
    # checks a skill's flags against this parser verbatim, and an abbreviated
    # flag would be read as a different one unless abbreviation is off.
    parser = argparse.ArgumentParser(
        prog="studio_tour_url.py", allow_abbrev=False,
        description="Print Studio's guided Brain tour link for this checkout's "
                    "configured Fairmind project, or print nothing when none "
                    "resolves.")
    parser.add_argument("--cwd", default=None, help=argparse.SUPPRESS)
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    url = resolve(args.cwd or os.getcwd())
    if url:
        sys.stdout.write(url + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
