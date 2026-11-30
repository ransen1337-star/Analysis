# Python dependency packages

The **Python dependency packages** GitHub Actions workflow runs every Monday at 09:00 UTC and can also be started manually from **Actions → Python dependency packages → Run workflow**. It creates verified offline wheel packages for Linux x64/arm64, macOS Intel/Apple silicon and Windows x64/arm64, for Python 3.12 and 3.13. Each package is published under a GitHub prerelease keyed to the SHA-256 of `main/requirements.lock`; unchanged locks reuse the same package release.

For a local offline install, download the `cortex-dependencies-*.zip` asset matching the computer and Python version from the dependency prerelease. Verify its SHA-256 against the matching `.sha256` asset, then extract it into a `dependency-wheelhouse` directory. Activate the target virtual environment and run from the repository root:

```sh
python -m pip install --no-index --find-links /path/to/dependency-wheelhouse -r main/requirements.lock
```

You can also download the matching Actions artifact: extract the artifact first, then extract its dependency ZIP into the wheelhouse directory.

The artifact contains Python packages only. Native system libraries such as Cairo and fonts still need the platform's normal package manager.

The automatic updater also offers **GitHub dependency packages** or a **pip source**. It compares exact locked versions against the active Python environment first. If everything matches, it skips virtual environment creation and package installation. If packages are new or their versions changed, it installs only those packages. GitHub packages are accepted only when their platform, Python version, dependency-lock hash, archive hash and individual wheel hashes match; otherwise the update stops before activation. The pip source can be set to a trusted HTTPS package-index URL.

Changed packages are installed into a new isolated environment that reuses unchanged packages from the previous environment. Keep previous release environments while they are referenced by the active release or restore points. The lock includes transitive dependencies; installation never upgrades packages outside that lock.

Weekly runs refresh packages for the committed lock; they do not silently upgrade or rewrite pinned versions. Review lockfile changes separately, then run the action to publish matching wheels. The workflow is available in the repository Actions tab after its branch is merged into the default branch.
