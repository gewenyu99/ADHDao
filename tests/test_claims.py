import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/adhdao/scripts/claims.py'


class ClaimsTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repo = Path(self.directory.name, 'repo')
        self.repo.mkdir()
        self.git('init', '-q')
        for name in ('kept.txt', 'edited.txt', 'removed.txt'):
            (self.repo / name).write_text('original\n')
        self.git('add', '.')
        self.git('-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false', 'commit', '-qm', 'base')
        self.commit = self.git('rev-parse', 'HEAD').strip()

    def git(self, *args):
        return subprocess.run(['git', '-C', self.repo, *args], check=True, capture_output=True, text=True).stdout

    def states(self, **fields):
        claim = {'claim': 'c', 'repo': str(self.repo), 'commit': self.commit, 'paths': ['kept.txt'], **fields}
        source = Path(self.directory.name, 'claims.json')
        source.write_text(json.dumps([claim]))
        output = subprocess.run([sys.executable, SCRIPT, source], check=True, capture_output=True, text=True).stdout
        return [line.split('\t')[0] for line in output.splitlines()]

    def test_reports_each_path(self):
        (self.repo / 'edited.txt').write_text('new\n')
        (self.repo / 'removed.txt').unlink()
        self.assertEqual(self.states(paths=['kept.txt', 'edited.txt', 'removed.txt']), ['unchanged', 'changed', 'missing'])

    def test_ignores_uncited_changes(self):
        (self.repo / 'edited.txt').write_text('new\n')
        self.assertEqual(self.states(), ['unchanged'])

    def test_marks_unverifiable_claims_unknown(self):
        self.assertEqual(self.states(commit=self.commit[:7]), ['unknown'])
        self.assertEqual(self.states(commit='0' * 40), ['unknown'])
        self.assertEqual(self.states(paths=['never-existed.txt']), ['unknown'])
        self.assertEqual(self.states(paths=None), ['unknown'])

    def test_never_runs_the_verify_command(self):
        marker = Path(self.directory.name, 'marker')
        self.states(verify=f'touch {marker}')
        self.assertFalse(marker.exists())

    def run_file(self, content):
        source = Path(self.directory.name, 'claims.json')
        source.write_bytes(content)
        return subprocess.run([sys.executable, SCRIPT, source], capture_output=True, text=True)

    def commit_all(self):
        self.git('add', '.')
        self.git('-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false', 'commit', '-qm', 'more')
        return self.git('rev-parse', 'HEAD').strip()

    def test_compares_links_and_line_endings(self):
        os.symlink('kept.txt', self.repo / 'link')
        os.symlink('nowhere', self.repo / 'dangling')
        (self.repo / '.gitattributes').write_text('*.crlf text eol=crlf\n')
        (self.repo / 'lines.crlf').write_bytes(b'one\r\ntwo\r\n')
        commit = self.commit_all()
        self.assertEqual(self.states(commit=commit, paths=['link', 'dangling', 'lines.crlf']), ['unchanged', 'unchanged', 'unknown'])
        (self.repo / 'link').unlink()
        os.symlink('edited.txt', self.repo / 'link')
        self.assertEqual(self.states(commit=commit, paths=['link']), ['changed'])

    def test_resolves_paths_from_the_repository_root(self):
        (self.repo / 'src').mkdir()
        (self.repo / 'src/a.txt').write_text('a\n')
        commit = self.commit_all()
        self.assertEqual(self.states(commit=commit, repo=str(self.repo / 'src'), paths=['src/a.txt']), ['unchanged'])
        self.assertEqual(self.states(commit=commit, paths=['src']), ['unknown'])

    def test_never_reads_through_a_replaced_parent_folder(self):
        outside = Path(self.directory.name, 'outside')
        (self.repo / 'src/deep').mkdir(parents=True)
        (self.repo / 'src/deep/a.txt').write_text('a\n')
        commit = self.commit_all()
        (self.repo / 'src').rename(outside)
        os.symlink(outside, self.repo / 'src')
        self.assertEqual(self.states(commit=commit, paths=['src/deep/a.txt']), ['missing'])
        (outside / 'deep/a.txt').write_text('outside\n')
        self.assertEqual(self.states(commit=commit, paths=['src/deep/a.txt']), ['missing'])

    def test_untouched_crlf_files_are_not_changed(self):
        self.git('config', 'core.autocrlf', 'false')
        (self.repo / 'crlf.txt').write_bytes(b'one\r\n')
        (self.repo / 'lf.txt').write_bytes(b'one\n')
        commit = self.commit_all()
        self.git('config', 'core.autocrlf', 'true')
        (self.repo / 'lf.txt').unlink()
        self.git('checkout', '--', 'lf.txt')
        self.assertEqual((self.repo / 'lf.txt').read_bytes(), b'one\r\n')
        self.assertEqual(self.states(commit=commit, paths=['crlf.txt', 'lf.txt']), ['unchanged', 'unknown'])
        (self.repo / 'crlf.txt').write_bytes(b'two\r\n')
        self.assertEqual(self.states(commit=commit, paths=['crlf.txt']), ['changed'])

    def test_never_runs_configured_filters(self):
        marker = Path(self.directory.name, 'marker')
        (self.repo / 'edited.txt').write_text('new\n')
        for name in ('custom', 'unset', 'unspecified'):
            for kind in ('clean', 'process'):
                with self.subTest(name=name, kind=kind):
                    (self.repo / '.gitattributes').write_text(f'*.txt filter={name}\n')
                    self.git('config', f'filter.{name}.{kind}', f"touch '{marker}'; cat")
                    states = self.states(paths=['kept.txt', 'edited.txt', './edited.txt'])
                    self.git('config', '--unset', f'filter.{name}.{kind}')
                    self.assertEqual(states, ['unchanged', 'changed', 'changed'])
                    self.assertFalse(marker.exists())

    def test_filters_matching_a_dotted_path_cannot_run_or_fake_a_result(self):
        marker = Path(self.directory.name, 'marker')
        (self.repo / 'edited.txt').write_text('new\n')
        (self.repo / '.gitattributes').write_text('*/edited.txt filter=custom\n')
        self.git('config', 'filter.custom.clean', f"touch '{marker}'; echo original")
        self.assertEqual(self.states(paths=['./edited.txt']), ['changed'])
        self.assertFalse(marker.exists())

    def test_ignores_replacement_objects(self):
        (self.repo / 'kept.txt').write_text('newer\n')
        newer = self.commit_all()
        self.git('config', 'core.useReplaceRefs', 'true')
        for suffix in ('', ':kept.txt'):
            with self.subTest(suffix=suffix):
                self.git('replace', self.commit + suffix, newer + suffix)
                self.assertEqual(self.states(), ['changed'])
                self.git('replace', '-d', self.git('rev-parse', self.commit + suffix).strip())

    def test_grafts_do_not_change_the_cited_commit(self):
        (self.repo / 'kept.txt').write_text('newer\n')
        newer = self.commit_all()
        (self.repo / '.git/info').mkdir(exist_ok=True)
        (self.repo / '.git/info/grafts').write_text(f'{self.commit} {newer}\n{newer}\n')
        self.assertEqual(self.states(), ['changed'])
        self.assertEqual(self.states(commit=newer), ['unchanged'])

    def test_never_runs_a_configured_file_monitor(self):
        marker = Path(self.directory.name, 'marker')
        self.git('config', 'core.fsmonitor', f"touch '{marker}'; false")
        marker.unlink(missing_ok=True)
        (self.repo / 'edited.txt').write_text('new\n')
        self.assertEqual(self.states(paths=['kept.txt', 'edited.txt']), ['unchanged', 'changed'])
        self.assertFalse(marker.exists())

    def test_never_fetches_missing_objects(self):
        (self.repo / 'kept.txt').write_text('older\n')
        commit = self.commit_all()
        (self.repo / 'kept.txt').write_text('newer\n')
        self.commit_all()
        self.git('config', 'uploadpack.allowFilter', 'true')
        self.git('config', 'uploadpack.allowAnySHA1InWant', 'true')
        clone = Path(self.directory.name, 'clone')
        marker = Path(self.directory.name, 'marker')
        self.git('clone', '-q', '--filter=blob:none', self.repo.as_uri(), str(clone))
        self.git('-C', str(clone), 'config', 'remote.origin.uploadpack', f"touch '{marker}'; git-upload-pack")
        self.assertEqual(self.states(repo=str(clone), commit=commit), ['unknown'])
        self.assertFalse(marker.exists())

    def test_uses_only_the_recorded_repository_and_commit(self):
        tree = self.git('rev-parse', 'HEAD^{tree}').strip()
        self.assertEqual(self.states(commit=tree), ['unknown'])
        self.assertEqual(self.states(repo=''), ['unknown'])
        with unittest.mock.patch.dict(os.environ, GIT_DIR=str(Path(self.directory.name, 'elsewhere'))):
            self.assertEqual(self.states(), ['unchanged'])

    def test_malformed_claims_do_not_stop_the_batch(self):
        good = {'claim': 'c', 'repo': str(self.repo), 'commit': self.commit, 'paths': ['kept.txt'], 'verify': 'v'}
        broken = ['text', None, {**good, 'paths': [1]}, {**good, 'paths': [['x']]}, {**good, 'paths': ['a\0b']}, {**good, 'repo': 'a\0b'}]
        for entry in broken:
            with self.subTest(entry=entry):
                result = self.run_file(json.dumps([good, entry, good]).encode())
                self.assertEqual([line.split('\t')[0] for line in result.stdout.splitlines()], ['unchanged', 'unknown', 'unchanged'])
        self.assertEqual(self.states(claim='a\nmissing\tb', verify=None), ['unchanged'])

    def test_rejects_an_unreadable_claims_file(self):
        for content in (b'', b'[{', b'{}', b'null', b'\xff', b'[' * 100000):
            with self.subTest(content=content[:9]):
                result = self.run_file(content)
                self.assertEqual((result.returncode, result.stdout), (2, ''))
                self.assertNotIn('Traceback', result.stderr)


if __name__ == '__main__':
    unittest.main()
