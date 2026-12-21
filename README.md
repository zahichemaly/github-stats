# github-stats

Generates the card on my [GitHub profile](https://github.com/zahichemaly): a short intro, my toolbox and live GitHub stats, styled like [zahichemaly.github.io](https://zahichemaly.github.io).

<a href="https://zahichemaly.github.io"><img src="generated/profile.svg" width="100%" alt="Profile card with intro, toolbox and GitHub stats"></a>

## How it works

- `.github/workflows/main.yml` runs daily, on every push to `master` and on demand (**Actions → Generate Stats Images → Run workflow**).
- `generate_images.py` reads the stats through the GitHub API and fills `templates/profile.svg` into `generated/profile.svg`. Only repositories I own are counted.
- `tools/build_template.py` builds `templates/profile.svg`: copy, layout and embedded fonts (Geist and Geist Mono, SIL Open Font License). CI never runs it.
- `generated/overview.svg` and `generated/languages.svg` are the original jstrieb cards, still generated for old links.

## Changing the card

1. Edit the copy at the top of `tools/build_template.py`.
2. Run it (Python 3.10 or newer):
   ```sh
   python -m pip install fonttools brotli uharfbuzz
   python tools/build_template.py
   ```
3. Commit `templates/profile.svg` and push. The push regenerates the card.

## Token

The workflow needs a personal access token in the `ACCESS_TOKEN` repository secret (**Settings → Secrets and variables → Actions**). Use a classic token with the `repo` and `read:user` scopes. If the token expires, the run fails with "ACCESS_TOKEN is probably expired or revoked" and the last good card stays up.

Optional secrets: `EXCLUDED` (comma-separated `owner/repo` names) and `EXCLUDED_LANGS` (comma-separated languages).

## Credit

Based on [jstrieb/github-stats](https://github.com/jstrieb/github-stats) by Jacob Strieb, licensed under the GNU GPL v3 (see `LICENSE`). Changes from upstream: the profile card and its template builder, the expired-token check, and an updated workflow.
