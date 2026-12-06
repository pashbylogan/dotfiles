"""Offline integration tests for agent configuration's Pi overlay. [D-PI-WEB] [D-IDEMPOTENT]"""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest

REPO = Path(__file__).resolve().parents[2]
SOL = "git:github.com/NVlabs/SoL-Pi@219568034fa54ed121ede80961655e33dfb9d0e3"
PIN = tomllib.loads((REPO / "agents/sources.toml").read_text())["pi"]["omarchy"]


class PiInstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.agent = self.home / ".pi/agent"
        self.bin = self.home / "bin"
        self.bin.mkdir()
        # An Omarchy host by default: Omarchy links its own Pi package.
        self.omarchy = self.home / "omarchy"
        (self.omarchy / "default/agents/pi").mkdir(parents=True)
        self.env = {
            k: v for k, v in os.environ.items()
            if k not in {"PI_CODING_AGENT_DIR", "PI_BIN", "XDG_CONFIG_HOME"}
        }
        self.env.update(HOME=str(self.home), PATH=f"{self.bin}:{os.environ['PATH']}",
                        PYTHONPATH=str(REPO / '.github/scripts'), OMARCHY_PATH=str(self.omarchy))
        self.log = self.home / "calls"
        self.mock("pi", r'''#!/bin/bash
set -eu
printf 'pi %s\n' "$*" >>"$HOME/calls"
[ ! -e "$HOME/fail-install" ] || exit 2
agent="${PI_CODING_AGENT_DIR:-$HOME/.pi/agent}"
if [ "$1" = remove ]; then
  jq --arg s "$2" '.packages |= map(select((if type == "string" then . else .source end) != $s))' "$agent/settings.json" >"$agent/removed"
  cat "$agent/removed" >"$agent/settings.json"
  rm "$agent/removed"
  name="${2#npm:}"
  rm -rf "$agent/npm/node_modules/${name%@*}"
  exit
fi
case "$2" in
  git:*)
    root="$agent/git/github.com/NVlabs/SoL-Pi"
    mkdir -p "$root/.git" "$root/src/sol-pi"
    touch "$root/src/sol-pi/index.ts"
    printf '%s\n' "${2##*@}" >"$root/.git/mock-head"
    ;;
  *) exit 3 ;;
esac
''')
        # Only synthetic checkouts are intercepted; real git stays available.
        self.mock("git", r'''#!/bin/bash
if [ "$1" = clone ]; then
  printf 'git clone\n' >>"$HOME/calls"
  mkdir -p "${@: -1}/.git"
  exit
fi
if [[ "$1" = -C && ( "$2" = */git/github.com/NVlabs/SoL-Pi || "$2" = */.local/share/dotfiles/omarchy ) ]]; then
  case "$3" in
    rev-parse) cat "$2/.git/mock-head" 2>/dev/null || exit 128 ;;
    status) [ ! -f "$2/.git/mock-dirty" ] || printf ' M src/file\n' ;;
    sparse-checkout) printf 'git sparse-checkout %s\n' "$5" >>"$HOME/calls" ;;
    fetch) printf 'git fetch %s\n' "${@: -1}" >>"$HOME/calls" ;;
    checkout)
      printf 'git checkout %s\n' "${@: -1}" >>"$HOME/calls"
      mkdir -p "$2/default/agents/pi"
      rm -f "$2/.git/mock-dirty"
      printf '%s\n' "${@: -1}" >"$2/.git/mock-head" ;;
    *) exit 2 ;;
  esac
else
  exec /usr/bin/git "$@"
fi
''')
        self.mock("npm", "#!/bin/bash\nexit 0\n")

    def mock(self, name, content):
        path = self.bin / name
        path.write_text(content)
        path.chmod(0o755)

    def run_helper(self, command="install", ok=True):
        result = subprocess.run(
            ["python3", "-B", "-c", f"from agent_config import PiConfig; PiConfig().{command}()"], env=self.env,
            text=True, capture_output=True,
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def write_json(self, name, value):
        path = self.agent / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
        return path

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def snapshot(self):
        return {
            str(p.relative_to(self.home)): (p.read_bytes(), p.stat().st_mode, p.stat().st_mtime_ns)
            for p in self.home.rglob("*") if p.is_file()
        }

    def test_fresh_and_idempotent(self):
        self.run_helper()
        settings = json.loads((self.agent / "settings.json").read_text())
        self.assertEqual(settings["packages"], [SOL])
        self.assertEqual(settings["defaultProvider"], "openai")
        sol = json.loads((self.agent / "sol-pi.json").read_text())
        for flag in ("actionFusion", "observationPack", "onlineContextCompact"):
            self.assertTrue(sol[flag])
        self.assertFalse(sol["evidencePreservingReducer"])
        for name in ("settings.json", "sol-pi.json"):
            self.assertEqual((self.agent / name).stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.calls(), [f"pi install {SOL}"])
        # Omarchy hosts link the packaged copy; no checkout is made.
        self.assertEqual((self.agent / "extensions/omarchy").readlink(), self.omarchy / "default/agents/pi")
        before = self.snapshot()
        self.run_helper()
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.agent / "auth.json").exists())

    def test_missing_wrong_and_dirty_sol_are_repaired(self):
        self.run_helper()
        (self.agent / "git/github.com/NVlabs/SoL-Pi/src/sol-pi/index.ts").unlink()
        self.run_helper()
        head = self.agent / "git/github.com/NVlabs/SoL-Pi/.git/mock-head"
        head.write_text("wrong")
        self.run_helper()
        self.assertEqual(self.calls(), [f"pi install {SOL}"] * 3)
        (head.parent / "mock-dirty").touch()
        self.run_helper("verify", ok=False)

    def test_unrelated_state_and_modes_preserved(self):
        other = {"source": "npm:other-extension", "skills": []}
        settings = self.write_json("settings.json", {
            "deviceId": "local", "theme": "light", "extensions": ["extensions/mine.ts"],
            "packages": [other, "npm:pi-web-access-extra"]})
        settings.chmod(0o640)
        auth = self.write_json("auth.json", {"openai": {"secret": "fixture"}})
        before = auth.read_bytes(), auth.stat().st_mtime_ns
        self.run_helper()
        data = json.loads(settings.read_text())
        self.assertEqual(data["packages"], [other, "npm:pi-web-access-extra", SOL])
        self.assertEqual(data["deviceId"], "local")
        self.assertEqual(data["theme"], "light")
        self.assertEqual(data["extensions"], ["extensions/mine.ts"])
        self.assertEqual(settings.stat().st_mode & 0o777, 0o640)
        self.assertEqual(before, (auth.read_bytes(), auth.stat().st_mtime_ns))

    def test_privacy_profile_disables_log_reducer(self):
        self.write_json("sol-pi.json", {"version": 1, "evidencePreservingReducer": True})
        self.run_helper()
        sol = json.loads((self.agent / "sol-pi.json").read_text())
        self.assertFalse(sol["evidencePreservingReducer"])
        self.run_helper("verify")

    def test_custom_agent_directory_and_launcher(self):
        self.agent = self.home / "custom-agent"
        self.env["PI_CODING_AGENT_DIR"] = str(self.agent)
        launcher = self.bin / "custom-pi"
        (self.bin / "pi").rename(launcher)
        self.env["PI_BIN"] = str(launcher)
        self.run_helper()
        self.run_helper("verify")
        self.assertTrue((self.agent / "settings.json").exists())
        self.assertFalse((self.home / ".pi").exists())

    def test_invalid_configs_fail_before_mutation(self):
        cases = [("settings.json", "{invalid"), ("settings.json", "[]"),
                 ("settings.json", '{"packages":{}}'),
                 ("sol-pi.json", '{"actionFusion":"yes"}'),
                 ("sol-pi.json", '{"unknown":true}')]
        for name, content in cases:
            with self.subTest(name=name, content=content):
                path = self.agent / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
                before = self.snapshot()
                self.run_helper(ok=False)
                self.assertEqual(before, self.snapshot())
                path.unlink()
        self.assertEqual(self.calls(), [])

    def test_install_failure_then_recovery(self):
        (self.home / "fail-install").touch()
        result = self.run_helper(ok=False)
        self.assertIn("CalledProcessError", result.stderr)
        self.assertEqual(self.calls(), [f"pi install {SOL}"])
        (self.home / "fail-install").unlink()
        self.run_helper()
        self.run_helper("verify")

    def test_verify_is_offline_read_only_and_reports_drift(self):
        self.run_helper()
        for name in ("pi", "npm"):
            self.mock(name, '#!/bin/bash\nprintf "unexpected network tool\\n" >>"$HOME/calls"\nexit 99\n')
        before = self.snapshot()
        self.run_helper("verify")
        self.assertEqual(before, self.snapshot())
        for name in ("settings.json", "sol-pi.json"):
            path = self.agent / name
            original = path.read_bytes()
            path.write_text("{}")
            before = self.snapshot()
            self.run_helper("verify", ok=False)
            self.assertEqual(before, self.snapshot())
            path.write_bytes(original)

    def test_legacy_packages_are_removed_through_pi(self):
        self.write_json("settings.json", {"packages": ["npm:sol-pi@1.1.0", "npm:pi-web-access@0.44.0", "npm:other"]})
        legacy = self.write_json("npm/node_modules/pi-web-access/package.json", {"name": "pi-web-access"})
        self.run_helper()
        self.assertEqual(self.calls(), ["pi remove npm:sol-pi@1.1.0", "pi remove npm:pi-web-access@0.44.0",
                                        f"pi install {SOL}"])
        self.assertFalse(legacy.exists())
        self.assertEqual(json.loads((self.agent / "settings.json").read_text())["packages"], ["npm:other", SOL])
        self.run_helper("verify")
        before = self.snapshot()
        self.run_helper()
        self.assertEqual(before, self.snapshot())

    def test_host_without_omarchy_links_pinned_omarchy_package(self):
        self.env["OMARCHY_PATH"] = str(self.home / "absent")
        checkout = self.home / ".local/share/dotfiles/omarchy"
        link = self.agent / "extensions/omarchy"
        self.run_helper()
        self.assertEqual(self.calls(), [f"pi install {SOL}", "git clone",
                                        f"git sparse-checkout {PIN['subpath']}",
                                        f"git fetch {PIN['commit']}", f"git checkout {PIN['commit']}"])
        self.assertEqual(link.readlink(), checkout / PIN["subpath"])
        self.run_helper("verify")
        before = self.snapshot()
        self.run_helper()
        self.assertEqual(before, self.snapshot())
        # Local edits or a moved checkout fail verification and are reset by install.
        (checkout / ".git/mock-dirty").touch()
        self.run_helper("verify", ok=False)
        count = len(self.calls())
        self.run_helper()
        self.assertEqual(self.calls()[count:], [f"git fetch {PIN['commit']}", f"git checkout {PIN['commit']}"])
        self.run_helper("verify")

    def test_own_omarchy_extension_folder_wins(self):
        self.env["OMARCHY_PATH"] = str(self.home / "absent")
        own = self.agent / "extensions/omarchy"
        own.mkdir(parents=True)
        result = self.run_helper(ok=False)
        self.assertIn("of your own", result.stderr)
        self.assertEqual(self.calls(), [])
        # Omarchy hosts keep it too, and restore only a missing or dangling link.
        self.env["OMARCHY_PATH"] = str(self.omarchy)
        self.run_helper()
        self.assertFalse(own.is_symlink())
        own.rmdir()
        own.symlink_to(self.home / "gone")
        self.run_helper("verify", ok=False)
        self.run_helper()
        self.assertEqual(own.readlink(), self.omarchy / "default/agents/pi")


if __name__ == "__main__":
    unittest.main()
