from pathlib import Path
import re
from typing import Optional

PRIVATE_PATH_PATTERNS = (
    re.compile(r'(?i)(?<![A-Za-z0-9_])(?:/(?:private|System/Volumes/Data))?/(?:Users|home)/[A-Za-z0-9._-]+(?:/|\b)'),
    re.compile(r'(?i)(?<![A-Za-z0-9_])[A-Za-z]:[\\/](?:Users|Documents and Settings)[\\/]'),
    re.compile(r'(?i)(?<![A-Za-z0-9_])~/[a-z0-9_][a-z0-9_.-]*'),
    re.compile(r'(?i)(?<![A-Za-z0-9_])~/\.(?!agents(?![a-z0-9_-]))[a-z0-9_][a-z0-9_.-]*'),
    re.compile(r'(?<![A-Za-z0-9_])~[A-Za-z0-9._-]+/'),
)

BARE_URL_RE = re.compile(r'https?://\S+')
CHECK_LINK_RE = re.compile(r'\[([A-Z]\d{2,})\]\([^)#]+#([a-z]\d{2,})\)')


def find_private_path_leaks(text: str) -> list[str]:
    hits: list[str] = []
    for pattern in PRIVATE_PATH_PATTERNS:
        hits.extend(m.group(0) for m in pattern.finditer(text))
    return hits


def validate_skill_frontmatter(core: str) -> None:
    assert core.startswith('---\nname: adhdao\n'), 'SKILL.md must start with adhdao frontmatter'
    end = core.find('\n---\n', 4)
    assert end != -1, 'SKILL.md missing closing frontmatter delimiter'
    fm = core[4:end]
    desc_lines = [line for line in fm.splitlines() if line.startswith('description:')]
    assert len(desc_lines) == 1, f'Expected single description line in frontmatter: {desc_lines}'
    val = desc_lines[0][len('description:'):].strip()
    assert val and not val.startswith(('>', '|')), f'Use a single-line description without YAML block scalar: {val}'


def validate_playbook(domain: str, pb_text: str) -> None:
    assert f'({domain}.md)' in pb_text and f'({domain}-guide.md)' in pb_text, f'{domain}-playbook.md missing backlinks'
    assert '**Verification.' not in pb_text, f'{domain}-playbook.md duplicates guide verification block'
    match = re.search(r'^## Prior art[ \t]*$', pb_text, re.M)
    assert match is not None, f'{domain}-playbook.md missing Prior art section'
    before = pb_text[:match.start()].strip()
    after = pb_text[match.end():]
    next_h2 = re.search(r'^## ', after, re.M)
    prior_section = after[:next_h2.start()] if next_h2 else after
    assert len(before.splitlines()) >= 5, f'{domain}-playbook.md missing design flow body before Prior art'
    bullets = [line for line in prior_section.splitlines() if line.startswith('- ')]
    assert len(bullets) >= 2, f'{domain}-playbook.md must list at least 2 Prior art entries'


def _markdown_section(text: str, heading: Optional[str]) -> str:
    if heading is None:
        first_h2 = re.search(r'^## ', text, re.M)
        return text[:first_h2.start()] if first_h2 else text
    match = re.search(rf'^## {re.escape(heading)}[ \t]*$', text, re.M)
    assert match is not None, f'Missing section: ## {heading}'
    after = text[match.end():]
    next_h2 = re.search(r'^## ', after, re.M)
    return after[:next_h2.start()] if next_h2 else after


def _table_data_rows(section: str, expected_cols: int) -> list[list[str]]:
    rows: list[list[str]] = []
    saw_sep = False
    for line in section.splitlines():
        if not line.startswith('|'):
            continue
        if re.fullmatch(r'\|(?:\s*---+\s*\|)+', line.strip()):
            saw_sep = True
            continue
        if not saw_sep:
            continue
        assert line.rstrip().endswith('|'), f'Malformed table row: {line}'
        cells = [cell.strip() for cell in line.strip().strip('|').split('|')]
        assert len(cells) == expected_cols and all(cells), f'Expected {expected_cols} non-empty cells: {line}'
        rows.append(cells)
    assert saw_sep, 'Missing Markdown table header separator'
    return rows


def validate_direct_session_prompts(
    core_text: str,
    interactive_text: str,
    blind_spots_text: str,
    memory_text: str,
) -> None:
    assert '(references/blind-spots.md)' in core_text, 'SKILL.md must link references/blind-spots.md'
    each_turn = _markdown_section(core_text, 'Each turn')
    assert '(references/interactive.md)' in each_turn, (
        'SKILL.md Each turn must link references/interactive.md for the backlog/commitment loop'
    )
    assert re.search(
        r'\bbacklog\b[^\n]*\bcommitment\b[^\n]*\bstart\b[^\n]*\bimmediately\b',
        each_turn,
        re.I,
    ), 'SKILL.md Each turn must wire the backlog/commitment loop and immediate start'
    assert '(blind-spots.md)' in interactive_text and '(checkpoints.md)' in interactive_text, (
        'interactive.md must link blind-spots.md and checkpoints.md'
    )

    scope_re = re.compile(
        r'direct engineer sessions only[^\n]*never[^\n]*subagents[^\n]*board tasks[^\n]*automations',
        re.I,
    )
    carry_re = re.compile(r'\bremind\b[^\n]*carry (?:it )?forward[^\n]*dismiss', re.I)

    for doc_name, text in (('interactive.md', interactive_text), ('blind-spots.md', blind_spots_text)):
        intro = _markdown_section(text, None)
        assert scope_re.search(intro), f'{doc_name} intro missing negated direct-session scope guard'
        intro_low = intro.lower()
        for token in ('resolve', 'default', 'remotely relevant', 'dismiss'):
            assert token in intro_low, f'{doc_name} intro missing required rule token: {token}'

    interactive_intro = _markdown_section(interactive_text, None)
    assert carry_re.search(interactive_intro), 'interactive.md intro missing carry-forward reminder rule'

    backlog_section = _markdown_section(interactive_text, 'Work backlog and commitment loop')
    assert scope_re.search(backlog_section), (
        'interactive.md Work backlog and commitment loop missing negated direct-session scope guard'
    )
    assert re.search(r'\btransition\b[^\n]*\bremind\b[^\n]*\blist\b[^\n]*next', backlog_section, re.I), (
        'interactive.md Work backlog and commitment loop missing transition reminder to list next work'
    )
    backlog_low = backlog_section.lower()
    for token in ('expand', 'organize', 'prioritized', 'replay', 'tangents', 'now.md', 'ideas.md'):
        assert token in backlog_low, f'Work backlog and commitment loop missing required token: {token}'
    assert re.search(r'\bnever\b[^\n]*upgrad\w*[^\n]*idea[^\n]*commitment', backlog_section, re.I), (
        'interactive.md Work backlog and commitment loop missing negated idea-to-commitment rule'
    )
    assert re.search(
        r'\bgently prod\b[^\n]*keep asking until[^\n]*explicitly commit[^\n]*\bunless\b[^\n]*pause or stop',
        backlog_section,
        re.I,
    ), 'interactive.md Work backlog and commitment loop missing gentle-prod explicit-commitment and unless pause/stop rule'
    start_match = re.search(r'\bcommit\b([^.\n]*)\bstart\b[^\n]*\bimmediately\b', backlog_section, re.I)
    assert start_match and not re.search(r'\b(?:not|never|don\'t|do not)\b', start_match.group(1), re.I), (
        'interactive.md Work backlog and commitment loop missing non-negated immediate start upon commitment'
    )

    assert re.search(r'^\|\s*NOW\.md\s*\|[^\n]*backlog[^\n]*commitment', memory_text, re.I | re.M), (
        'memory.md NOW.md row must track active sorted backlog and commitment'
    )
    assert re.search(r'^\|\s*IDEAS\.md\s*\|[^\n]*parked[^\n]*backlog', memory_text, re.I | re.M), (
        'memory.md IDEAS.md row must track parked backlog options'
    )

    what_if_section = _markdown_section(blind_spots_text, 'Engineering what-if stress-tests')
    what_if_rows = _table_data_rows(what_if_section, expected_cols=3)
    assert len(what_if_rows) >= 11, f'Expected at least 11 engineering what-if rows, found {len(what_if_rows)}'
    for cells in what_if_rows:
        assert re.search(r'\[[A-Z]\d{2,}\]\([^)]+#[a-z]\d{2,}\)', cells[2]), (
            f'What-if row missing check-ID link in column 3: {cells[0]}'
        )

    signals_section = _markdown_section(blind_spots_text, 'Process and conversation signals')
    signal_rows = _table_data_rows(signals_section, expected_cols=2)
    assert len(signal_rows) >= 1, 'blind-spots.md Process and conversation signals table must be non-empty'

    follow_section = _markdown_section(blind_spots_text, 'Follow the answer')
    assert carry_re.search(follow_section), 'blind-spots.md Follow the answer missing carry-forward reminder rule'


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    skill = root / 'skills' / 'adhdao'
    refs = skill / 'references'
    core = (skill / 'SKILL.md').read_text(encoding='utf-8')
    validate_skill_frontmatter(core)
    assert 'references/memory.md' in core and 'references/tours.md' in core
    assert (skill / 'scripts/pr_tour.mjs').is_file()

    published_docs = [root / 'README.md', *sorted(skill.rglob('*.md'))]
    for doc in published_docs:
        text = doc.read_text(encoding='utf-8')
        assert not BARE_URL_RE.search(text), (doc, BARE_URL_RE.findall(text))
        for link in re.findall(r'\]\(([^)]+)\)', text):
            path, _, anchor = link.partition('#')
            dest = (doc.parent / path).resolve() if path else doc
            assert root in dest.parents and dest.exists(), (doc, link)
            if anchor:
                assert f'## {anchor.upper()}\n' in dest.read_text(encoding='utf-8'), (doc, link)
        for label, anchor in CHECK_LINK_RE.findall(text):
            assert anchor == label.lower(), (doc, label, anchor)

    published_files = [
        root / 'README.md',
        *[p for p in sorted((root / 'tests').rglob('*.py')) if p.is_file()],
        *[p for p in sorted(skill.rglob('*')) if p.is_file()],
    ]
    for path in published_files:
        try:
            content = path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            continue
        leaks = find_private_path_leaks(content)
        assert not leaks, (path, leaks)

    ids = set()
    playbooks = set()
    topics = (refs / 'topics.md').read_text(encoding='utf-8')
    for guide in sorted(refs.glob('*-guide.md')):
        domain = guide.name[:-len('-guide.md')]
        index = refs / f'{domain}.md'
        playbook = refs / f'{domain}-playbook.md'
        assert f'({index.name})' in topics and f'({guide.name})' in topics
        assert playbook.is_file(), f'Missing playbook for {domain}: {playbook}'
        assert f'({playbook.name})' in topics, f'Unrouted playbook in topics.md: {playbook.name}'
        text = guide.read_text(encoding='utf-8')
        assert f'({playbook.name})' in text, f'Guide missing playbook link: {guide.name}'
        pb_text = playbook.read_text(encoding='utf-8')
        validate_playbook(domain, pb_text)
        playbooks.add(playbook.name)

        explained = re.findall(r'^## ([A-Z]\d+)\n', text, re.M)
        listed = re.findall(r'\[([A-Z]\d+) · [^\]]+\]\(([^)]+)\)', index.read_text(encoding='utf-8'))
        assert listed == [(key, f'{guide.name}#{key.lower()}') for key in explained], index
        for key, part in zip(explained, re.split(r'^## [A-Z]\d+\n', text, flags=re.M)[1:]):
            assert key not in ids and '**Verification.' in part, key
            ids.add(key)

    assert playbooks == {p.name for p in refs.glob('*-playbook.md')}, 'Orphan playbook without matching guide'

    minimum = dict(G=34, T=20, C=40, A=22, P=16, R=12, D=30, X=9, B=4, L=16, S=31, N=14, U=10, E=18)
    required = {f'{family}{n:02}' for family, end in minimum.items() for n in range(1, end + 1)}
    assert required <= ids, sorted(required - ids)
    assert f'across all {len(ids)} checks' in topics, f'topics.md check count out of sync with {len(ids)}'
    print(f'{len(ids)} unique checks with matching guides, {len(playbooks)} playbooks and verification steps')

    board = refs / 'agent.md'
    pending = [board]
    visited = set()
    while pending:
        doc = pending.pop()
        if doc in visited:
            continue
        visited.add(doc)
        assert doc.parent == refs and doc.name not in {'interactive.md', 'blind-spots.md', 'memory.md'}, doc
        text = doc.read_text(encoding='utf-8')
        assert not re.search(r'silly question', text, re.I), doc
        for link in re.findall(r'\]\(([^)]+)\)', text):
            path = link.partition('#')[0]
            if path:
                pending.append((doc.parent / path).resolve())

    assert refs / 'workflows.md' in visited
    for pb in sorted(playbooks):
        assert refs / pb in visited, f'Playbook not reachable from board graph: {pb}'
    assert 'task board' in board.read_text()
    roles = (refs / 'interactive.md').read_text(encoding='utf-8')
    blind_spots = (refs / 'blind-spots.md').read_text(encoding='utf-8')
    memory_doc = (refs / 'memory.md').read_text(encoding='utf-8')
    for role in ['Observer', 'Investigators', 'Designers', 'Implementers', 'Testers', 'Reviewers']:
        assert f'**{role}**' in roles, role
    validate_direct_session_prompts(core, roles, blind_spots, memory_doc)
    assert 'observer' in core and 'first' in core
    assert 'agent.md' in core and 'pointing and calling' in core.lower()
    for name in ['memory.md', 'topics.md', 'agent.md']:
        assert 'pointing and calling' in (refs / name).read_text(encoding='utf-8').lower(), name
    print(f'Checked {len(visited)} board documents and six linked session roles')


if __name__ == '__main__':
    main()
