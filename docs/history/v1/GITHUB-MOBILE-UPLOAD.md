> **Historical document (V1.0.0).** Written before the project was renamed to Caliper. Old names and install instructions are preserved here as a record and are not current.

# Uploading Caliper to GitHub from an Android phone

The ZIP is a **transport package**, not a Git repository. GitHub does not turn a ZIP into a repository automatically. You must extract it and put the extracted files into a repository you create.

**Important:** GitHub's mobile and browser upload screens may not accept a whole folder tree in one step, because Android's file picker selects files, not folders. This guide gives the most reliable method first (Option A) and a browser-only fallback (Option B). These steps were written from GitHub's and Termux's documented behavior and **have not been tested on an Android device** by the package author.

## 1. Download and check the ZIP

1. Download `performance-engineer-v1.0.0.zip` (and `performance-engineer-v1.0.0.zip.sha256.txt` if you want to verify it).
2. Optional check: the `.sha256.txt` file contains the expected SHA-256. Termux (see Option A) can verify it with `sha256sum -c performance-engineer-v1.0.0.zip.sha256.txt` when both files are in the same folder.

## 2. Create the GitHub repository

1. Open https://github.com in your phone browser (or the GitHub app) and sign in.
2. Create a **new repository** (public or private). Any name works, for example `caliper`.
3. For the easiest start, leave "Add a README" **unchecked**, so the repository is empty.

## 3. Extract the ZIP

1. Open your Files app (Files by Google, Samsung My Files, or an archive manager such as ZArchiver).
2. Tap the ZIP and choose **Extract**.
3. You should now have one folder named `performance-engineer` containing `README.md`, `SKILL.md`, `LICENSE`, and the folders `core`, `profiling`, `languages`, `benchmarks`, `patterns`, `adapters`, `templates`, `examples`, `tests`, and `assets`.

## Option A (recommended): Termux and Git, one command push

Termux is a terminal app for Android. Install it from F-Droid or the project's GitHub releases (the Google Play build is reported to be outdated; check the Termux documentation).

```
termux-setup-storage
pkg update
pkg install git unzip
cd ~
unzip ~/storage/downloads/performance-engineer-v1.0.0.zip
cd performance-engineer
git init -b main
git config user.name "Your Name"
git config user.email "you@example.com"
git add .
git commit -m "Caliper: Performance Engineer v1.0.0"
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPO.git
git push -u origin main
```

Notes:

- GitHub does not accept your account password for Git over HTTPS. When asked for a password, use a **personal access token** (GitHub: Settings, Developer settings, Personal access tokens; a fine-grained token limited to this repository with read and write access to contents is enough). Alternatively, set up an SSH key or use the GitHub CLI (`pkg install gh`, then `gh auth login`).
- Never paste your token into chat or commit it to the repository.
- If you want to keep your email private, GitHub offers a "noreply" address in your email settings; use it for `user.email`.
- If the ZIP is not in `Downloads`, adjust the path after `unzip`.

## Option B: browser only (works without Termux, but takes more taps)

In your repository's page in the browser (use "Desktop site" mode if buttons are missing):

1. **Root files:** tap **Add file, Upload files**, select the root files from the extracted folder (`README.md`, `SKILL.md`, `LICENSE`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SOURCES-AND-INTEGRATION.md`), then **Commit changes**.
2. **Each folder** (`core`, `profiling`, `languages`, `benchmarks`, `patterns`, `adapters`, `templates`, `examples`, `tests`, `assets`):
   1. Tap **Add file, Create new file**. In the file name box type the folder name, a slash, and the name of one file from that folder, for example `core/operating-principles.md`. Typing the slash creates the folder.
   2. Open that file from the extracted folder in a text viewer, copy its content, paste it into the editor, and commit.
   3. Open the new folder in GitHub, tap **Add file, Upload files**, multi-select the **remaining** files of that folder in the Android file picker, and commit.
   4. For `assets`, create a temporary file named `assets/.gitkeep` first, then upload `caliper.jpeg` into `assets` and (optionally) delete `.gitkeep`.
3. Repeat for every folder. File counts are small (largest folders have nine files).

If your phone's picker cannot multi-select, upload files one at a time.

## Option C: borrow a computer

If you can use any laptop or Chromebook for two minutes, the GitHub web upload page on desktop accepts dragging the whole extracted folder onto the page. Then commit. This is the fastest way if available.

## 4. Verify

1. Open your repository's main page. **`README.md` must appear at the repository root**, rendered below the file list, with the caliper logo at the top.
2. Confirm `SKILL.md` is at the root next to `README.md`, and the folders `core`, `profiling`, `languages`, `benchmarks`, `patterns`, `adapters`, `templates`, `examples`, `tests`, and `assets` are present.
3. Open `assets/caliper.jpeg` to confirm the image uploaded (if the logo is missing in the README, the image is missing or misplaced).
4. Open a few Markdown links (for example from `SKILL.md` to `core/risk-classification.md`) to confirm relative links work.

## 5. Install into your coding agent

The installed folder must be named `performance-engineer` even if your repository is named `caliper`:

```
git clone https://github.com/YOUR-USERNAME/YOUR-REPO.git <skills-location>/performance-engineer
```

Skills locations differ per agent; see `adapters/` in the repository (`claude-code.md`, `opencode.md`, `codex.md`, `gemini-cli.md`, `portable-agents.md`). To run the static check after cloning: `python3 -B tests/validate_package.py`.

## Troubleshooting

- **"remote: Support for password authentication was removed"**: use a personal access token or SSH, as above.
- **Upload screen shows only some files**: browsers limit what the picker allows; upload in smaller groups.
- **README images not showing**: confirm `assets/caliper.jpeg` exists with that exact name (lowercase).
- **Folder is nested twice (`performance-engineer/performance-engineer`)**: you uploaded the wrapper folder as a subfolder; the repository root should contain `README.md` directly. Move the files up or re-create the repository.
