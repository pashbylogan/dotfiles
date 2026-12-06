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
import tempfile

from agent_skills import REPO, atomic_json, install_lock, real_parents
from agent_sources import validate_sources

# Omarchy 4.6's shared rules file; each harness entry point links to it, the
# layout `omarchy agent instructions` creates, so that command finds nothing to do.
CANONICAL = '.agents/AGENTS.md'
LINKS = ('.pi/agent/AGENTS.md', '.codex/AGENTS.md',
         '.claude/CLAUDE.md', '.config/opencode/AGENTS.md')
STATIC = {
    '.claude/statusline-command.sh': 'claude/.claude/statusline-command.sh',
}
# Retired with pi-web-access; only this repo's own (now dangling) link is removed.
RETIRED_LINKS = {
    '.pi/agent/extensions/pi-web-access-pdf-compat.ts':
        'pi/.pi/agent/extensions/pi-web-access-pdf-compat.ts',
}
LEGACY_PACKAGES = re.compile(r'^npm:(sol-pi|pi-web-access)(@|$)')


def source_of(package):
    return package if isinstance(package, str) else package['source']


class PiConfig:
    """Converge owned deltas/pins, never credentials or sessions. [D-PI-WEB]"""

    def __init__(self, repo=REPO, home=None):
        self.repo = Path(repo)
        self.home = Path(home or Path.home()).resolve()
        self.agent = Path(os.environ.get('PI_CODING_AGENT_DIR') or self.home / '.pi/agent')
        self.settings = self.agent / 'settings.json'
        self.filters = self.repo / 'agents/harnesses/pi'
        self.files = {self.settings: 'settings', self.agent / 'sol-pi.json': 'sol-pi'}
        self.env = {**os.environ, 'HOME': str(self.home)}
        # Omarchy hosts link their own Pi package; elsewhere use its pinned source.
        self.omarchy = Path(os.environ.get('OMARCHY_PATH') or '/usr/share/omarchy') / 'default/agents/pi'
        self.link = self.agent / 'extensions/omarchy'
        self.checkout = self.home / '.local/share/dotfiles/omarchy'

    def pin(self):
        return dict(validate_sources(self.repo))['pi/omarchy']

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

    def sources(self):
        return self.desired({}, 'settings')['packages']

    def installed(self, source):
        if source.startswith('git:github.com/NVlabs/SoL-Pi@'):
            root = self.agent / 'git/github.com/NVlabs/SoL-Pi'
            return (root / 'src/sol-pi/index.ts').is_file() and \
                self.git_at(root, source.rsplit('@', 1)[1], ':(exclude)package-lock.json')
        raise ValueError(f'Unsupported owned Pi source: {source}')

    @staticmethod
    def git_at(root, commit, *exclude):
        if not (root / '.git').exists():
            return False
        head = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'],
                              text=True, capture_output=True)
        if head.returncode or head.stdout.strip() != commit:
            return False
        # Native npm hydration rewrites Sol-pi's lock; tracked source edits still fail.
        status = subprocess.run(['git', '-C', str(root), 'status', '--porcelain',
                                 '--untracked-files=no', '--', '.', *exclude],
                                text=True, capture_output=True)
        return status.returncode == 0 and not status.stdout.strip()

    def omarchy_current(self, pin):
        target = (self.checkout / pin['subpath']).resolve()
        return self.git_at(self.checkout, pin['commit']) and \
            self.link.is_symlink() and self.link.resolve() == target

    def omarchy_package(self):
        """Link Omarchy's Pi package, from a pinned checkout without Omarchy. [D-PI-WEB]"""
        if self.omarchy.is_dir():
            # Omarchy links it only in migrations; restore a missing or dangling
            # link, never a folder of the user's own.
            if not self.link.exists():
                self.link.parent.mkdir(parents=True, exist_ok=True)
                self.link.unlink(missing_ok=True)
                self.link.symlink_to(self.omarchy)
            return
        pin = self.pin()
        if self.omarchy_current(pin):
            return
        if not self.git_at(self.checkout, pin['commit']):
            if not (self.checkout / '.git').exists():
                self.checkout.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(['git', 'clone', '--depth', '1', '--filter=blob:none', '--no-checkout', '--sparse',
                                pin['repository'], str(self.checkout)], env=self.env, check=True)
                subprocess.run(['git', '-C', str(self.checkout), 'sparse-checkout', 'set', pin['subpath']],
                               env=self.env, check=True)
            subprocess.run(['git', '-C', str(self.checkout), 'fetch', '--depth', '1', '--filter=blob:none', 'origin',
                            pin['commit']], env=self.env, check=True)
            subprocess.run(['git', '-C', str(self.checkout), 'checkout', '--force', '--detach',
                            pin['commit']], env=self.env, check=True)
        self.link.parent.mkdir(parents=True, exist_ok=True)
        self.link.unlink(missing_ok=True)
        self.link.symlink_to(self.checkout / pin['subpath'])

    def install(self):
        # Preflight all inputs before any command or write. [D-IDEMPOTENT]
        plan = self.plan()
        pi = os.environ.get('PI_BIN') or 'pi'
        for command in (pi, 'npm', 'git'):
            if not shutil.which(command):
                raise ValueError(f'Pi configuration requires {command} on PATH')
        if self.settings.exists():
            packages = json.loads(self.settings.read_text()).get('packages') or []
            legacy = [s for s in map(source_of, packages) if LEGACY_PACKAGES.match(s)]
            for source in legacy:
                subprocess.run([pi, 'remove', source], env=self.env, check=True)
            if legacy:
                plan = self.plan()
        for path, value in plan.items():
            if path.exists() and json.loads(path.read_text()) == value:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.touch(mode=0o600)
            path.write_text(json.dumps(value, indent=2) + '\n')
        for source in self.sources():
            if not self.installed(source):
                subprocess.run([pi, 'install', source], env=self.env, check=True)
                if not self.installed(source):
                    raise ValueError(f'Pi did not install the requested package: {source}')
        self.omarchy_package()
        self.verify()

    def verify(self):
        # No Pi/npm invocation or provider traffic: inspect files only.
        for path, value in self.plan().items():
            if not path.is_file() or json.loads(path.read_text()) != value:
                raise ValueError(f'Missing/drifted Pi configuration: {path}')
        for source in self.sources():
            if not self.installed(source):
                raise ValueError(f'Missing or wrong Pi package: {source}')
        linked = self.link.is_dir() if self.omarchy.is_dir() else self.omarchy_current(self.pin())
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
        # Migrate only exact links from the former top-level Stow packages.
        legacy = []
        for relative, source in STATIC.items():
            dest = self.home / relative
            if dest.is_symlink() and dest.resolve() == (self.repo / source).resolve():
                legacy.append((dest, dest.readlink()))
        try:
            for dest, _ in legacy:
                dest.unlink()
            # A dry run surfaces all other conflicts before guidance is deployed.
            subprocess.run(self.stow_command() + ['--simulate'], check=True)
            subprocess.run(self.stow_command(), check=True)
        except BaseException:
            for dest, target in legacy:
                if not dest.exists() and not dest.is_symlink():
                    dest.symlink_to(target)
            raise
        canonical = self.home / CANONICAL
        canonical.parent.mkdir(parents=True, exist_ok=True)
        if not canonical.exists() or canonical.read_bytes() != content:
            with tempfile.NamedTemporaryFile(dir=canonical.parent, delete=False) as stream:
                tmp = Path(stream.name)
                stream.write(content)
            try:
                tmp.chmod(0o644)
                tmp.replace(canonical)
            finally:
                tmp.unlink(missing_ok=True)
        atomic_json(self.state, {'version': 1, 'files': {CANONICAL: desired}})
        for relative in LINKS:
            dest = self.home / relative
            if dest.is_symlink() and dest.resolve() == canonical:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.unlink(missing_ok=True)
            dest.symlink_to(canonical)
        for relative, source in RETIRED_LINKS.items():
            dest = self.home / relative
            if dest.is_symlink() and dest.resolve() == (self.harnesses / source).resolve():
                dest.unlink()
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
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Agent config: {error}\n')


if __name__ == '__main__':
    main()
