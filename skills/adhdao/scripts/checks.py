"""Select checks and reconcile review evidence. Python 3.9+, standard library."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

REFS = Path(__file__).resolve().parents[1] / "references"
ROW = re.compile(r"- \[ \] \[([A-Z][0-9]{2,}) · ([^\]]+)\]\(([^)]+)\) — (.+)")
RANGE = re.compile(r"^([A-Z])([0-9]{2,})[-–]\1([0-9]{2,})$")
RESULTS = ("supported", "contradicted", "open", "irrelevant", "skip")
PLACEHOLDERS = {"?", "-", "todo", "pending", "n/a", "na", "none", "skipped"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def inventory(root=REFS):
    topics = (root / "topics.md").read_text(encoding="utf-8")
    groups, cases = [], {}
    for guide in sorted(root.glob("*-guide.md")):
        index = guide.with_name(guide.name.replace("-guide.md", ".md"))
        text = index.read_text(encoding="utf-8")
        source = guide.read_text(encoding="utf-8")
        parts = re.split(r"^## ([A-Z][0-9]{2,})\n", source, flags=re.M)
        headings = parts[1::2]
        require(headings and len(set(headings)) == len(headings), f"Bad headings in {guide}")
        bodies = dict(zip(headings, parts[2::2]))
        require(f"({index.name})" in topics and f"({guide.name})" in topics, f"Unrouted {index}")
        ordered = []
        for section in re.split(r"^## ", text, flags=re.M)[1:]:
            lines = [s for s in section.splitlines() if s.strip()]
            require(len(lines) >= 4, f"Empty group in {index}")
            name, trigger, cost, *rows = lines
            require(re.fullmatch(r"Use when .+\. Skip .+\.", trigger), f"Bad trigger in {name}")
            require(cost.startswith("**Trade-off.** ") and cost[len("**Trade-off.** "):].strip(), f"Missing trade-off in {name}")
            keys = []
            for row in rows:
                match = ROW.fullmatch(row)
                require(match, f"Invalid check in {name}: {row}")
                key, title, target, _ = match.groups()
                require(key not in cases and key in bodies, f"Duplicate or unknown ID {key}")
                require(target == f"{guide.name}#{key.lower()}", f"Wrong target for {key}")
                body = bodies[key].strip()
                require(body.startswith(f"**{title}.** ") and "**Verification.** " in body, f"Check case {key}")
                keys.append(key)
                cases[key] = (row, body)
            require(len({k[0] for k in keys}) == 1, f"Mixed ID families in {name}")
            groups.append((name, trigger, cost, keys))
            ordered.extend(keys)
        require(ordered == headings, f"Unmatched guide IDs in {guide}")
    require(groups, "No check groups")
    routed = set(re.findall(r"\]\(([^()]+-guide\.md)\)", topics))
    require(routed == {p.name for p in root.glob("*-guide.md")}, "Missing or unrouted guide")
    return groups, cases


def selected(groups, cases, ids):
    unknown = set(ids) - cases.keys()
    require(not unknown, f"Unknown checks {sorted(unknown)}")
    return [g for g in groups if not ids or set(g[3]).intersection(ids)]


def header(revision, groups, cases):
    require(revision.strip() and not re.search(r"\s", revision), "Use one revision identifier")
    digest = sha256()
    for name, trigger, cost, keys in groups:
        for line in [name, trigger, cost, *(part for k in keys for part in cases[k])]:
            digest.update((line + "\n").encode("utf-8"))
    return f"# {revision} {digest.hexdigest()}"


def expand_target(target, keys):
    if target in keys:
        return [target], False
    if len(target) == 1 and target.isupper():
        matched = sorted(k for k in keys if k[0] == target)
        require(matched, f"Unexpected or duplicate {target}")
        return matched, True
    match = RANGE.fullmatch(target)
    if match:
        family, start_s, end_s = match.groups()
        start_id, end_id = f"{family}{start_s}", f"{family}{end_s}"
        start_n, end_n = int(start_s), int(end_s)
        require(start_id in keys and end_id in keys and start_n < end_n, f"Unexpected or duplicate {target}")
        return [k for k in sorted(keys, key=lambda x: (x[0], int(x[1:])))
                if k[0] == family and start_n <= int(k[1:]) <= end_n], True
    require(False, f"Unexpected or duplicate {target}")


def verify(lines, expected, keys):
    require(lines and lines[0] == expected, "Wrong revision, selection or check content")
    seen = {}
    for i, line in enumerate(lines[1:], 2):
        if not line.strip():
            continue
        fields = line.split(maxsplit=2)
        require(len(fields) == 3, f"Line {i} needs ID, result and evidence or reason")
        target, result, evidence = fields
        covered, is_category = expand_target(target, keys)
        require(all(k not in seen for k in covered), f"Unexpected or duplicate {target}")
        if is_category:
            require(result == "skip", f"Category row {target} must use skip with a brief reason")
        else:
            require(result in RESULTS, f"Unresolved placeholder or result at {target}")
        cleaned = evidence.strip().rstrip(".!?").lower()
        require(cleaned and cleaned not in PLACEHOLDERS,
                f"Unresolved placeholder or result at {target}")
        for key in covered:
            seen[key] = result
    require(set(seen) == keys, f"Missing {sorted(keys - seen.keys())}")
    return Counter(seen.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    subs.add_parser("list", help="show selectors only").add_argument("families", nargs="*")
    subs.add_parser("show", help="read one case").add_argument("id")
    for cmd in ("start", "verify"):
        sub = subs.add_parser(cmd, help="select whole groups by member ID, or omit IDs for all")
        sub.add_argument("revision")
        if cmd == "verify":
            sub.add_argument("file", type=Path)
        sub.add_argument("ids", nargs="*")
    args = parser.parse_args()
    try:
        groups, cases = inventory()
        if args.action == "list":
            unknown = set(args.families) - {key[0] for key in cases}
            require(not unknown, f"Unknown families {sorted(unknown)}")
            for name, trigger, _, keys in groups:
                if not args.families or keys[0][0] in args.families:
                    label = keys[0] if len(keys) == 1 else f"{keys[0]}–{keys[-1]}"
                    print(label, name, trigger, sep=" | ")
            return
        if args.action == "show":
            name, trigger, cost, _ = selected(groups, cases, [args.id])[0]
            print(name, trigger, cost, *cases[args.id], sep="\n\n")
            return
        scope = selected(groups, cases, args.ids)
        stamp = header(args.revision, scope, cases)
        keys = [k for g in scope for k in g[3]]
        if args.action == "start":
            print(stamp)
            for key in keys:
                print(key, "? ?")
            return
        counts = verify(args.file.read_text(encoding="utf-8").splitlines(), stamp, set(keys))
        print(f"{len(keys)} accounted for", *(f"{s}={counts[s]}" for s in RESULTS))
        print("Accounting only. Review the evidence and any unresolved results.")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
