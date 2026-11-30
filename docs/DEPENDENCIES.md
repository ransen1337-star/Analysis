# Python dependency packages

The **Python dependency packages** GitHub Actions workflow runs every Monday at 09:00 UTC and can also be started from **Actions → Python dependency packages → Run workflow**. Each run downloads the versions pinned in `main/requirements.lock`, verifies that the wheelhouse can install them offline, and publishes a 30-day artifact for each supported runner platform.

Download the artifact matching the target computer, extract it, then install into the intended virtual environment from the repository root:

```sh
python -m pip install --no-index --find-links /path/to/extracted-wheelhouse -r main/requirements.lock
```

The artifact names identify Linux x64/arm64, macOS Intel/Apple silicon, and Windows x64/arm64. Wheelhouses are Python 3.13 builds. The action packages Python distributions only; native system libraries such as Cairo and fonts still need the platform's normal package manager.

The weekly workflow refreshes the downloadable wheelhouses from the committed lock file. It does not silently upgrade or rewrite pinned dependencies. Review dependency version changes separately, update `main/requirements.lock`, and then run the workflow to build artifacts from the reviewed lock.
