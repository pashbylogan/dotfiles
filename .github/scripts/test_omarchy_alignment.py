"""Check native Omarchy contracts without touching the desktop. [D-CI]"""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
VERIFY = (REPO / '.github/scripts/verify.sh').read_text()
DOCK_CHECK = 'if [ "$(omarchy dock visibility 2>/dev/null)" = off ]; then'


def section(text, start, end):
    return start + text.split(start, 1)[1].split(end, 1)[0]


class OmarchyAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)

    def run_shell(self, body):
        result = subprocess.run(
            ['/bin/bash', '-c',
             'pretty() { echo "$1"; }; pass() { echo PASS; }; miss() { echo MISS; };\n' + body],
            env={**os.environ, 'HOME': str(self.home),
                 'PATH': '/usr/bin', 'REPO': str(REPO)},
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_t3_installation_contract(self):
        appimage = self.home / '.local/share/t3code/T3-Code.AppImage'
        launcher = self.home / '.local/share/applications/t3code.desktop'
        body = 'source "$REPO/lib/style.sh"; if t3code_installed; then echo PASS; else echo MISS; fi'
        self.assertEqual(self.run_shell(body).strip(), 'MISS')
        appimage.parent.mkdir(parents=True)
        appimage.touch(mode=0o755)
        self.assertEqual(self.run_shell(body).strip(), 'MISS')
        launcher.parent.mkdir(parents=True)
        launcher.touch()
        self.assertEqual(self.run_shell(body).strip(), 'PASS')
        appimage.chmod(0o644)
        self.assertEqual(self.run_shell(body).strip(), 'MISS')

    def test_layout_checks_all_sections(self):
        shell = self.home / '.config/omarchy/shell.json'
        shell.parent.mkdir(parents=True)
        layout = {'left': [{'id': 'omarchy.menu'}, {'id': 'omarchy.workspaces'}],
                  'centerBegin': [], 'center': [], 'centerEnd': [], 'right': [], 'tray': []}
        body = section(VERIFY, 'SHELL_JSON=', '\n' + DOCK_CHECK)
        shell.write_text(json.dumps({'bar': {'layout': layout}}))
        self.assertEqual(self.run_shell(body).strip(), 'PASS')
        layout['centerEnd'].append({'id': 'omarchy.workspaces'})
        shell.write_text(json.dumps({'bar': {'layout': layout}}))
        self.assertEqual(self.run_shell(body).strip(), 'MISS')

    def test_dock_must_be_off(self):
        body = section(VERIFY, DOCK_CHECK, '\n# Git checkout,')
        for visibility, expected in [('off', 'PASS'), ('hidden', 'MISS'), ('error', 'MISS')]:
            with self.subTest(visibility=visibility):
                stub = ('omarchy() { [[ "$*" == "dock visibility" ]] || return 2; '
                        f'[[ {visibility} != error ]] && echo {visibility}; }}\n')
                self.assertEqual(self.run_shell(stub + body).strip(), expected)


if __name__ == '__main__':
    unittest.main()
