import unittest
import hashlib
import json
from pathlib import Path
import tempfile

from main.core.integrity import verify_release
from main.core.dependencies import dependency_changes, install_locked_dependencies, prepare_environment, requirement_versions, lock_digest
from unittest.mock import patch, Mock

from scripts.prepare_release import release_notes, version_from_source


class ReleasePreparationTests(unittest.TestCase):
    def test_extracts_version_and_matching_notes(self):
        version = version_from_source('PROJECT_VERSION = "2.4.1"')
        notes = release_notes(
            "## Unreleased\n\n## 2.4.1\n\n### Fixed\n\n- Corrected startup.\n\n## 2.4.0\n",
            version,
        )
        self.assertIn("Corrected startup", notes)
        self.assertNotIn("2.4.0", notes)

    def test_rejects_version_without_notes(self):
        with self.assertRaises(ValueError):
            release_notes("## 2.4.1\n\n### Fixed\n\n## 2.4.0\n", "2.4.1")

    def test_rejects_non_release_version_source(self):
        with self.assertRaises(ValueError):
            version_from_source('PROJECT_VERSION = "1.2"')


class FileIntegrityTests(unittest.TestCase):
    def test_detects_modified_missing_files_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            file = root / 'start.py'
            content = b'print("Cortex")\n'
            file.write_bytes(content)
            manifest = {'version': '1.2.0', 'required_files': ['start.py'],
                        'sha256': {'start.py': hashlib.sha256(content).hexdigest()}}
            (root / 'release.json').write_text(json.dumps(manifest))
            self.assertEqual(verify_release(root)['version'], '1.2.0')
            file.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'integrity check failed'):
                verify_release(root)
            file.unlink()
            with self.assertRaisesRegex(ValueError, 'integrity check failed'):
                verify_release(root)
            manifest.pop('sha256')
            (root / 'release.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'manifest is missing'):
                verify_release(root)
            self.assertEqual(verify_release(root, require_hashes=False)['version'], '1.2.0')


class DependencyBootstrapTests(unittest.TestCase):
    def test_uses_certifi_when_no_ca_override_is_configured(self):
        with patch('main.core.dependencies.subprocess.run') as run:
            run.return_value.returncode = 0
            install_locked_dependencies('/python', Path('/release/requirements.lock'), {})
            command = run.call_args.args[0]
            self.assertIn('--cert', command)
            self.assertEqual(command[-2], '-r')
            self.assertEqual(Path(command[-1]).name, 'requirements.lock')

    def test_preserves_explicit_custom_ca_and_reports_install_failure(self):
        with patch('main.core.dependencies.subprocess.run') as run:
            run.return_value.returncode = 1
            run.return_value.stderr = 'certificate verify failed'
            with self.assertRaisesRegex(RuntimeError, '所选依赖源'):
                install_locked_dependencies('/python', Path('/release/requirements.lock'), {'PIP_CERT':'/custom/ca.pem'})
            self.assertNotIn('--cert', run.call_args.args[0])


class ConditionalDependencyInstallTests(unittest.TestCase):
    def test_prefers_active_package_over_inherited_older_version(self):
        with tempfile.TemporaryDirectory() as directory:
            requirements = Path(directory) / 'requirements.lock'
            requirements.write_text('httpx==0.28.1\n', encoding='utf-8')
            packages = [Mock(metadata={'Name': 'httpx'}, version='0.28.1'),
                        Mock(metadata={'Name': 'httpx'}, version='0.27.0')]
            with patch('importlib.metadata.distributions', return_value=packages):
                self.assertEqual(dependency_changes(requirements)[0], [])

    def test_exact_lock_parsing_and_skips_install_when_every_version_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            requirements = Path(directory) / 'requirements.lock'
            requirements.write_text('FastAPI==0.141.1\nhttpx==0.28.1\n', encoding='utf-8')
            self.assertEqual(requirement_versions(requirements), {'fastapi':'0.141.1','httpx':'0.28.1'})
            self.assertEqual(len(lock_digest(requirements)), 64)
            with patch('main.core.dependencies.subprocess.run') as run:
                python = prepare_environment(Path(directory), requirements, {}, [], [])
                self.assertTrue(python)
                run.assert_not_called()

    def test_rejects_unpinned_dependencies(self):
        with tempfile.TemporaryDirectory() as directory:
            requirements = Path(directory) / 'requirements.lock'
            requirements.write_text('fastapi>=1.0\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'exact package versions'):
                requirement_versions(requirements)


if __name__ == "__main__":
    unittest.main()
