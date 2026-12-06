"""Package checks: skill folder, version tags, skill file, skill ZIP and README (jelk package layout 2).

Run: python3 tests/test_package.py, or with the other tests: python3 -m unittest discover -s tests
Python standard library only (no browser).
"""
import io
import json
import os
import re
import subprocess
import sys
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = 'mini-graphics'
REPO = 'https://github.com/canotir/mini-graphics-designer'
SKILL_DIR = os.path.join(ROOT, 'skill', NAME)
META_TAG_MAX_LINE = 15                 # jelk package layout 2, section 3
DESCRIPTION_MAX_CHARS = 200            # jelk package layout 2, section 4.1 (limit of claude.ai)
SEMVER_RE = r'\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?'
# The page calls only window.claude.use('db'), so the skill declares only the database.
# user is declared as in Mini UI Designer and as the capability guide tells; the page uses only db.
CAPABILITIES = {'db': {'rules': [{'path': '', 'read': 'view', 'write': 'owner'}]}, 'user': {}}
# Files of the skill folder. The installer zips the full folder, so no other file is allowed.
SKILL_FILES = sorted(['SKILL.md', 'assets/index.html', 'references/data-notes.md', 'references/integration.md', 'scripts/page_check.py'])
# Other places in the page that hold the version: (description, regular expression with one group).
PAGE_VERSIONS = [('APP_VERSION constant', r"const APP_VERSION = '([^']+)';"),
                 ('mini-graphics-version meta tag', r'<meta name="mini-graphics-version" content="([^"]+)">'),
                 ('header comment', r'\n  Mini Graphics Designer (\S+)\. MIT')]
COMMAND_RE = r'^\| `(/' + re.escape(NAME) + r'(?: [a-z]+)?)` \|'


def read(*rel):
    with open(os.path.join(ROOT, *rel), encoding='utf-8') as fh:
        return fh.read()


def skill_files():
    found = []
    for base, _dirs, files in os.walk(SKILL_DIR):
        for f in files:
            found.append(os.path.relpath(os.path.join(base, f), SKILL_DIR).replace(os.sep, '/'))
    return sorted(found)


def section(text, heading):
    """The text of a level-2 section of a Markdown file, without the heading ('' if the section is not there)."""
    m = re.search(r'^## ' + re.escape(heading) + r'\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    return m.group(1) if m else ''


def skill_version():
    m = re.search(r'^# ' + re.escape(NAME) + r'\n\nJelk-package: ' + re.escape(NAME) + r'@(\S+)\n', read('skill', NAME, 'SKILL.md'), re.M)
    return m.group(1) if m else None


def build_zip():
    """The skill file as the installer prompt makes it: a ZIP of the skill folder, with the folder at the top level."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel in skill_files():
            z.write(os.path.join(SKILL_DIR, rel), NAME + '/' + rel)
    return buf.getvalue()


class SkillFolder(unittest.TestCase):
    def test_exact_files(self):
        self.assertEqual(skill_files(), SKILL_FILES)

    def test_page_check_runs(self):
        r = subprocess.run([sys.executable, '-I', os.path.join(SKILL_DIR, 'scripts', 'page_check.py')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out['package'], NAME)
        self.assertEqual(out['version'], skill_version())
        self.assertEqual(out['bytes'], os.path.getsize(os.path.join(SKILL_DIR, 'assets', 'index.html')))


class SkillFile(unittest.TestCase):
    def setUp(self):
        self.skill = read('skill', NAME, 'SKILL.md')

    def test_frontmatter(self):
        fm = re.match(r'^---\nname: (\S+)\ndescription: "([^"\n]*)"\n---\n', self.skill)
        self.assertIsNotNone(fm, 'frontmatter with name and description')
        self.assertEqual(fm.group(1), NAME)
        self.assertLessEqual(len(fm.group(2)), DESCRIPTION_MAX_CHARS)
        self.assertIn('/' + NAME, fm.group(2))

    def test_jelk_package_line(self):
        v = skill_version()
        self.assertIsNotNone(v, 'Jelk-package line directly below the top heading')
        self.assertRegex(v, '^' + SEMVER_RE + '$')

    def test_repository_and_license(self):
        self.assertIn('Source: ' + REPO + ' (MIT license).', self.skill)

    def test_no_jelk_commands(self):
        self.assertNotIn('/jelk', self.skill)

    def test_capabilities(self):
        self.assertIn(json.dumps(CAPABILITIES), self.skill)

    def test_capabilities_match_the_page(self):
        page = read('skill', NAME, 'assets', 'index.html')
        used = sorted(set(re.findall(r"claude\.use\('([a-z]+)'\)", page)))
        self.assertTrue(set(used) <= set(CAPABILITIES), used)
        self.assertIn('db', used)

    def test_commands(self):
        cmds = re.findall(COMMAND_RE, section(self.skill, 'Commands'), re.M)
        self.assertEqual(cmds, ['/' + NAME + ' ' + c for c in ('new', 'open', 'list', 'update', 'review')])

    def test_sections_of_the_command_table_exist(self):
        for cmd, sec in re.findall(r'^\| `/' + re.escape(NAME) + r' ([a-z]+)` \|[^|]*\| (\d+) \|$', self.skill, re.M):
            self.assertIsNotNone(re.search(r'(?m)^## ' + sec + r' `/' + re.escape(NAME) + ' ' + cmd + '`$', self.skill), cmd)

    def test_referenced_sections_of_the_integration_doc(self):
        integ = read('skill', NAME, 'references', 'integration.md')
        for sec in set(re.findall(r'section (\d+) of `references/integration\.md`', self.skill)):
            self.assertRegex(integ, r'(?m)^## ' + sec + ' ', 'integration.md section ' + sec)
        for sec in set(re.findall(r'section (\d+\.\d+) of `references/integration\.md`', self.skill)):
            self.assertRegex(integ, r'(?m)^### ' + re.escape(sec) + ' ', 'integration.md section ' + sec)


class Versions(unittest.TestCase):
    """All locations of the release table in CLAUDE.md hold the same version."""

    def setUp(self):
        self.ver = skill_version()
        self.assertIsNotNone(self.ver)

    def test_page(self):
        page = read('skill', NAME, 'assets', 'index.html')
        tag = [line for line in page.split('\n')[:META_TAG_MAX_LINE] if 'name="jelk-package"' in line]
        self.assertEqual(len(tag), 1, 'page meta tag within the first 15 lines')
        self.assertIn('content="' + NAME + '@' + self.ver + '"', tag[0])
        for what, rx in PAGE_VERSIONS:
            m = re.search(rx, page)
            self.assertTrue(m and m.group(1) == self.ver, f'{what}: {m and m.group(1)}')

    def test_integration_doc(self):
        m = re.search(r'^Version: (' + SEMVER_RE + r')\.', read('skill', NAME, 'references', 'integration.md'), re.M)
        self.assertTrue(m and m.group(1) == self.ver, m and m.group(1))

    def test_data_notes(self):
        release = self.ver.split('-')[0]
        self.assertRegex(read('skill', NAME, 'references', 'data-notes.md'), r'(?m)^## ' + re.escape(release) + r'\b')

    def test_changelog_top(self):
        m = re.search(r'^## (\S+) ', read('CHANGELOG.md'), re.M)
        self.assertTrue(m and m.group(1) == self.ver, m and m.group(1))

    def test_readme_status(self):
        m = re.search(r'Status: \**(?:version )?(' + SEMVER_RE + r')\b', read('README.md'))
        self.assertTrue(m and m.group(1) == self.ver, m and m.group(1))

    def test_specification(self):
        m = re.search(r'^Version: (' + SEMVER_RE + r')\.', read('docs', 'specification.md'), re.M)
        self.assertTrue(m and m.group(1) == self.ver, m and m.group(1))


class SkillZip(unittest.TestCase):
    def test_zip_has_exactly_the_skill_files(self):
        with zipfile.ZipFile(io.BytesIO(build_zip())) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(sorted(z.namelist()), sorted(NAME + '/' + f for f in SKILL_FILES))
            for rel in SKILL_FILES:
                with open(os.path.join(SKILL_DIR, rel), 'rb') as fh:
                    self.assertEqual(z.read(NAME + '/' + rel), fh.read(), rel)


class Readme(unittest.TestCase):
    def setUp(self):
        self.readme = read('README.md')

    def test_installer_prompt(self):
        install = section(self.readme, 'Install or update')
        self.assertIn(f'Install or update the Claude skill {NAME} from {REPO}.', install)
        self.assertIn(f'skill/{NAME}/SKILL.md', install)
        self.assertIn(f'"Jelk-package: {NAME}@X.Y.Z"', install)
        self.assertIn(f'Make the file {NAME}.skill: a ZIP file of the folder skill/{NAME}, with the folder {NAME}/ at the top level.', install)

    def test_no_jelk_install_or_update_command(self):
        self.assertNotRegex(self.readme, r'/jelk (install|update)')

    def test_command_table_matches_the_skill(self):
        skill_cmds = re.findall(COMMAND_RE, section(read('skill', NAME, 'SKILL.md'), 'Commands'), re.M)
        readme_cmds = re.findall(COMMAND_RE, section(self.readme, 'Skill commands'), re.M)
        self.assertEqual([c for c in readme_cmds if c != '/' + NAME], skill_cmds)
        self.assertIn('/' + NAME, readme_cmds, 'row for the command without a word')


if __name__ == '__main__':
    unittest.main(verbosity=2)
