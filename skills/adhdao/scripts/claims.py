import json
import os
import re
import subprocess
import sys
from pathlib import Path

GIT_ENVIRONMENT = {name: value for name, value in os.environ.items() if not name.startswith('GIT_')}
GIT_ENVIRONMENT.update(GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='', GIT_NO_REPLACE_OBJECTS='1')


def git(repo, *args, **options):
    return subprocess.run(['git', '-c', 'core.fsmonitor=false', '-C', repo, *args], capture_output=True, env=GIT_ENVIRONMENT, **options)


def with_lf(content):
    return content.replace(b'\r\n', b'\n')


def compare(original, content):
    if content == original:
        return 'unchanged'
    return 'unknown' if with_lf(content) == with_lf(original) else 'changed'


def path_state(root, commit, path):
    if not isinstance(path, str):
        return 'unknown'
    current = Path(root, path)
    try:
        original = git(root, 'cat-file', 'blob', f'{commit}:{path}')
        if original.returncode:
            return 'unknown'
        if any(Path(root, parent).is_symlink() for parent in Path(path).parents):
            return 'missing'
        if current.is_symlink():
            return compare(original.stdout, os.fsencode(os.readlink(current)))
        if not current.is_file():
            return 'missing'
        return compare(original.stdout, current.read_bytes())
    except (OSError, ValueError):
        return 'unknown'


def repo_root(repo):
    try:
        found = git(repo, 'rev-parse', '--show-toplevel')
    except (OSError, ValueError):
        return None
    return None if found.returncode else os.fsdecode(found.stdout.rstrip(b'\n'))


def claim_states(claim):
    repo = claim.get('repo')
    commit = claim.get('commit')
    paths = claim.get('paths')
    if not (isinstance(repo, str) and repo and isinstance(commit, str) and isinstance(paths, list) and paths):
        return [('', 'unknown')]
    if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', commit):
        return [('', 'unknown')]
    root = repo_root(repo)
    if root is None or git(root, 'rev-parse', '--verify', f'{commit}^{{commit}}').stdout.decode().strip() != commit:
        return [(path, 'unknown') for path in paths]
    return [(path, path_state(root, commit, path)) for path in paths]


def field(value):
    if not isinstance(value, str) or not value:
        return '-'
    return re.sub(r'[\x00-\x1f\x7f-\x9f\u2028\u2029]', ' ', value)


def main(arguments):
    if len(arguments) != 1:
        print('Usage: claims.py claims.json', file=sys.stderr)
        return 2
    try:
        claims = json.loads(Path(arguments[0]).read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError) as error:
        print(f'Cannot read claims: {error}', file=sys.stderr)
        return 2
    if not isinstance(claims, list):
        print('Cannot read claims: expected a JSON list', file=sys.stderr)
        return 2
    sys.stdout.reconfigure(errors='backslashreplace')
    for entry in claims:
        claim = entry if isinstance(entry, dict) else {}
        for path, state in claim_states(claim):
            print('\t'.join([state, field(path), field(claim.get('claim')), field(claim.get('verify'))]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
