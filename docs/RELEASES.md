# Official releases

The release workflow can build and publish a GitHub Release from a push to
`main`. Ordinary pushes and pull requests only run the check workflow; they do
not create release assets.

## Request a release

1. Set `PROJECT_VERSION` in `main/core/branding.py` to a new stable
   `major.minor.patch` version. Version numbers are never changed by the
   workflow.
2. Add a matching `## x.y.z` section with user-facing notes to
   `docs/CHANGELOG.md`. The section must contain at least one non-heading line.
3. Commit the version, changelog and release-ready code together. Put the exact
   marker `[release]` in the final commit message, then push that commit to
   `main`.

Example:

```text
Prepare Cortex 1.2.0 [release]
```

The workflow verifies the marker, checks that the push changed the changelog,
confirms the version is newer than the previous commit, and refuses to replace
an existing tag or release. If any check or build fails, it publishes nothing.

## Published assets

After the frontend build, cross-platform backend checks and bundle smoke checks
pass, the workflow creates tag `v<PROJECT_VERSION>` and attaches:

- `cortex-release.zip` and its SHA-256 file, including WebUI and core API
- `cortex-core.zip` and its SHA-256 file, containing the standalone API

The release body comes from the matching changelog section. The application's
existing updater discovers the full bundle from the latest stable GitHub
Release. A manually published stable Release is still supported; the workflow
validates its tag and changelog entry and attaches the same bundles.

Pre-releases and drafts are ignored. A release request without a version bump
is rejected, so normal fixes can continue without changing the version.
