#!/usr/bin/python3

import asyncio
import datetime
import html
import os
import re

import aiohttp

from github_stats import Stats

# Language colours from zahichemaly.github.io (assets/js/data.js), so the card
# matches the site. Anything else uses GitHub's colour.
SITE_LANG_COLORS = {
    "C#": "#3fb950",
    "Kotlin": "#a97bff",
    "Python": "#3572a5",
    "Java": "#b07219",
    "TypeScript": "#3178c6",
    "PHP": "#7a86b8",
    "Ruby": "#cc342d",
    "HTML": "#e34c26",
    "JavaScript": "#f1e05a",
    "Shell": "#89e051",
    "PowerShell": "#5391fe",
}
OTHER_COLOR = "#4a4a55"
TOP_LANGS = 6


################################################################################
# Helper Functions
################################################################################

def generate_output_folder() -> None:
    """
    Create the output folder if it does not already exist
    """
    if not os.path.isdir("generated"):
        os.mkdir("generated")


################################################################################
# Individual Image Generation Functions
################################################################################

async def generate_overview(s: Stats) -> None:
    """
    Generate an SVG badge with summary statistics
    :param s: Represents user's GitHub statistics
    """
    with open("templates/overview.svg", "r") as f:
        output = f.read()

    output = re.sub("{{ name }}", await s.name, output)
    output = re.sub("{{ stars }}", f"{await s.stargazers:,}", output)
    output = re.sub("{{ forks }}", f"{await s.forks:,}", output)
    output = re.sub("{{ contributions }}", f"{await s.total_contributions:,}",
                    output)
    changed = (await s.lines_changed)[0] + (await s.lines_changed)[1]
    output = re.sub("{{ lines_changed }}", f"{changed:,}", output)
    output = re.sub("{{ views }}", f"{await s.views:,}", output)
    output = re.sub("{{ repos }}", f"{len(await s.repos):,}", output)

    generate_output_folder()
    with open("generated/overview.svg", "w") as f:
        f.write(output)


async def generate_languages(s: Stats) -> None:
    """
    Generate an SVG badge with summary languages used
    :param s: Represents user's GitHub statistics
    """
    with open("templates/languages.svg", "r") as f:
        output = f.read()

    progress = ""
    lang_list = ""
    sorted_languages = sorted((await s.languages).items(), reverse=True,
                              key=lambda t: t[1].get("size"))
    delay_between = 150
    for i, (lang, data) in enumerate(sorted_languages):
        color = data.get("color")
        color = color if color is not None else "#000000"
        progress += (f'<span style="background-color: {color};'
                     f'width: {data.get("prop", 0):0.3f}%;" '
                     f'class="progress-item"></span>')
        lang_list += f"""
<li style="animation-delay: {i * delay_between}ms;">
<svg xmlns="http://www.w3.org/2000/svg" class="octicon" style="fill:{color};"
viewBox="0 0 16 16" version="1.1" width="16" height="16"><path
fill-rule="evenodd" d="M8 4a4 4 0 100 8 4 4 0 000-8z"></path></svg>
<span class="lang">{lang}</span>
<span class="percent">{data.get("prop", 0):0.2f}%</span>
</li>

"""

    output = re.sub(r"{{ progress }}", progress, output)
    output = re.sub(r"{{ lang_list }}", lang_list, output)

    generate_output_folder()
    with open("generated/languages.svg", "w") as f:
        f.write(output)


def top_languages(languages: dict) -> list:
    """
    Largest languages by size, with the rest folded into "Other"
    :return: list of (name, percent, colour)
    """
    ranked = sorted(languages.items(), reverse=True,
                    key=lambda t: t[1].get("size", 0))
    out = [(name, data.get("prop", 0),
            SITE_LANG_COLORS.get(name) or data.get("color") or OTHER_COLOR)
           for name, data in ranked[:TOP_LANGS]]
    rest = sum(data.get("prop", 0) for _, data in ranked[TOP_LANGS:])
    if rest > 0:
        out.append(("Other", rest, OTHER_COLOR))
    return out


def lang_bar(langs: list, width: float, height: float) -> str:
    """
    Horizontal bar with one segment per language, rounded at the ends
    """
    gap, min_w = 4, 6
    usable = width - gap * (len(langs) - 1)
    widths = [max(min_w, usable * pct / 100) for _, pct, _ in langs]
    scale = usable / sum(widths) if widths else 1
    x = 0.0
    segs = []
    for i, ((name, pct, color), w) in enumerate(zip(langs, widths)):
        w *= scale
        segs.append(f'<rect class="seg" style="animation-delay:{0.8 + i * 0.08:.2f}s" '
                    f'x="{x:.1f}" y="0" width="{w:.1f}" height="{height:g}" '
                    f'rx="3" fill="{color}"><title>{html.escape(name)} '
                    f'{pct:.1f}%</title></rect>')
        x += w + gap
    r = height / 2
    return (f'<clipPath id="barclip"><rect width="{width:g}" height="{height:g}" '
            f'rx="{r:g}"/></clipPath><g clip-path="url(#barclip)">'
            + "".join(segs) + "</g>")


def lang_legend(langs: list, width: float, row_h: float) -> str:
    """
    One row per language: dot, name, and percentage aligned right
    """
    rows = []
    for i, (name, pct, color) in enumerate(langs):
        cy = row_h * i + row_h / 2
        label = name if len(name) <= 18 else name[:17] + "…"
        rows.append(f'<circle cx="6" cy="{cy:.1f}" r="5.5" fill="{color}"/>'
                    f'<text x="22" y="{cy + 6.3:.1f}" class="lang">'
                    f'{html.escape(label)}</text>'
                    f'<text x="{width:g}" y="{cy + 5.6:.1f}" class="mono pct" '
                    f'text-anchor="end">{pct:.1f}%</text>')
    return "".join(rows)


async def generate_profile(s: Stats) -> None:
    """
    Fill templates/profile.svg (built by tools/build_template.py), the card
    shown on the GitHub profile README
    :param s: Represents user's GitHub statistics
    """
    with open("templates/profile.svg", "r", encoding="utf-8") as f:
        output = f.read()

    changed = sum(await s.lines_changed)
    values = {
        "stars": f"{await s.stargazers:,}",
        "forks": f"{await s.forks:,}",
        "contributions": f"{await s.total_contributions:,}",
        "lines_changed": f"{changed:,}",
        "views": f"{await s.views:,}",
        "repos": f"{len(await s.repos):,}",
        "updated": datetime.datetime.now(datetime.timezone.utc)
                           .strftime("%Y-%m-%d"),
    }
    for key, value in values.items():
        output = output.replace("{{ " + key + " }}", value)

    langs = top_languages(await s.languages)
    bar = re.search(r'data-w="([\d.]+)" data-h="([\d.]+)">\{\{ lang_bar \}\}',
                    output)
    legend = re.search(r'data-w="([\d.]+)" data-rowh="([\d.]+)">'
                       r'\{\{ lang_legend \}\}', output)
    output = output.replace("{{ lang_bar }}",
                            lang_bar(langs, float(bar[1]), float(bar[2])))
    output = output.replace("{{ lang_legend }}",
                            lang_legend(langs, float(legend[1]),
                                        float(legend[2])))

    generate_output_folder()
    with open("generated/profile.svg", "w", encoding="utf-8",
              newline="\n") as f:
        f.write(output)


################################################################################
# Main Function
################################################################################

async def main() -> None:
    """
    Generate all badges
    """
    access_token = os.getenv("ACCESS_TOKEN")
    if not access_token:
        # access_token = os.getenv("GITHUB_TOKEN")
        raise Exception("A personal access token is required to proceed!")
    user = os.getenv("GITHUB_ACTOR")
    exclude_repos = os.getenv("EXCLUDED")
    exclude_repos = ({x.strip() for x in exclude_repos.split(",")}
                     if exclude_repos else None)
    exclude_langs = os.getenv("EXCLUDED_LANGS")
    exclude_langs = ({x.strip() for x in exclude_langs.split(",")}
                     if exclude_langs else None)
    # Convert a truthy value to a Boolean
    ignore_forked_repos = os.getenv("EXCLUDE_FORKED_REPOS")
    ignore_forked_repos = (not not ignore_forked_repos 
                           and ignore_forked_repos.strip().lower() != "false")
    async with aiohttp.ClientSession() as session:
        s = Stats(user, access_token, session, exclude_repos=exclude_repos,
                  exclude_langs=exclude_langs,
                  ignore_forked_repos=ignore_forked_repos)
        # An expired or revoked token makes the API return no data at all.
        # Fail loudly instead of committing cards full of zeros.
        if not await s.repos:
            raise Exception("The GitHub API returned no repositories. "
                            "ACCESS_TOKEN is probably expired or revoked.")
        # Fetch the slow stats once, before the images share them
        await s.lines_changed
        await s.views
        await s.total_contributions
        await asyncio.gather(generate_languages(s), generate_overview(s),
                             generate_profile(s))

if __name__ == "__main__":
    asyncio.run(main())
