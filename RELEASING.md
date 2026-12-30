# Boost GX6 — releasing a new version

Created by GeniusX6 (Adhip Pandey). Free and unlimited.

Display name is **Boost GX6** (formerly GX6 Turbo, renamed in
v1.3.0 — same app). Release titles say Boost GX6. The repository
(`Geniusx6techtips/gx6-turbo`), the `gx6-turbo` command, the package
name and the installer asset filenames below are **fixed identifiers
and must not be renamed** — the updater and installed copies depend
on them.

This is the exact, repeatable release process. Since v1.2.0 the
built-in updater reads GitHub Releases
(`https://api.github.com/repos/Geniusx6techtips/gx6-turbo/releases/latest`),
so the tag and asset names below are not decoration — get them
exactly right or installed copies will not see (or will not pick)
the update.

Replace `X.Y.Z` with the new version (e.g. `1.3.0`) in every step.
Tags are `vX.Y.Z` (e.g. `v1.2.0`, matching `v1.1.0`).

## 1. Bump the version everywhere

The version must match in all of these:

- `gx6_turbo.py`: `VERSION = "X.Y.Z"` (this is what the updater
  compares against the release tag)
- `packaging/build-deb.sh` and `packaging/build-exe.sh`: default
  version in the `VERSION="${1:-${VERSION:-X.Y.Z}}"` line
- `packaging/installer.c`: `#define GX6_VERSION "X.Y.Z"` fallback
- `packaging/installer.nsi`: `OutFile`, `VIProductVersion`
  (`X.Y.Z.0`), `FileVersion`, `DisplayVersion`
- `README.md`: version badge and the download links in
  "Download installers" / "Updating"

Quick check nothing was missed (old version should only remain in
`CHANGELOG.md` history and old `RELEASE-v*.md` files):

```bash
grep -rn "<old-version>" gx6_turbo.py packaging/ install.sh install.ps1 README.md
```

## 2. Changelog + release notes

- Add a `## vX.Y.Z — <date>` entry at the top of `CHANGELOG.md`,
  newest first, plain language first. `gx6-turbo changelog` shows
  this file, so write it for users.
- Write `RELEASE-vX.Y.md` (copy the previous one as the template).
  Its contents become the GitHub release-notes body — and the
  updater shows a summary of that body in the update prompt, so
  start it with a short plain summary of what changed, then detail.
  State honest limits (unsigned `.exe`, untested platforms) in both.

## 3. Test

```bash
python3 -m unittest test_gx6_turbo -v   # all tests must pass
python3 gx6_turbo.py --version          # prints X.Y.Z
python3 gx6_turbo.py changelog | head   # shows the new entry
GX6_TURBO_NO_UPDATE_CHECK=1 python3 gx6_turbo.py explain
```

## 4. Build the installers

```bash
packaging/build-deb.sh X.Y.Z   # -> dist/gx6-turbo_X.Y.Z_all.deb
packaging/build-exe.sh X.Y.Z   # -> dist/gx6-turbo-X.Y.Z-setup.exe
```

- The `.deb` needs `dpkg-deb` (any Debian/Ubuntu). Verify it:
  `dpkg-deb --info dist/gx6-turbo_X.Y.Z_all.deb` shows
  `Version: X.Y.Z`, and extract-test it before release:
  `dpkg-deb -x dist/gx6-turbo_X.Y.Z_all.deb /tmp/gx6-test &&
  python3 /tmp/gx6-test/usr/share/gx6-turbo/gx6_turbo.py --version`.
- The `.exe` cross-compiles `packaging/installer.c` (payload
  embedded: `gx6_turbo.py`, `README.md`, `CHANGELOG.md`, `LICENSE`)
  with `zig cc`, `x86_64-w64-mingw32-gcc`, or `i686-w64-mingw32-gcc`
  — whichever is installed. On Windows, `makensis
  packaging\installer.nsi` builds an equivalent installer instead.
  If no cross-compiler is available, **do not ship a stale `.exe`
  from a previous version**: publish the `.deb` + source, say
  plainly in the release notes that the Windows installer for this
  version is pending, and attach it to the same release once built.
  The `.exe` is not code-signed; say so in the release notes
  (SmartScreen may warn) and label Windows untested until it has
  actually been run on a real Windows machine.
- Asset names are fixed — the updater picks by name (display name
  Boost GX6 does not change them):
  `gx6-turbo_X.Y.Z_all.deb` (Linux) and
  `gx6-turbo-X.Y.Z-setup.exe` (Windows). Do not rename them.

## 5. Checksums

`SHA256SUMS.txt` ships with the release and covers exactly the
installer assets attached to it (filenames only, no paths):

```bash
cd dist
sha256sum gx6-turbo_X.Y.Z_all.deb gx6-turbo-X.Y.Z-setup.exe > SHA256SUMS.txt
cat SHA256SUMS.txt
```

(If only the `.deb` is ready, checksum only what you attach, and
regenerate the file when the `.exe` is added.)

## 6. Push the source

Push the source changes (version bump, changelog, release notes,
code, packaging, docs) to `main` on
`Geniusx6techtips/gx6-turbo` before creating the release, so the
tag points at the released code. Check first that nothing secret
or private is in the push — no tokens, no personal paths, no
`dist/` binaries in the source push (installers go on the release,
step 7). Credit is GeniusX6 (Adhip Pandey) only.

## 7. Create the GitHub release

- Tag: `vX.Y.Z` (the updater parses the version from the tag)
- Title: `Boost GX6 vX.Y.Z — Linux + Windows`
- Notes: the contents of `RELEASE-vX.Y.md`
- Attach exactly: `gx6-turbo_X.Y.Z_all.deb`,
  `gx6-turbo-X.Y.Z-setup.exe`, `SHA256SUMS.txt`
  (or the subset that is actually built — never a stale binary)

With the GitHub CLI:

```bash
gh release create vX.Y.Z \
  dist/gx6-turbo_X.Y.Z_all.deb \
  dist/gx6-turbo-X.Y.Z-setup.exe \
  dist/SHA256SUMS.txt \
  --title "Boost GX6 vX.Y.Z — Linux + Windows" \
  --notes-file RELEASE-vX.Y.md
```

(Or the GitHub web UI: Releases → Draft a new release → tag
`vX.Y.Z` → attach the same files → Publish.)

## 8. Verify what users and the updater will see

```bash
curl -s https://api.github.com/repos/Geniusx6techtips/gx6-turbo/releases/latest \
  | grep -E '"tag_name"|"name": "gx6-turbo|"browser_download_url"'
```

- `tag_name` is `vX.Y.Z`.
- Assets include the `.deb`, `.exe` and `SHA256SUMS.txt` with
  `browser_download_url`s under `releases/download/vX.Y.Z/`.

Then download the published assets the way a user would and verify:

```bash
curl -LO https://github.com/Geniusx6techtips/gx6-turbo/releases/download/vX.Y.Z/gx6-turbo_X.Y.Z_all.deb
curl -LO https://github.com/Geniusx6techtips/gx6-turbo/releases/download/vX.Y.Z/SHA256SUMS.txt
sha256sum -c SHA256SUMS.txt --ignore-missing
# gx6-turbo_X.Y.Z_all.deb: OK
```

Finally, from a machine with the previous version installed:

```bash
gx6-turbo check-update   # should offer vX.Y.Z with the notes summary
```

Done. The download page users are sent to is always:
https://github.com/Geniusx6techtips/gx6-turbo/releases/latest
