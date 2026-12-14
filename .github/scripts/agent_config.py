#!/usr/bin/env python3
"""Deploy shared guidance, static assets and mutable Pi overlays. [D-AGENT-SKILLS] [D-PI-WEB]"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from agent_skills import REPO, atomic_json, atomic_write, install_lock, real_parents

OMARCHY_REPO = 'https://github.com/omacom/omarchy.git'
OMARCHY_SUBPATH = 'default/agents/pi'
SOL_SOURCE = 'git:github.com/NVlabs/SoL-Pi'
# Native npm hydration rewrites the lockfile, not extension source.
SOL_LOCK = ':(exclude)package-lock.json'

# Omarchy 4.6's shared rules file; each harness entry point links to it, the
# layout `omarchy agent instructions` creates. Antigravity's is ~/.gemini/AGENTS.md,
# not Omarchy's config/ path: T3 Code's agy profile mirrors only the top-level file.
CANONICAL = '.agents/AGENTS.md'
LINKS = ('.pi/agent/AGENTS.md', '.codex/AGENTS.md', '.claude/CLAUDE.md',
         '.config/opencode/AGENTS.md', '.gemini/AGENTS.md')
STATIC = {
    '.claude/statusline-command.sh': 'claude/.claude/statusline-command.sh',
    '.claude/output-styles/plain.md': 'claude/.claude/output-styles/plain.md',
}


def relink(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    link.unlink(missing_ok=True)
    link.symlink_to(target)


class PiConfig:
    """Converge owned deltas and packages, never credentials or sessions. [D-PI-WEB]"""

    def __init__(self, repo=REPO, home=None):
        self.repo = Path(repo)
        self.home = Path(home or Path.home()).resolve()
        self.agent = Path(os.environ.get('PI_CODING_AGENT_DIR') or self.home / '.pi/agent')
        self.settings = self.agent / 'settings.json'
        self.filters = self.repo / 'agents/harnesses/pi'
        self.files = {self.settings: 'settings', self.agent / 'sol-pi.json': 'sol-pi'}
        self.env = {**os.environ, 'HOME': str(self.home)}
        self.omarchy = Path(os.environ.get('OMARCHY_PATH') or '/usr/share/omarchy') / OMARCHY_SUBPATH
        self.link = self.agent / 'extensions/omarchy'
        self.checkout = self.home / '.local/share/dotfiles/omarchy'
        self.release = self.checkout / OMARCHY_SUBPATH

    def desired(self, value, delta):
        result = subprocess.run(
            ['jq', '-f', str(self.filters / f'{delta}.jq')],
            input=json.dumps(value), text=True, capture_output=True)
        if result.returncode:
            raise ValueError(f'Invalid Pi {delta} configuration: {result.stderr.strip()}')
        return json.loads(result.stdout)

    def plan(self):
        result = {}
        for path, delta in self.files.items():
            value = json.loads(path.read_text()) if path.exists() else {}
            if not isinstance(value, dict):
                raise ValueError(f'Invalid JSON object: {path}')
            if delta == 'settings':
                packages = value.get('packages')
                if packages is not None and (not isinstance(packages, list) or any(
                    not isinstance(p, str) and not (isinstance(p, dict) and isinstance(p.get('source'), str))
                    for p in packages
                )):
                    raise ValueError(f'Invalid packages schema: {path}')
            result[path] = self.desired(value, delta)
        if not self.omarchy.is_dir() and self.link.exists() and not self.link.is_symlink():
            raise ValueError(f'Pi extension folder of your own wins over Omarchy\'s: {self.link}')
        return result

    @property
    def sol_checkout(self):
        return self.agent / 'git/github.com/NVlabs/SoL-Pi'

    @staticmethod
    def clean_checkout(root, *exclude):
        if not (root / '.git').exists():
            return False
        status = subprocess.run(['git', '-C', str(root), 'status', '--porcelain',
                                 '--untracked-files=no', '--', '.', *exclude],
                                text=True, capture_output=True)
        return status.returncode == 0 and not status.stdout.strip()

    def sol_installed(self):
        return (self.sol_checkout / 'src/sol-pi/index.ts').is_file() and \
            self.clean_checkout(self.sol_checkout, SOL_LOCK)

    def omarchy_current(self):
        return self.release.is_dir() and self.clean_checkout(self.checkout) and \
            self.link.is_symlink() and self.link.resolve() == self.release

    def omarchy_package(self):
        """Use the system package or fetch the latest stable release. [D-PI-WEB]"""
        if self.omarchy.is_dir():
            # Preserve user-owned folders and any other valid local extension.
            if not self.link.exists() or (self.link.is_symlink() and
                    self.link.resolve() == self.release):
                relink(self.link, self.omarchy)
            return
        exists = (self.checkout / '.git').exists()
        if exists and not self.clean_checkout(self.checkout):
            raise ValueError(f'Local edits in Omarchy checkout: {self.checkout}')
        tags = subprocess.check_output(
            ['git', 'ls-remote', '--refs', '--tags', '--sort=-version:refname', OMARCHY_REPO, 'v*'],
            env=self.env, text=True, timeout=30)
        tag = next((ref for _, ref in (row.split() for row in tags.splitlines())
                    if re.fullmatch(r'refs/tags/v\d+\.\d+\.\d+', ref)), None)
        if tag is None:
            raise ValueError('No stable Omarchy release tag found')
        git = ['git', '-C', str(self.checkout)]
        if not exists:
            self.checkout.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['git', 'clone', '--depth', '1', '--filter=blob:none', '--no-checkout', '--sparse',
                            OMARCHY_REPO, str(self.checkout)], env=self.env, check=True)
            subprocess.run([*git, 'sparse-checkout', 'set', OMARCHY_SUBPATH], env=self.env, check=True)
        subprocess.run([*git, 'fetch', '--depth', '1', '--filter=blob:none', OMARCHY_REPO, tag],
                       env=self.env, check=True)
        subprocess.run([*git, 'checkout', '--detach', 'FETCH_HEAD'], env=self.env, check=True)
        if not self.omarchy_current():
            relink(self.link, self.release)

    def install(self):
        # Preflight all inputs before any command or write. [D-IDEMPOTENT]
        plan = self.plan()
        pi = os.environ.get('PI_BIN') or 'pi'
        for command in (pi, 'npm', 'git'):
            if not shutil.which(command):
                raise ValueError(f'Pi configuration requires {command} on PATH')
        old_settings = json.loads(self.settings.read_text()) if self.settings.exists() else {}
        sources = [p if isinstance(p, str) else p['source'] for p in old_settings.get('packages') or []]
        if self.sol_checkout.is_dir() and not self.clean_checkout(self.sol_checkout, SOL_LOCK):
            raise ValueError(f'Local edits in Sol-pi checkout: {self.sol_checkout}')
        for path, value in plan.items():
            if path.exists() and json.loads(path.read_text()) == value:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.touch(mode=0o600)
            path.write_text(json.dumps(value, indent=2) + '\n')
        command = ['update', '--extension'] if self.sol_installed() and SOL_SOURCE in sources else ['install']
        subprocess.run([pi, *command, SOL_SOURCE, '--no-approve'], env=self.env, check=True)
        self.omarchy_package()
        self.verify()

    def verify(self):
        # No Pi/npm invocation or provider traffic: inspect files only.
        for path, value in self.plan().items():
            if not path.is_file() or json.loads(path.read_text()) != value:
                raise ValueError(f'Missing/drifted Pi configuration: {path}')
        if not self.sol_installed():
            raise ValueError(f'Missing or modified Pi package: {SOL_SOURCE}')
        linked = self.link.is_dir() if self.omarchy.is_dir() else self.omarchy_current()
        if not linked:
            raise ValueError(f'Missing or stale Omarchy Pi package: {self.link}')
        print('Agent config: Pi packages, Omarchy web tools and settings verified')


class AgentConfig:
    def __init__(self, repo=REPO, home=None):
        self.repo = Path(repo)
        self.home = Path(home or Path.home()).resolve()
        self.harnesses = self.repo / 'agents/harnesses'
        self.source = self.repo / 'agents/instructions/AGENTS.md'
        self.state = self.home / '.local/state/dotfiles/agent-instructions.json'
        self.pi = PiConfig(self.repo, self.home)

    def plan(self):
        previous = {}
        if self.state.exists():
            previous = json.loads(self.state.read_text())
            if previous.get('version') != 1:
                raise ValueError('Unsupported instruction ownership manifest')
            previous = previous['files']
        content = self.source.read_bytes()
        desired = hashlib.sha256(content).hexdigest()
        # Any content this repo deployed before may be replaced, wherever it sits:
        # Omarchy moves the first harness copy it finds into the canonical path.
        owned = {desired, *previous.values()}
        canonical = self.home / CANONICAL
        real_parents(canonical, self.home)
        if canonical.is_symlink() or (canonical.exists() and not canonical.is_file()):
            raise ValueError(f'Expected a regular instruction file: {canonical}')
        existing = canonical.read_bytes() if canonical.exists() else None
        # Omarchy seeds a header-only comment when no rules exist yet.
        if existing is not None and hashlib.sha256(existing).hexdigest() not in owned \
                and not re.fullmatch(rb'\s*(<!--.*?-->)?\s*', existing, re.S):
            raise ValueError(f'Local edits/unmanaged instructions: {canonical}; save and resolve first')
        for relative in LINKS:
            dest = self.home / relative
            real_parents(dest, self.home)
            if dest.is_symlink():
                if dest.resolve() != canonical.resolve():
                    raise ValueError(f'Unmanaged instruction link: {dest}')
            elif dest.exists():
                if not dest.is_file():
                    raise ValueError(f'Expected a regular instruction file: {dest}')
                if hashlib.sha256(dest.read_bytes()).hexdigest() not in owned:
                    raise ValueError(f'Local edits/unmanaged instructions: {dest}; save and resolve first')
        return content, desired, previous

    def stow_command(self):
        return ['stow', '--dir', str(self.harnesses), '--target', str(self.home),
                '--no-folding', '-R', 'claude']

    def install(self):
        content, desired, _ = self.plan()
        self.pi.plan()
        for relative in STATIC:
            real_parents(self.home / relative, self.home)
        # A dry run surfaces all conflicts before guidance is deployed; capture it
        # so Stow's routine simulation notice only prints if the check fails.
        try:
            subprocess.run(self.stow_command() + ['--simulate'],
                           check=True, text=True, capture_output=True)
        except subprocess.CalledProcessError as error:
            detail = (error.stderr or error.stdout or '').strip()
            if detail:
                sys.stderr.write(detail + '\n')
            raise
        subprocess.run(self.stow_command(), check=True)
        canonical = self.home / CANONICAL
        if not canonical.exists() or canonical.read_bytes() != content:
            atomic_write(canonical, content, 0o644)
        atomic_json(self.state, {'version': 1, 'files': {CANONICAL: desired}})
        for relative in LINKS:
            dest = self.home / relative
            if not (dest.is_symlink() and dest.resolve() == canonical):
                relink(dest, canonical)
        self.pi.install()
        self.verify_assets()

    def verify(self):
        self.verify_assets()
        self.pi.verify()

    def verify_assets(self):
        content, desired, records = self.plan()
        canonical = self.home / CANONICAL
        if not canonical.is_file() or canonical.read_bytes() != content or records.get(CANONICAL) != desired:
            raise ValueError(f'Missing/stale shared instructions: {canonical}')
        for relative in LINKS:
            dest = self.home / relative
            if not dest.is_symlink() or dest.resolve() != canonical:
                raise ValueError(f'Missing/stale instruction link: {dest}')
        for relative, source in STATIC.items():
            dest = self.home / relative
            real_parents(dest, self.home)
            if not dest.is_symlink() or dest.resolve() != (self.harnesses / source).resolve():
                raise ValueError(f'Missing/stale Stow asset: {dest}')
        print('Agent config: shared instructions, harness links and per-file Stow assets verified')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'verify'))
    args = parser.parse_args()
    config = AgentConfig()
    try:
        if args.action == 'install':
            with install_lock(config.home):
                config.install()
        else:
            config.verify()
    except (KeyError, ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f'Agent config: {error}\n')


if __name__ == '__main__':
    main()
