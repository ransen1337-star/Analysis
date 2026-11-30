import unittest
import hashlib
import json
from pathlib import Path
import tempfile

from main.core.integrity import verify_release
from main.core.dependencies import install_locked_dependencies
from unittest.mock import patch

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
            with self.assertRaisesRegex(RuntimeError, 'TLS certificates'):
                install_locked_dependencies('/python', Path('/release/requirements.lock'), {'PIP_CERT':'/custom/ca.pem'})
            self.assertNotIn('--cert', run.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
