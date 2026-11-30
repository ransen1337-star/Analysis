import unittest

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


if __name__ == "__main__":
    unittest.main()
