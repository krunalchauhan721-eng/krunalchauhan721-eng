#!/usr/bin/env python3
"""Generate animated SVG cards for a GitHub profile README.

Zero JavaScript: pure SVG + inline CSS keyframes + SMIL.
Subsets Bricolage Grotesque (500/700/800) and Fragment Mono (400) per card
with fontTools and measures all text widths from font hmtx tables.
"""

from __future__ import annotations

import base64
import colorsys
import datetime as dt
import html
import io
import json
import math
import os
import random
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
PROFILE_DIR = Path(__file__).resolve().parent
FONTS_DIR = PROFILE_DIR / "fonts"
CARDS_DIR = PROFILE_DIR / "cards"
ICONS_PATH = PROFILE_DIR / "icons.json"
CONFIG_PATH = PROFILE_DIR / "config.json"

STATIC_MODE = os.environ.get("STATIC", "0") == "1"

# Strict palette — charcoal + warm accents + heat scale (no purple/cyan neon)
BG_CARD = "#0F1012"
BG_SURFACE = "#16181C"
BG_ELEVATED = "#1C1E22"
BORDER = "#26292E"
TEXT_PRIMARY = "#F3EEE6"
TEXT_MUTED = "#A29C94"

TANGERINE = "#FF8A3D"
BUTTER = "#FFD45C"
SAGE = "#8FD694"
BLUSH = "#FF9EB1"

HEAT_SCALE = [
    "#1C1E22",  # 0
    "#2E4429",  # 1
    "#4C7A38",  # 2
    "#8FD694",  # 3
    "#FFD45C",  # 4
    "#FF8A3D",  # 5
]

FONT_SPECS = {
    "bricolage-500": {
        "file": "bricolage-grotesque-latin-500-normal.woff",
        "family": "Bricolage Grotesque",
        "weight": 500,
    },
    "bricolage-700": {
        "file": "bricolage-grotesque-latin-700-normal.woff",
        "family": "Bricolage Grotesque",
        "weight": 700,
    },
    "bricolage-800": {
        "file": "bricolage-grotesque-latin-800-normal.woff",
        "family": "Bricolage Grotesque",
        "weight": 800,
    },
    "mono": {
        "file": "fragment-mono-latin-400-normal.woff",
        "family": "Fragment Mono",
        "weight": 400,
    },
}

DEFAULT_PROFILE: dict[str, Any] = {
    "is_sample_profile": True,
    "name": "Aarav Mehta",
    "username": "aarav-builds",
    "status": "open to build",
    "roles": [
        "Full-Stack Engineer",
        "Systems & Cloud Builder",
        "Competitive Programmer",
        "Open Source Contributor",
    ],
    "location": "Bengaluru, India",
    "college": "IIIT Bengaluru · B.Tech CSE",
    "college_years": "2022 – 2026",
    "learning": "Distributed consensus, Rust async runtimes & WebGPU shaders",
    "top_skills": [
        "python", "typescript", "react", "nextdotjs",
        "go", "docker", "postgresql", "rust",
    ],
    "about_chat": [
        {
            "q": "Hey! What kind of engineer are you?",
            "a": "Full-stack & systems builder obsessed with fast, resilient developer tools.",
        },
        {
            "q": "What is your daily driver stack?",
            "a": "TypeScript, React, Python, Go, PostgreSQL & Docker — shipped cleanly end-to-end.",
        },
        {
            "q": "What are you diving deep into lately?",
            "a": "Distributed consensus, Rust async internals & real-time WebGPU pipelines.",
        },
        {
            "q": "Where can we team up?",
            "a": "IIIT Bengaluru '26 — always down for hackathons, OSS & ambitious backend systems.",
        },
    ],
    "tech_rings": [
        {
            "title": "01 // LANGUAGES",
            "color": TANGERINE,
            "direction": 1,
            "items": [
                "python", "typescript", "javascript", "go", "rust", "cplusplus",
                "gnubash", "html5", "css", "graphql", "kotlin", "swift",
            ],
        },
        {
            "title": "02 // FRAMEWORKS",
            "color": BUTTER,
            "direction": -1,
            "items": [
                "react", "nextdotjs", "tailwindcss", "nodedotjs", "fastapi", "django",
                "flask", "express", "vite", "redux", "threedotjs", "prisma",
            ],
        },
        {
            "title": "03 // CLOUD & DATA",
            "color": SAGE,
            "direction": 1,
            "items": [
                "docker", "kubernetes", "git", "github", "linux", "googlecloud",
                "redis", "mongodb", "postgresql", "nginx", "githubactions", "terraform",
            ],
        },
    ],
    "competitive": [
        {
            "platform": "LeetCode",
            "slug": "leetcode",
            "color": TANGERINE,
            "badge": "Knight · 1920",
            "count": "540+",
            "metric": "Problems Solved",
            "progress": 0.82,
            "progress_label": "Top 4.2% Contest",
            "url": "https://leetcode.com/u/aarav-builds",
        },
        {
            "platform": "CodeChef",
            "slug": "codechef",
            "color": BLUSH,
            "badge": "4★ · Div 2",
            "count": "1845",
            "metric": "Peak Rating",
            "progress": 0.76,
            "progress_label": "42 Contests Rated",
            "url": "https://www.codechef.com/users/aarav_builds",
        },
        {
            "platform": "GeeksforGeeks",
            "slug": "geeksforgeeks",
            "color": SAGE,
            "badge": "Inst. Rank #6",
            "count": "380+",
            "metric": "Coding Score 1420",
            "progress": 0.74,
            "progress_label": "120-Day POTD Streak",
            "url": "https://www.geeksforgeeks.org/user/aarav_builds",
        },
        {
            "platform": "HackerRank",
            "slug": "hackerrank",
            "color": BUTTER,
            "badge": "5★ Gold",
            "count": "6 Badges",
            "metric": "PS · Python · SQL",
            "progress": 0.90,
            "progress_label": "99.1 Percentile PS",
            "url": "https://www.hackerrank.com/profile/aarav_builds",
        },
    ],
    "projects": [
        {
            "name": "kronos-kv",
            "description": "Raft-backed distributed key-value store with WAL snapshots, gRPC streaming & chaos testing.",
            "language": "Go",
            "language_color": BUTTER,
            "stars": 148,
            "tech": ["go", "docker", "linux", "githubactions"],
            "color": TANGERINE,
            "url": "https://github.com/aarav-builds/kronos-kv",
        },
        {
            "name": "pulseboard",
            "description": "Real-time telemetry & incident dashboard streaming OpenTelemetry traces at 50k events/sec.",
            "language": "TypeScript",
            "language_color": TANGERINE,
            "stars": 112,
            "tech": ["typescript", "react", "nextdotjs", "postgresql"],
            "color": BLUSH,
            "url": "https://github.com/aarav-builds/pulseboard",
        },
        {
            "name": "pytrace-ai",
            "description": "Zero-overhead Python profiler & flamegraph visualizer with FastAPI live diffing.",
            "language": "Python",
            "language_color": SAGE,
            "stars": 94,
            "tech": ["python", "fastapi", "redis", "vite"],
            "color": SAGE,
            "url": "https://github.com/aarav-builds/pytrace-ai",
        },
        {
            "name": "forge-ci",
            "description": "Lightweight local container runner that mirrors GitHub Actions workflows in isolated sandboxes.",
            "language": "Rust",
            "language_color": BLUSH,
            "stars": 76,
            "tech": ["rust", "docker", "gnubash", "github"],
            "color": BUTTER,
            "url": "https://github.com/aarav-builds/forge-ci",
        },
    ],
    "links": [
        {"label": "Email", "slug": "gmail", "color": TANGERINE, "url": "mailto:aarav@example.dev"},
        {"label": "LinkedIn", "slug": "linkedin", "color": BUTTER, "url": "https://www.linkedin.com/in/aarav-builds"},
        {"label": "GitHub", "slug": "github", "color": TEXT_PRIMARY, "url": "https://github.com/aarav-builds"},
        {"label": "LeetCode", "slug": "leetcode", "color": TANGERINE, "url": "https://leetcode.com/u/aarav-builds"},
        {"label": "CodeChef", "slug": "codechef", "color": BLUSH, "url": "https://www.codechef.com/users/aarav_builds"},
        {"label": "GFG", "slug": "geeksforgeeks", "color": SAGE, "url": "https://www.geeksforgeeks.org/user/aarav_builds"},
        {"label": "HackerRank", "slug": "hackerrank", "color": BUTTER, "url": "https://www.hackerrank.com/profile/aarav_builds"},
    ],
}


def esc(value: Any) -> str:
    """Escape XML special characters including &."""
    return html.escape(str(value), quote=True)


def fmt_num(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 10_000:
        return f"{n / 1_000:.1f}k"
    if n >= 1_000:
        return f"{n:,}"
    return str(n)


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def shade_color(hex_color: str, amount: float) -> str:
    """Mix toward charcoal #0F1012 so warm hues stay rich without turning neon."""
    return lerp_color(hex_color, BG_CARD, amount)


def tint_color(hex_color: str, amount: float) -> str:
    """Mix toward warm white #FFF8EE for sunlit 3D top faces."""
    return lerp_color(hex_color, "#FFF8EE", amount)


def ensure_contrast_on_cream(hex_color: str) -> str:
    """Darken very light brand colours so they remain crisp on a cream 3D sphere."""
    hex_color = "#" + hex_color.lstrip("#")
    r, g, b = [c / 255.0 for c in hex_to_rgb(hex_color)]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if lum <= 0.45:
        return hex_color
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if s < 0.12:
        return "#1B1D21"
    l = min(l, 0.34)
    nr, ng, nb = colorsys.hls_to_rgb(h, l, min(1.0, s * 1.1))
    return rgb_to_hex(int(nr * 255), int(ng * 255), int(nb * 255))


def ensure_contrast_on_dark(hex_color: str) -> str:
    """Lighten near-black brand colours so they remain visible on #0F1012 cards."""
    hex_color = "#" + hex_color.lstrip("#")
    r, g, b = [c / 255.0 for c in hex_to_rgb(hex_color)]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if lum >= 0.14:
        return hex_color
    return "#F3EEE6"


def lerp_color(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)
    return rgb_to_hex(
        int(r1 + (r2 - r1) * t),
        int(g1 + (g2 - g1) * t),
        int(b1 + (b2 - b1) * t),
    )


class FontStore:
    """Loads source WOFF fonts, measures text via hmtx, and builds per-card subsets."""

    def __init__(self, fonts_dir: Path) -> None:
        self.fonts: dict[str, TTFont] = {}
        self.paths: dict[str, Path] = {}
        self.metrics_cache: dict[str, tuple[int, dict[int, str], Any, int]] = {}
        for key, spec in FONT_SPECS.items():
            path = fonts_dir / spec["file"]
            if not path.exists():
                raise FileNotFoundError(f"Missing font file: {path}")
            self.paths[key] = path
            tt = TTFont(path)
            self.fonts[key] = tt
            upm = tt["head"].unitsPerEm
            cmap = tt.getBestCmap() or {}
            hmtx = tt["hmtx"]
            default_w = hmtx[".notdef"][0] if ".notdef" in hmtx.metrics else int(upm * 0.5)
            self.metrics_cache[key] = (upm, cmap, hmtx, default_w)

    def measure(self, text: str, font_key: str, size_px: float, letter_spacing: float = 0.0) -> float:
        upm, cmap, hmtx, default_w = self.metrics_cache[font_key]
        total = 0.0
        for idx, ch in enumerate(text):
            gid = cmap.get(ord(ch))
            adv = hmtx[gid][0] if (gid and gid in hmtx.metrics) else default_w
            total += (adv / upm) * size_px
            if idx < len(text) - 1:
                total += letter_spacing
        return total

    def wrap(self, text: str, font_key: str, size_px: float, max_width: float, max_lines: int = 2) -> list[str]:
        words = text.split()
        lines: list[str] = []
        curr = ""
        for w in words:
            cand = f"{curr} {w}".strip() if curr else w
            if self.measure(cand, font_key, size_px) <= max_width:
                curr = cand
            else:
                if curr:
                    lines.append(curr)
                    if len(lines) >= max_lines:
                        break
                curr = w
        if curr and len(lines) < max_lines:
            lines.append(curr)
        elif curr and len(lines) == max_lines and words:
            last = lines[-1]
            while len(last) > 3 and self.measure(last + "...", font_key, size_px) > max_width:
                last = last[:-1].rstrip()
            if not last.endswith("..."):
                lines[-1] = last + "..."
        return lines

    def subset_woff_b64(self, font_key: str, chars: set[str]) -> str:
        text = "".join(sorted(chars | {" "}))
        font = TTFont(self.paths[font_key])
        opts = Options(layout_features=["*"], hinting=False, drop_tables=["DSIG"])
        subsetter = Subsetter(opts)
        subsetter.populate(text=text)
        subsetter.subset(font)
        buf = io.BytesIO()
        font.flavor = "woff"
        font.save(buf)
        return base64.b64encode(buf.getvalue()).decode("ascii")


class SvgCard:
    """Helper for building self-contained SVG cards with automatic font subsetting."""

    def __init__(self, width: int, height: int, fonts: FontStore, card_bg: str = BG_CARD, radius: int = 18) -> None:
        self.width = width
        self.height = height
        self.fonts = fonts
        self.card_bg = card_bg
        self.radius = radius
        self.used_chars: dict[str, set[str]] = {k: set() for k in FONT_SPECS}
        self.defs: list[str] = []
        self.styles: list[str] = []
        self.layers: list[str] = []

    def reg(self, text: str, font_key: str) -> str:
        self.used_chars[font_key].update(text)
        return esc(text)

    def text(
        self,
        x: float,
        y: float,
        content: str,
        font_key: str = "bricolage-500",
        size: float = 15,
        fill: str = TEXT_PRIMARY,
        anchor: str = "start",
        cls: str = "",
        letter_spacing: float = 0.0,
        opacity: float | None = None,
    ) -> str:
        spec = FONT_SPECS[font_key]
        escaped = self.reg(content, font_key)
        attrs = [
            f'x="{x:.2f}"',
            f'y="{y:.2f}"',
            f'font-family="\'{spec["family"]}\', sans-serif"' if spec["family"] != "Fragment Mono" else f'font-family="\'{spec["family"]}\', monospace"',
            f'font-weight="{spec["weight"]}"',
            f'font-size="{size:.2f}"',
            f'fill="{fill}"',
        ]
        if anchor != "start":
            attrs.append(f'text-anchor="{anchor}"')
        if letter_spacing:
            attrs.append(f'letter-spacing="{letter_spacing:.2f}"')
        if opacity is not None:
            attrs.append(f'opacity="{opacity:.2f}"')
        if cls:
            attrs.append(f'class="{cls}"')
        return f'<text {" ".join(attrs)}>{escaped}</text>'

    def add_def(self, snippet: str) -> None:
        self.defs.append(snippet)

    def add_style(self, css: str) -> None:
        self.styles.append(css)

    def add(self, snippet: str) -> None:
        self.layers.append(snippet)

    def build(self, with_border: bool = True) -> str:
        font_faces: list[str] = []
        for key, chars in self.used_chars.items():
            if not chars:
                continue
            spec = FONT_SPECS[key]
            b64 = self.fonts.subset_woff_b64(key, chars)
            font_faces.append(
                f"@font-face {{\n"
                f"  font-family: '{spec['family']}';\n"
                f"  font-style: normal;\n"
                f"  font-weight: {spec['weight']};\n"
                f"  src: url('data:font/woff;base64,{b64}') format('woff');\n"
                f"}}"
            )

        base_css = [
            "svg { shape-rendering: geometricPrecision; text-rendering: geometricPrecision; }",
        ]
        if not STATIC_MODE:
            base_css.append(
                ".reduced-only { display: none; }\n"
                "@media (prefers-reduced-motion: reduce) {\n"
                "  .anim-only { display: none !important; }\n"
                "  .reduced-only { display: inline !important; }\n"
                "  *, *::before, *::after {\n"
                "    animation: none !important;\n"
                "    transition: none !important;\n"
                "  }\n"
                "}"
            )
        style_body = "\n".join(font_faces + base_css + self.styles)
        # Ensure CSS never contains raw ampersands
        style_body = style_body.replace("&", "&amp;")

        defs_block = f"<defs>\n" + "\n".join(self.defs) + "\n</defs>" if self.defs else ""
        bg_stroke = f'stroke="{BORDER}" stroke-width="1.5"' if with_border else ""
        card_frame = (
            f'<rect x="0.75" y="0.75" width="{self.width - 1.5:.2f}" height="{self.height - 1.5:.2f}" '
            f'rx="{self.radius}" fill="{self.card_bg}" {bg_stroke}/>'
        )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}" role="img">\n'
            f'<style>\n{style_body}\n</style>\n'
            f'{defs_block}\n'
            f'{card_frame}\n'
            + "\n".join(self.layers)
            + "\n</svg>\n"
        )
        # Strict XML validation
        ET.fromstring(svg)
        return svg


# ---------------------------------------------------------------------------
# GitHub Data Fetching + Scraping + Sample Fallback
# ---------------------------------------------------------------------------

def _http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 12) -> bytes | None:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "profile-card-renderer"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


def fetch_github_graphql(username: str, token: str) -> dict[str, Any] | None:
    query = """
    query($login: String!) {
      user(login: $login) {
        name
        login
        bio
        location
        company
        avatarUrl
        createdAt
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: STARGAZERS, direction: DESC}) {
          totalCount
          nodes {
            name
            description
            url
            stargazerCount
            primaryLanguage { name color }
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name color }
              }
            }
          }
        }
        repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, PULL_REQUEST, ISSUE]) {
          totalCount
        }
        pullRequests { totalCount }
        issues { totalCount }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoryContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                weekday
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "profile-card-renderer",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data.get("data", {}).get("user")
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None


def scrape_achievements(username: str) -> list[dict[str, Any]] | None:
    raw = _http_get(
        f"https://github.com/{username}?tab=achievements",
        headers={"User-Agent": "Mozilla/5.0 (compatible; ProfileCardRenderer/1.0)"},
        timeout=12,
    )
    if not raw:
        return None
    body = raw.decode("utf-8", errors="ignore")
    known = [
        ("Pull Shark", "pull-shark", TANGERINE),
        ("Galaxy Brain", "galaxy-brain", BUTTER),
        ("Starstruck", "starstruck", BUTTER),
        ("YOLO", "yolo", BLUSH),
        ("Quickdraw", "quickdraw", TANGERINE),
        ("Pair Extraordinaire", "pair-extraordinaire", SAGE),
        ("Arctic Code Vault Contributor", "arctic-vault", SAGE),
        ("Public Sponsor", "sponsor", BLUSH),
        ("Heart On Your Sleeve", "heart", BLUSH),
    ]
    found: list[dict[str, Any]] = []
    for title, slug, color in known:
        idx = body.find(title)
        if idx == -1:
            continue
        window = body[max(0, idx - 250): idx + 350]
        m = re.search(r"\bx([2-9]|1[0-9])\b", window)
        tier = int(m.group(1)) if m else 1
        found.append({"name": title, "slug": slug, "tier": tier, "color": color})
    return found if found else None


def build_sample_avatar() -> Image.Image:
    """Create a crisp 240x240 stylized geometric developer avatar for sample fallback."""
    size = 240
    img = Image.new("RGB", (size, size), (18, 20, 24))
    draw = ImageDraw.Draw(img)

    # Warm diagonal backdrop bands
    for y in range(size):
        t = y / (size - 1)
        r = int(28 + 38 * math.sin(t * math.pi))
        g = int(22 + 20 * (1 - t))
        b = int(24 + 18 * t)
        draw.line([(0, y), (size, y)], fill=(r, g, b))

    # Ambient tangerine & sage halo circles
    draw.ellipse([22, 22, 218, 218], fill=(35, 32, 34))
    draw.pieslice([30, 30, 210, 210], 200, 340, fill=(255, 138, 61))
    draw.pieslice([38, 38, 202, 202], 20, 160, fill=(143, 214, 148))
    draw.ellipse([48, 48, 192, 192], fill=(24, 26, 31))

    # Stylized shoulders & hoodie
    draw.pieslice([48, 138, 192, 265], 180, 360, fill=(255, 138, 61))
    draw.pieslice([72, 152, 168, 250], 180, 360, fill=(224, 108, 38))
    # Neck & head
    draw.rectangle([104, 122, 136, 156], fill=(243, 210, 182))
    draw.ellipse([80, 66, 160, 144], fill=(247, 218, 194))
    # Hair crest
    draw.pieslice([76, 56, 164, 120], 180, 360, fill=(32, 30, 36))
    draw.ellipse([86, 58, 148, 92], fill=(42, 40, 48))
    # Butter visor/glasses
    draw.rounded_rectangle([88, 94, 118, 110], radius=4, fill=(18, 20, 24), outline=(255, 212, 92), width=2)
    draw.rounded_rectangle([122, 94, 152, 110], radius=4, fill=(18, 20, 24), outline=(255, 212, 92), width=2)
    draw.line([(118, 101), (122, 101)], fill=(255, 212, 92), width=2)
    # Smile
    draw.arc([107, 112, 133, 128], 15, 165, fill=(44, 34, 34), width=2)
    return img


def load_avatar(username: str, avatar_url: str | None, is_sample: bool, avatar_file: str | None = None) -> Image.Image:
    if avatar_file:
        local_path = ROOT_DIR / avatar_file
        if local_path.exists():
            try:
                img = Image.open(local_path).convert("RGB")
                w, h = img.size
                m = min(w, h)
                img = img.crop(((w - m) // 2, (h - m) // 2, (w + m) // 2, (h + m) // 2))
                return img.resize((240, 240), Image.Resampling.LANCZOS)
            except Exception:
                pass
    if not is_sample:
        url = avatar_url or f"https://avatars.githubusercontent.com/{username}?s=240"
        raw = _http_get(url, timeout=10)
        if raw:
            try:
                img = Image.open(io.BytesIO(raw)).convert("RGB")
                w, h = img.size
                m = min(w, h)
                img = img.crop(((w - m) // 2, (h - m) // 2, (w + m) // 2, (h + m) // 2))
                return img.resize((240, 240), Image.Resampling.LANCZOS)
            except Exception:
                pass
    return build_sample_avatar()


def image_to_data_uri(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def generate_sample_calendar(today: dt.date) -> list[dict[str, Any]]:
    """Deterministic 53-week (371-day) contribution calendar ending today."""
    rng = random.Random(42)
    # Start on Sunday 52 weeks before current week's Sunday
    days_since_sunday = (today.weekday() + 1) % 7
    current_sunday = today - dt.timedelta(days=days_since_sunday)
    start_sunday = current_sunday - dt.timedelta(weeks=52)

    days: list[dict[str, Any]] = []
    cur = start_sunday
    while cur <= today:
        idx = (cur - start_sunday).days
        wave = 0.55 + 0.45 * math.sin(idx / 23.0) * math.cos(idx / 11.0)
        weekday_boost = 1.25 if cur.weekday() < 5 else 0.65
        # Make a guaranteed current streak at the end and an earlier strong streak
        days_from_end = (today - cur).days
        if days_from_end < 18:
            count = rng.randint(4, 14)
        elif 95 <= days_from_end <= 126:
            count = rng.randint(5, 19)
        elif days_from_end == 62:
            count = 24  # crisp peak
        else:
            p = rng.random()
            if p < 0.24:
                count = 0
            elif p < 0.58:
                count = max(1, int(rng.randint(1, 5) * wave * weekday_boost))
            elif p < 0.86:
                count = max(3, int(rng.randint(4, 10) * wave * weekday_boost))
            else:
                count = max(6, int(rng.randint(8, 17) * wave * weekday_boost))
        days.append({"date": cur.isoformat(), "count": count, "weekday": (cur.weekday() + 1) % 7})
        cur += dt.timedelta(days=1)
    return days


def compute_streaks(days: list[dict[str, Any]]) -> dict[str, Any]:
    if not days:
        return {
            "current": 0, "current_start": "", "current_end": "",
            "longest": 0, "longest_start": "", "longest_end": "",
            "total_start": "", "total_end": "",
        }
    longest = 0
    longest_start = days[0]["date"]
    longest_end = days[0]["date"]
    run = 0
    run_start = days[0]["date"]
    for d in days:
        if d["count"] > 0:
            if run == 0:
                run_start = d["date"]
            run += 1
            if run >= longest:
                longest = run
                longest_start = run_start
                longest_end = d["date"]
        else:
            run = 0

    # Current streak: allow today == 0 if yesterday > 0
    cur_end_idx = len(days) - 1
    if days[cur_end_idx]["count"] == 0 and cur_end_idx > 0 and days[cur_end_idx - 1]["count"] > 0:
        cur_end_idx -= 1
    cur = 0
    cur_end = days[cur_end_idx]["date"]
    cur_start = cur_end
    i = cur_end_idx
    while i >= 0 and days[i]["count"] > 0:
        cur += 1
        cur_start = days[i]["date"]
        i -= 1

    return {
        "current": cur,
        "current_start": cur_start,
        "current_end": cur_end,
        "longest": longest,
        "longest_start": longest_start,
        "longest_end": longest_end,
        "total_start": days[0]["date"],
        "total_end": days[-1]["date"],
    }


def fmt_date_short(iso: str) -> str:
    if not iso:
        return "—"
    d = dt.date.fromisoformat(iso)
    return d.strftime("%b %d, %Y")


def fmt_date_compact(iso: str) -> str:
    if not iso:
        return "—"
    d = dt.date.fromisoformat(iso)
    return d.strftime("%b %d")


def collect_profile_data(config: dict[str, Any]) -> dict[str, Any]:
    username = os.environ.get("GITHUB_USERNAME") or config["username"]
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    is_sample = bool(config.get("is_sample_profile", False)) and not os.environ.get("GITHUB_USERNAME")

    gql = fetch_github_graphql(username, token) if (token and not is_sample) else None
    achievements = scrape_achievements(username) if not is_sample else None

    today = dt.date.today()
    data_source = "live" if gql else "sample"

    if gql:
        cal_weeks = gql["contributionsCollection"]["contributionCalendar"]["weeks"]
        days: list[dict[str, Any]] = []
        for w in cal_weeks:
            for d in w["contributionDays"]:
                days.append({
                    "date": d["date"],
                    "count": d["contributionCount"],
                    "weekday": d["weekday"],
                })
        total_contribs = gql["contributionsCollection"]["contributionCalendar"]["totalContributions"]
        commits = (
            gql["contributionsCollection"]["totalCommitContributions"]
            + gql["contributionsCollection"]["restrictedContributionsCount"]
        )
        prs = gql["pullRequests"]["totalCount"]
        issues = gql["issues"]["totalCount"]
        repos = gql["repositories"]["totalCount"]
        contributed = gql["repositoriesContributedTo"]["totalCount"]
        followers = gql["followers"]["totalCount"]
        repo_nodes = gql["repositories"]["nodes"] or []
        stars = sum(r.get("stargazerCount", 0) for r in repo_nodes)
        created = dt.date.fromisoformat(gql["createdAt"][:10])
        years = max(1, (today - created).days // 365)

        lang_bytes: dict[str, int] = {}
        for r in repo_nodes:
            for edge in (r.get("languages", {}) or {}).get("edges", []) or []:
                lname = edge["node"]["name"]
                lang_bytes[lname] = lang_bytes.get(lname, 0) + edge["size"]
        avatar_url = gql.get("avatarUrl")
        display_name = (gql.get("name") or config["name"]).strip()
        raw_loc = (gql.get("location") or config["location"]).strip()
        location = re.sub(r"\s*,\s*", ", ", raw_loc)
    else:
        days = generate_sample_calendar(today)
        total_contribs = sum(d["count"] for d in days)
        commits = max(1420, int(total_contribs * 0.78))
        prs = 84
        issues = 41
        repos = 34
        contributed = 19
        followers = 248
        stars = 430
        years = 4
        lang_bytes = {
            "PHP / Laravel": 462000,
            "TypeScript": 418000,
            "React / Next.js": 334000,
            "Python": 216000,
            "SQL": 92000,
        }
        avatar_url = None
        display_name = config["name"]
        location = config["location"]

    # Map languages to warm, non-purple, non-cyan-neon palette
    lang_palette = [TANGERINE, BUTTER, SAGE, BLUSH, "#D99B66", "#B7AD9E"]
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:5]
    total_bytes = sum(v for _, v in sorted_langs) or 1
    languages = [
        {
            "name": name,
            "bytes": b,
            "pct": (b / total_bytes) * 100.0,
            "color": lang_palette[idx % len(lang_palette)],
        }
        for idx, (name, b) in enumerate(sorted_langs)
    ]

    if not achievements:
        achievements = [
            {"name": "Pull Shark", "slug": "pull-shark", "tier": 3, "color": TANGERINE},
            {"name": "Galaxy Brain", "slug": "galaxy-brain", "tier": 2, "color": BUTTER},
            {"name": "Starstruck", "slug": "starstruck", "tier": 2, "color": BUTTER},
            {"name": "Quickdraw", "slug": "quickdraw", "tier": 1, "color": TANGERINE},
            {"name": "YOLO", "slug": "yolo", "tier": 1, "color": BLUSH},
            {"name": "Pair Extraordinaire", "slug": "pair-extraordinaire", "tier": 2, "color": SAGE},
        ]

    # Build 52 weekly buckets for header halo
    weeks_sums: list[int] = []
    for w_idx in range(52):
        chunk = days[w_idx * 7: (w_idx + 1) * 7]
        weeks_sums.append(sum(d["count"] for d in chunk))

    avatar_img = load_avatar(username, avatar_url, is_sample=(data_source == "sample"), avatar_file=config.get("avatar_file"))
    streaks = compute_streaks(days)

    return {
        "data_source": data_source,
        "username": username,
        "name": display_name,
        "location": location,
        "status": config["status"],
        "roles": config["roles"],
        "college": config["college"],
        "college_years": config["college_years"],
        "learning": config["learning"],
        "top_skills": config["top_skills"],
        "about_chat": config["about_chat"],
        "tech_rings": config["tech_rings"],
        "competitive": config["competitive"],
        "projects": config["projects"],
        "links": config["links"],
        "stats": {
            "commits": commits,
            "prs": prs,
            "issues": issues,
            "stars": stars,
            "repos": repos,
            "contributed": contributed,
            "followers": followers,
            "years": years,
            "total_contribs": total_contribs,
        },
        "languages": languages,
        "calendar_days": days,
        "weekly_sums": weeks_sums,
        "streaks": streaks,
        "achievements": achievements,
        "avatar_img": avatar_img,
        "avatar_uri": image_to_data_uri(avatar_img),
    }


def heat_color(count: int, max_count: int) -> str:
    if count <= 0:
        return HEAT_SCALE[0]
    ratio = count / max(1, max_count)
    if ratio <= 0.18:
        return HEAT_SCALE[1]
    if ratio <= 0.36:
        return HEAT_SCALE[2]
    if ratio <= 0.58:
        return HEAT_SCALE[3]
    if ratio <= 0.80:
        return HEAT_SCALE[4]
    return HEAT_SCALE[5]


# ---------------------------------------------------------------------------
# Card 01: Header
# ---------------------------------------------------------------------------

def render_header(data: dict[str, Any], icons: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(1280, 440, fonts)
    cx, cy = 232.0, 220.0
    av_r = 96.0
    av_size = 192.0
    av_x = cx - av_r
    av_y = cy - av_r

    card.add_def(
        f'<clipPath id="av-clip"><circle cx="{cx}" cy="{cy}" r="{av_r}"/></clipPath>'
        f'<linearGradient id="ring-grad" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'  <stop offset="0%" stop-color="{TANGERINE}"/>'
        f'  <stop offset="50%" stop-color="{BUTTER}"/>'
        f'  <stop offset="100%" stop-color="{SAGE}"/>'
        f'</linearGradient>'
        f'<linearGradient id="scan-grad" x1="0%" y1="0%" x2="100%" y2="0%">'
        f'  <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
        f'  <stop offset="45%" stop-color="{BUTTER}" stop-opacity="0.45"/>'
        f'  <stop offset="55%" stop-color="#FFFFFF" stop-opacity="0.72"/>'
        f'  <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        f'</linearGradient>'
        f'<linearGradient id="name-grad" x1="0%" y1="0%" x2="100%" y2="0%">'
        f'  <stop offset="0%" stop-color="{TEXT_PRIMARY}"/>'
        f'  <stop offset="72%" stop-color="{TEXT_PRIMARY}"/>'
        f'  <stop offset="100%" stop-color="{BUTTER}"/>'
        f'</linearGradient>'
    )

    # 52 radial bars showing weekly contributions in heat colours
    weeks = data["weekly_sums"]
    max_w = max(weeks) if weeks else 1
    bars_svg: list[str] = []
    for i, val in enumerate(weeks[:52]):
        angle = -math.pi / 2 + (2 * math.pi * i / 52.0)
        r_in = 122.0
        r_out = r_in + 6.0 + (26.0 * (val / max(1, max_w)))
        x1 = cx + r_in * math.cos(angle)
        y1 = cy + r_in * math.sin(angle)
        x2 = cx + r_out * math.cos(angle)
        y2 = cy + r_out * math.sin(angle)
        col = heat_color(val, max_w)
        bars_svg.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{col}" stroke-width="4.2" stroke-linecap="round"/>'
        )
    card.add('<g opacity="0.92">' + "".join(bars_svg) + "</g>")

    # Dashed orbit ring + 8 tech logos
    orbit_r = 178.0
    card.add(
        f'<circle cx="{cx}" cy="{cy}" r="{orbit_r}" fill="none" stroke="{BORDER}" '
        f'stroke-width="1.5" stroke-dasharray="5 6"/>'
    )
    orbit_items: list[str] = []
    skills = (data["top_skills"] + ["python", "typescript", "react", "docker", "go", "rust", "postgresql", "git"])[:8]
    for idx, slug in enumerate(skills):
        icon = icons.get(slug) or icons["github"]
        ang = (2 * math.pi * idx / 8.0) - math.pi / 2
        ix = cx + orbit_r * math.cos(ang)
        iy = cy + orbit_r * math.sin(ang)
        icol = ensure_contrast_on_dark(icon["hex"])
        counter_rot = (
            f'<animateTransform attributeName="transform" type="rotate" '
            f'from="0 {ix:.1f} {iy:.1f}" to="-360 {ix:.1f} {iy:.1f}" dur="30s" repeatCount="indefinite"/>'
            if not STATIC_MODE
            else ""
        )
        orbit_items.append(
            f'<g><circle cx="{ix:.1f}" cy="{iy:.1f}" r="16" fill="{BG_SURFACE}" stroke="{BORDER}" stroke-width="1.3"/>'
            f'<g transform="translate({ix - 9:.1f} {iy - 9:.1f}) scale(0.75)">'
            f'<path d="{icon["path"]}" fill="{icol}"/></g>'
            f'{counter_rot}</g>'
        )
    orbit_anim = (
        f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" '
        f'dur="30s" repeatCount="indefinite"/>'
        if not STATIC_MODE
        else ""
    )
    if STATIC_MODE:
        card.add("<g>" + "".join(orbit_items) + "</g>")
    else:
        card.add(f'<g class="anim-only">{"".join(orbit_items)}{orbit_anim}</g>')
        # Reduced motion fallback static logos
        static_orbit: list[str] = []
        for idx, slug in enumerate(skills):
            icon = icons.get(slug) or icons["github"]
            ang = (2 * math.pi * idx / 8.0) - math.pi / 2
            ix = cx + orbit_r * math.cos(ang)
            iy = cy + orbit_r * math.sin(ang)
            icol = ensure_contrast_on_dark(icon["hex"])
            static_orbit.append(
                f'<g><circle cx="{ix:.1f}" cy="{iy:.1f}" r="16" fill="{BG_SURFACE}" stroke="{BORDER}" stroke-width="1.3"/>'
                f'<g transform="translate({ix - 9:.1f} {iy - 9:.1f}) scale(0.75)">'
                f'<path d="{icon["path"]}" fill="{icol}"/></g></g>'
            )
        card.add('<g class="reduced-only">' + "".join(static_orbit) + "</g>")

    # Spinning tangerine-butter-sage gradient ring
    spin_cls = ' class="ring-spin"' if not STATIC_MODE else ""
    card.add(
        f'<circle cx="{cx}" cy="{cy}" r="108" fill="none" stroke="url(#ring-grad)" '
        f'stroke-width="4.5"{spin_cls}/>'
    )
    card.add(f'<circle cx="{cx}" cy="{cy}" r="99" fill="{BG_CARD}" stroke="{BORDER}" stroke-width="1.5"/>')

    # Avatar photo + 450 color tiles assembly
    img_small = data["avatar_img"].resize((24, 24), Image.Resampling.BILINEAR)
    px = img_small.load()
    rng = random.Random(101)
    tiles_svg: list[str] = []
    tile_sz = av_size / 24.0
    for gy in range(24):
        for gx in range(24):
            dx_c = (gx + 0.5) - 12.0
            dy_c = (gy + 0.5) - 12.0
            if dx_c * dx_c + dy_c * dy_c > 11.98 * 11.98:
                continue
            r, g, b = px[gx, gy]
            col = rgb_to_hex(r, g, b)
            tx = av_x + gx * tile_sz
            ty = av_y + gy * tile_sz
            sdx = rng.uniform(-92.0, 92.0)
            sdy = rng.uniform(-92.0, 92.0)
            srot = rng.uniform(-160.0, 160.0)
            delay = (math.hypot(dx_c, dy_c) / 12.0) * 0.55 + rng.uniform(0.0, 0.25)
            tiles_svg.append(
                f'<rect class="av-tile" x="{tx:.2f}" y="{ty:.2f}" width="{tile_sz + 0.4:.2f}" '
                f'height="{tile_sz + 0.4:.2f}" rx="1.2" fill="{col}" '
                f'style="--dx:{sdx:.1f}px;--dy:{sdy:.1f}px;--r:{srot:.1f}deg;animation-delay:{delay:.2f}s"/>'
            )

    if STATIC_MODE:
        card.add(
            f'<g clip-path="url(#av-clip)">'
            f'<image href="{data["avatar_uri"]}" x="{av_x}" y="{av_y}" width="{av_size}" height="{av_size}" preserveAspectRatio="xMidYMid slice"/>'
            f'</g>'
        )
    else:
        card.add(
            f'<g clip-path="url(#av-clip)">'
            f'<image class="av-photo" href="{data["avatar_uri"]}" x="{av_x}" y="{av_y}" width="{av_size}" height="{av_size}" preserveAspectRatio="xMidYMid slice"/>'
            f'<rect class="av-scan" x="{av_x - 60}" y="{av_y - 20}" width="58" height="{av_size + 40}" fill="url(#scan-grad)" transform="skewX(-18)"/>'
            f'</g>'
            f'<g class="anim-only">{"".join(tiles_svg)}</g>'
        )

    # Small status bubble
    status_txt = data["status"]
    st_w = max(112.0, fonts.measure(status_txt, "mono", 11.5) + 34.0)
    st_x = cx - st_w / 2.0
    st_y = cy + 88.0
    card.add(
        f'<rect x="{st_x:.1f}" y="{st_y:.1f}" width="{st_w:.1f}" height="26" rx="13" '
        f'fill="{BG_SURFACE}" stroke="{BORDER}" stroke-width="1.3"/>'
        f'<circle cx="{st_x + 14:.1f}" cy="{st_y + 13:.1f}" r="4.2" fill="{SAGE}" class="pulse-dot"/>'
        + card.text(st_x + 24.0, st_y + 17.0, status_txt, "mono", 11.5, TEXT_PRIMARY)
    )

    # Right column
    rx = 468.0
    max_right_w = 1236.0 - rx

    # ~/github $ whoami
    p1 = "~/github "
    p2 = "$ "
    p3 = "whoami"
    w1 = fonts.measure(p1, "mono", 15)
    w2 = fonts.measure(p2, "mono", 15)
    card.add(card.text(rx, 76, p1, "mono", 15, TEXT_MUTED))
    card.add(card.text(rx + w1, 76, p2, "mono", 15, TANGERINE))
    card.add(card.text(rx + w1 + w2, 76, p3, "mono", 15, BUTTER))

    if data["data_source"] == "sample":
        badge_w = fonts.measure("SAMPLE DATA", "mono", 10.5) + 18
        card.add(
            f'<rect x="{1238 - badge_w:.1f}" y="58" width="{badge_w:.1f}" height="22" rx="11" '
            f'fill="{BG_ELEVATED}" stroke="{BORDER}" stroke-width="1"/>'
            + card.text(1238 - badge_w / 2.0, 72.5, "SAMPLE DATA", "mono", 10.5, TEXT_MUTED, anchor="middle")
        )

    # Name in Bricolage 800 at 70px (auto-fit only if exceedingly long)
    name_size = 70.0
    while name_size > 44.0 and fonts.measure(data["name"], "bricolage-800", name_size) > max_right_w:
        name_size -= 2.0
    card.add(card.text(rx, 148, data["name"], "bricolage-800", name_size, "url(#name-grad)", letter_spacing=-1.2))

    # Monospace typewriter cycling 4 roles with tangerine block cursor (14s loop)
    roles = (data["roles"] + ["Software Engineer"])[:4]
    role_y = 194.0
    char_w = fonts.measure("M", "mono", 19.5)
    if STATIC_MODE:
        rw = fonts.measure(roles[0], "mono", 19.5)
        card.add(card.text(rx, role_y, roles[0], "mono", 19.5, TANGERINE))
        card.add(f'<rect x="{rx + rw + 4:.1f}" y="{role_y - 16:.1f}" width="{char_w:.1f}" height="21" rx="2" fill="{TANGERINE}"/>')
    else:
        # Reduced motion fallback
        rw0 = fonts.measure(roles[0], "mono", 19.5)
        card.add(
            '<g class="reduced-only">'
            + card.text(rx, role_y, roles[0], "mono", 19.5, TANGERINE)
            + f'<rect x="{rx + rw0 + 4:.1f}" y="{role_y - 16:.1f}" width="{char_w:.1f}" height="21" rx="2" fill="{TANGERINE}"/>'
            + "</g>"
        )
        type_groups: list[str] = []
        total_dur = 14.0
        slot = total_dur / 4.0
        for i, role in enumerate(roles):
            n = max(1, len(role))
            full_w = n * char_w
            t_start = i * slot
            t_type_end = t_start + 1.25
            t_hold_end = t_start + 2.95
            t_end = t_start + slot - 0.05

            # Discrete keyTimes & values across [0, 14s]
            kt: list[str] = ["0"]
            w_vals: list[str] = ["0"]
            x_vals: list[str] = [f"{rx:.1f}"]
            op_kt: list[str] = ["0"]
            op_vals: list[str] = ["0"]

            if t_start > 0:
                kt.append(f"{t_start / total_dur:.4f}")
                w_vals.append("0")
                x_vals.append(f"{rx:.1f}")
                op_kt.append(f"{t_start / total_dur:.4f}")
                op_vals.append("1")
            else:
                op_vals[0] = "1"

            for step in range(1, n + 1):
                frac = (t_start + (t_type_end - t_start) * (step / n)) / total_dur
                kt.append(f"{frac:.4f}")
                w_vals.append(f"{step * char_w + 2:.1f}")
                x_vals.append(f"{rx + step * char_w + 4:.1f}")

            kt.append(f"{t_hold_end / total_dur:.4f}")
            w_vals.append(f"{full_w + 2:.1f}")
            x_vals.append(f"{rx + full_w + 4:.1f}")

            kt.append(f"{t_end / total_dur:.4f}")
            w_vals.append("0")
            x_vals.append(f"{rx:.1f}")
            op_kt.append(f"{t_end / total_dur:.4f}")
            op_vals.append("0")

            kt.append("1")
            w_vals.append("0")
            x_vals.append(f"{rx:.1f}")
            op_kt.append("1")
            op_vals.append("0")

            kt_s = ";".join(kt)
            w_s = ";".join(w_vals)
            x_s = ";".join(x_vals)
            op_kt_s = ";".join(op_kt)
            op_v_s = ";".join(op_vals)

            card.add_def(
                f'<clipPath id="role-clip-{i}">'
                f'<rect x="{rx:.1f}" y="{role_y - 22:.1f}" width="0" height="30">'
                f'<animate attributeName="width" calcMode="discrete" values="{w_s}" keyTimes="{kt_s}" dur="14s" repeatCount="indefinite"/>'
                f'</rect></clipPath>'
            )
            type_groups.append(
                f'<g opacity="0">'
                f'<animate attributeName="opacity" calcMode="discrete" values="{op_v_s}" keyTimes="{op_kt_s}" dur="14s" repeatCount="indefinite"/>'
                f'<g clip-path="url(#role-clip-{i})">'
                + card.text(rx, role_y, role, "mono", 19.5, TANGERINE)
                + "</g>"
                f'<rect class="cursor-blink" x="{rx:.1f}" y="{role_y - 16:.1f}" width="{char_w:.1f}" height="21" rx="2" fill="{TANGERINE}">'
                f'<animate attributeName="x" calcMode="discrete" values="{x_s}" keyTimes="{kt_s}" dur="14s" repeatCount="indefinite"/>'
                f'</rect></g>'
            )
        card.add('<g class="anim-only">' + "".join(type_groups) + "</g>")

    # Location, College, Learning lines with small drawn icons
    meta_rows = [
        (
            234.0,
            TANGERINE,
            "M8 1.5C5.5 1.5 3.5 3.5 3.5 6c0 3.4 4.5 8.5 4.5 8.5s4.5-5.1 4.5-8.5c0-2.5-2-4.5-4.5-4.5zm0 6.2a1.7 1.7 0 1 1 0-3.4 1.7 1.7 0 0 1 0 3.4z",
            data["location"],
        ),
        (
            266.0,
            BUTTER,
            "M8 2L1 5.5 8 9l5.5-2.75V11H15V5.5L8 2zM3.5 8.2v3.1C3.5 12.8 5.5 14 8 14s4.5-1.2 4.5-2.7V8.2L8 10.5 3.5 8.2z",
            f"{data['college']}" if not data["college_years"] or data["college_years"] == "Active" else f"{data['college']}  ({data['college_years']})",
        ),
        (
            298.0,
            SAGE,
            "M9.5 1.5L3.5 9h4l-1 5.5L12.5 7h-4l1-5.5z",
            f"Learning: {data['learning']}",
        ),
    ]
    for my, icol, ipath, mtxt in meta_rows:
        # Truncate softly if extremely wide
        while len(mtxt) > 10 and fonts.measure(mtxt, "bricolage-500", 15) > max_right_w - 30:
            mtxt = mtxt[:-4].rstrip() + "..."
        card.add(
            f'<g transform="translate({rx:.1f} {my - 13:.1f})">'
            f'<path d="{ipath}" fill="{icol}"/></g>'
            + card.text(rx + 25.0, my, mtxt, "bricolage-500", 15, TEXT_PRIMARY)
        )

    # 4 stat pills at bottom
    st = data["stats"]
    stat_items = [
        ("FOLLOWERS", fmt_num(st["followers"]), TANGERINE),
        ("TOTAL STARS", fmt_num(st["stars"]), BUTTER),
        ("REPOSITORIES", fmt_num(st["repos"]), SAGE),
        ("YEARLY CONTRIBS", fmt_num(st["total_contribs"]), BLUSH),
    ]
    pill_gap = 14.0
    pill_w = (max_right_w - 3 * pill_gap) / 4.0
    pill_y = 334.0
    for idx, (lbl, val, acc) in enumerate(stat_items):
        px0 = rx + idx * (pill_w + pill_gap)
        card.add(
            f'<rect x="{px0:.1f}" y="{pill_y}" width="{pill_w:.1f}" height="74" rx="12" '
            f'fill="{BG_SURFACE}" stroke="{BORDER}" stroke-width="1.3"/>'
            f'<rect x="{px0 + 14:.1f}" y="{pill_y + 12}" width="26" height="3.5" rx="1.8" fill="{acc}"/>'
            + card.text(px0 + 14.0, pill_y + 42.0, val, "bricolage-800", 24, TEXT_PRIMARY)
            + card.text(px0 + 14.0, pill_y + 61.0, lbl, "mono", 10.5, TEXT_MUTED, letter_spacing=0.6)
        )

    if not STATIC_MODE:
        card.add_style(f"""
        .ring-spin {{
          transform-origin: {cx}px {cy}px;
          animation: spinRing 9s linear infinite;
        }}
        .pulse-dot {{
          transform-origin: center;
          transform-box: fill-box;
          animation: pulseDot 2.4s ease-in-out infinite;
        }}
        .cursor-blink {{
          animation: blinkCur 0.7s steps(2, start) infinite;
        }}
        .av-tile {{
          opacity: 0.92;
          transform-box: fill-box;
          transform-origin: center;
          animation: tileLoop 14s cubic-bezier(0.22, 1, 0.36, 1) both infinite;
        }}
        .av-photo {{
          opacity: 1;
          animation: photoLoop 14s ease-in-out infinite;
        }}
        .av-scan {{
          opacity: 0;
          animation: scanSweep 14s ease-in-out infinite;
        }}
        @keyframes spinRing {{
          from {{ transform: rotate(0deg); }}
          to {{ transform: rotate(360deg); }}
        }}
        @keyframes pulseDot {{
          0%, 100% {{ transform: scale(1); opacity: 1; }}
          50% {{ transform: scale(1.35); opacity: 0.65; }}
        }}
        @keyframes blinkCur {{
          0%, 100% {{ opacity: 1; }}
          50% {{ opacity: 0.15; }}
        }}
        @keyframes tileLoop {{
          0% {{ opacity: 0.92; transform: translate(var(--dx), var(--dy)) rotate(var(--r)) scale(0.55); }}
          8% {{ opacity: 0.98; }}
          20%, 29% {{ opacity: 1; transform: translate(0px, 0px) rotate(0deg) scale(1); }}
          33%, 72% {{ opacity: 0; transform: translate(0px, 0px) rotate(0deg) scale(1); }}
          77% {{ opacity: 1; transform: translate(0px, 0px) rotate(0deg) scale(1); }}
          92%, 100% {{ opacity: 0.92; transform: translate(var(--dx), var(--dy)) rotate(var(--r)) scale(0.55); }}
        }}
        @keyframes photoLoop {{
          0%, 22% {{ opacity: 0; }}
          30%, 74% {{ opacity: 1; }}
          80%, 100% {{ opacity: 0; }}
        }}
        @keyframes scanSweep {{
          0%, 34% {{ opacity: 0; transform: translateX(0px) skewX(-18deg); }}
          38% {{ opacity: 0.95; }}
          52% {{ opacity: 0.95; transform: translateX(310px) skewX(-18deg); }}
          56%, 100% {{ opacity: 0; transform: translateX(310px) skewX(-18deg); }}
        }}
        """)

    return card.build()


# ---------------------------------------------------------------------------
# Card 02: About Chat App
# ---------------------------------------------------------------------------

def render_about_chat(data: dict[str, Any], fonts: FontStore) -> str:
    # Build 8 alternating messages from 4 Q&A pairs
    pairs = data["about_chat"][:4]
    msgs: list[dict[str, Any]] = []
    for pair in pairs:
        msgs.append({"side": "left", "text": pair["q"]})
        msgs.append({"side": "right", "text": pair["a"]})

    # Pre-measure bubble sizes & positions so nothing ever overlaps
    y_cursor = 96.0
    max_bubble_w = 620.0
    font_sz = 14.5
    line_h = 20.0
    laid_out: list[dict[str, Any]] = []
    for m in msgs:
        lines = fonts.wrap(m["text"], "bricolage-500", font_sz, max_bubble_w - 36.0, max_lines=2)
        tw = max(fonts.measure(ln, "bricolage-500", font_sz) for ln in lines)
        bw = max(140.0, tw + 36.0)
        bh = 20.0 + len(lines) * line_h
        bx = 36.0 if m["side"] == "left" else (1244.0 - bw)
        laid_out.append({
            **m,
            "lines": lines,
            "x": bx,
            "y": y_cursor,
            "w": bw,
            "h": bh,
        })
        y_cursor += bh + 12.0

    total_h = max(540, int(y_cursor + 18))
    card = SvgCard(1280, total_h, fonts)

    card.add_def(
        '<clipPath id="mini-av-clip"><circle cx="52" cy="38" r="20"/></clipPath>'
    )
    # Chat header bar
    card.add(
        f'<path d="M 18 1 L 1262 1 Q 1279 1 1279 18 L 1279 74 L 1 74 L 1 18 Q 1 1 18 1 Z" fill="{BG_SURFACE}"/>'
        f'<line x1="1" y1="74" x2="1279" y2="74" stroke="{BORDER}" stroke-width="1.5"/>'
        f'<g clip-path="url(#mini-av-clip)">'
        f'<image href="{data["avatar_uri"]}" x="32" y="18" width="40" height="40" preserveAspectRatio="xMidYMid slice"/>'
        f'</g>'
        f'<circle cx="67" cy="52" r="5.5" fill="{SAGE}" stroke="{BG_SURFACE}" stroke-width="2"/>'
        + card.text(86, 35, data["name"], "bricolage-700", 17, TEXT_PRIMARY)
        + card.text(86, 55, "online · usually replies in a commit", "mono", 12, SAGE)
    )
    # Right header pill
    pill_label = f"@{data['username']} // about.chat"
    pw = fonts.measure(pill_label, "mono", 12) + 26
    card.add(
        f'<rect x="{1244 - pw:.1f}" y="23" width="{pw:.1f}" height="30" rx="15" '
        f'fill="{BG_ELEVATED}" stroke="{BORDER}" stroke-width="1"/>'
        + card.text(1244 - pw / 2.0, 42, pill_label, "mono", 12, TEXT_MUTED, anchor="middle")
    )

    # Render each bubble + its preceding typing indicator
    loop_dur = 22.0
    step_s = 2.15  # 8 * 2.15 = 17.2s reveal, hold until 20.5s, fade out to 22s

    for idx, m in enumerate(laid_out):
        is_left = m["side"] == "left"
        fill = BG_ELEVATED if is_left else TANGERINE
        stroke = BORDER if is_left else TANGERINE
        txt_col = TEXT_PRIMARY if is_left else BG_CARD
        rx_corner = 16.0
        # Chat bubble with crisp directional tail corner
        x, y, w, h = m["x"], m["y"], m["w"], m["h"]

        text_elems = "".join(
            card.text(x + 18.0, y + 24.0 + li * line_h, ln, "bricolage-500", font_sz, txt_col)
            for li, ln in enumerate(m["lines"])
        )

        if STATIC_MODE:
            card.add(
                f'<g><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx_corner}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>{text_elems}</g>'
            )
            continue

        t_typ_in = idx * step_s
        t_typ_out = t_typ_in + 0.95
        t_msg_in = t_typ_out + 0.1
        t_hold = 20.4
        t_fade = 21.6

        # Typing indicator pill at same vertical slot
        tw_ind = 64.0
        tx_ind = 36.0 if is_left else (1244.0 - tw_ind)
        ty_ind = y + (h - 32.0) / 2.0
        dot_fill = TEXT_MUTED if is_left else BG_CARD

        p_ti = (t_typ_in / loop_dur) * 100.0
        p_t1 = ((t_typ_in + 0.16) / loop_dur) * 100.0
        p_t2 = ((t_typ_out - 0.12) / loop_dur) * 100.0
        p_to = (t_typ_out / loop_dur) * 100.0

        p_mi = (t_msg_in / loop_dur) * 100.0
        p_m1 = ((t_msg_in + 0.35) / loop_dur) * 100.0
        p_mh = (t_hold / loop_dur) * 100.0
        p_mf = (t_fade / loop_dur) * 100.0

        card.add_style(f"""
        .typ-{idx} {{
          opacity: 0;
          animation: typAnim{idx} {loop_dur}s ease-in-out infinite;
        }}
        .msg-{idx} {{
          opacity: 1;
          transform-box: fill-box;
          transform-origin: {'left' if is_left else 'right'} center;
          animation: msgAnim{idx} {loop_dur}s cubic-bezier(0.22, 1, 0.36, 1) infinite;
        }}
        @keyframes typAnim{idx} {{
          0%, {p_ti:.2f}% {{ opacity: 0; }}
          {p_t1:.2f}%, {p_t2:.2f}% {{ opacity: 1; }}
          {p_to:.2f}%, 100% {{ opacity: 0; }}
        }}
        @keyframes msgAnim{idx} {{
          0%, {p_mi:.2f}% {{ opacity: 0; transform: translateY(10px) scale(0.95); }}
          {p_m1:.2f}%, {p_mh:.2f}% {{ opacity: 1; transform: translateY(0px) scale(1); }}
          {p_mf:.2f}%, 100% {{ opacity: 0; transform: translateY(-4px) scale(0.98); }}
        }}
        """)

        card.add(
            f'<g class="typ-{idx} anim-only">'
            f'<rect x="{tx_ind:.1f}" y="{ty_ind:.1f}" width="{tw_ind}" height="32" rx="16" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
            f'<circle class="tdot d1" cx="{tx_ind + 20:.1f}" cy="{ty_ind + 16:.1f}" r="3.6" fill="{dot_fill}"/>'
            f'<circle class="tdot d2" cx="{tx_ind + 32:.1f}" cy="{ty_ind + 16:.1f}" r="3.6" fill="{dot_fill}"/>'
            f'<circle class="tdot d3" cx="{tx_ind + 44:.1f}" cy="{ty_ind + 16:.1f}" r="3.6" fill="{dot_fill}"/>'
            f'</g>'
        )
        card.add(
            f'<g class="msg-{idx}">'
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx_corner}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
            f'{text_elems}</g>'
        )

    if not STATIC_MODE:
        card.add_style("""
        .tdot { animation: dotBounce 0.75s ease-in-out infinite; }
        .tdot.d2 { animation-delay: 0.14s; }
        .tdot.d3 { animation-delay: 0.28s; }
        @keyframes dotBounce {
          0%, 100% { transform: translateY(0px); opacity: 0.45; }
          50% { transform: translateY(-4.5px); opacity: 1; }
        }
        """)

    return card.build()


# ---------------------------------------------------------------------------
# Card 03: Tech Stack (36 tools on 3 tilted 3D rings)
# ---------------------------------------------------------------------------

def render_tech_stack(data: dict[str, Any], icons: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(1280, 470, fonts)

    card.add_def(
        f'<radialGradient id="cream-ball" cx="34%" cy="28%" r="68%">'
        f'  <stop offset="0%" stop-color="#FFFFFF"/>'
        f'  <stop offset="55%" stop-color="#EFE7DA"/>'
        f'  <stop offset="86%" stop-color="#CEC4B5"/>'
        f'  <stop offset="100%" stop-color="#B7AD9E"/>'
        f'</radialGradient>'
        f'<radialGradient id="ball-shadow" cx="50%" cy="50%" r="50%">'
        f'  <stop offset="0%" stop-color="#000000" stop-opacity="0.55"/>'
        f'  <stop offset="100%" stop-color="#000000" stop-opacity="0"/>'
        f'</radialGradient>'
        f'<radialGradient id="hub-grad" cx="38%" cy="32%" r="68%">'
        f'  <stop offset="0%" stop-color="#292D34"/>'
        f'  <stop offset="70%" stop-color="#15171B"/>'
        f'  <stop offset="100%" stop-color="#0C0D10"/>'
        f'</radialGradient>'
    )

    # Header
    card.add(card.text(42, 46, "TECH STACK · 36 TOOLS", "mono", 12, TANGERINE, letter_spacing=1.3))
    card.add(card.text(42, 78, "Orbiting Toolkit", "bricolage-700", 28, TEXT_PRIMARY))
    card.add(card.text(1238, 74, "3 tilted rings · alternate rotation", "mono", 12, TEXT_MUTED, anchor="end"))

    rings = data["tech_rings"][:3]
    centers = [226.0, 640.0, 1054.0]
    cy = 278.0
    rx = 166.0
    ry = 62.0
    tilts = [-11.0, 10.0, -11.0]

    for r_idx, ring in enumerate(rings):
        rcx = centers[r_idx]
        color = ring["color"]
        direction = ring["direction"]
        tilt = tilts[r_idx]
        items = (ring["items"] * 2)[:12]

        # Ring title in small coloured mono text above each ring
        card.add(card.text(rcx, 128, ring["title"], "mono", 13, color, anchor="middle", letter_spacing=1.1))

        # Back/front clip paths in tilted ring local space (center at 0,0)
        card.add_def(
            f'<clipPath id="ring-back-{r_idx}"><rect x="-260" y="-180" width="520" height="180"/></clipPath>'
            f'<clipPath id="ring-front-{r_idx}"><rect x="-260" y="0" width="520" height="180"/></clipPath>'
        )

        # Build the 12 orbiting items
        samples = 24
        dur = 20.0
        back_nodes: list[str] = []
        front_nodes: list[str] = []

        for i, slug in enumerate(items):
            icon = icons.get(slug) or icons["github"]
            brand_col = ensure_contrast_on_cream(icon["hex"])
            theta0 = (2.0 * math.pi * i) / 12.0

            def build_ball(theta: float, animated: bool) -> str:
                if not animated:
                    x = rx * math.cos(theta)
                    y = ry * math.sin(theta)
                    depth = (math.sin(theta) + 1.0) / 2.0
                    sc = 0.64 + 0.46 * depth
                    op = 0.42 + 0.58 * depth
                    return (
                        f'<g transform="translate({x:.2f} {y:.2f})" opacity="{op:.2f}">'
                        f'<g transform="scale({sc:.3f})">'
                        f'<ellipse cx="0" cy="23" rx="16" ry="5" fill="url(#ball-shadow)"/>'
                        f'<circle cx="0" cy="0" r="19" fill="url(#cream-ball)"/>'
                        f'<circle cx="0" cy="0" r="19" fill="none" stroke="#8E8476" stroke-width="0.9" opacity="0.55"/>'
                        f'<ellipse cx="-6" cy="-7" rx="6.5" ry="3.5" transform="rotate(-24 -6 -7)" fill="#FFFFFF" opacity="0.8"/>'
                        f'<g transform="translate(-10.5 -10.5) scale(0.875)"><path d="{icon["path"]}" fill="{brand_col}"/></g>'
                        f'</g></g>'
                    )

                kt_list: list[str] = []
                tr_list: list[str] = []
                sc_list: list[str] = []
                op_list: list[str] = []
                for s in range(samples + 1):
                    frac = s / samples
                    th = theta + direction * 2.0 * math.pi * frac
                    x = rx * math.cos(th)
                    y = ry * math.sin(th)
                    depth = (math.sin(th) + 1.0) / 2.0
                    sc = 0.64 + 0.46 * depth
                    op = 0.42 + 0.58 * depth
                    kt_list.append(f"{frac:.4f}")
                    tr_list.append(f"{x:.1f} {y:.1f}")
                    sc_list.append(f"{sc:.3f}")
                    op_list.append(f"{op:.2f}")

                kt_s = ";".join(kt_list)
                tr_s = ";".join(tr_list)
                sc_s = ";".join(sc_list)
                op_s = ";".join(op_list)
                return (
                    f'<g>'
                    f'<animateTransform attributeName="transform" type="translate" values="{tr_s}" keyTimes="{kt_s}" dur="{dur}s" repeatCount="indefinite"/>'
                    f'<animate attributeName="opacity" values="{op_s}" keyTimes="{kt_s}" dur="{dur}s" repeatCount="indefinite"/>'
                    f'<g>'
                    f'<animateTransform attributeName="transform" type="scale" values="{sc_s}" keyTimes="{kt_s}" dur="{dur}s" repeatCount="indefinite"/>'
                    f'<ellipse cx="0" cy="23" rx="16" ry="5" fill="url(#ball-shadow)"/>'
                    f'<circle cx="0" cy="0" r="19" fill="url(#cream-ball)"/>'
                    f'<circle cx="0" cy="0" r="19" fill="none" stroke="#8E8476" stroke-width="0.9" opacity="0.55"/>'
                    f'<ellipse cx="-6" cy="-7" rx="6.5" ry="3.5" transform="rotate(-24 -6 -7)" fill="#FFFFFF" opacity="0.8"/>'
                    f'<g transform="translate(-10.5 -10.5) scale(0.875)"><path d="{icon["path"]}" fill="{brand_col}"/></g>'
                    f'</g></g>'
                )

            if STATIC_MODE:
                node = build_ball(theta0, animated=False)
                if math.sin(theta0) < 0:
                    back_nodes.append(node)
                else:
                    front_nodes.append(node)
            else:
                node_anim = build_ball(theta0, animated=True)
                back_nodes.append(node_anim)
                front_nodes.append(node_anim)

        # Back half ellipse track + back clipped items -> central 3D planetary hub -> front half ellipse track + front clipped items
        back_arc = f'<path d="M -{rx} 0 A {rx} {ry} 0 0 1 {rx} 0" fill="none" stroke="{BORDER}" stroke-width="1.5" stroke-dasharray="4 5"/>'
        front_arc = f'<path d="M -{rx} 0 A {rx} {ry} 0 0 0 {rx} 0" fill="none" stroke="{color}" stroke-width="1.8" opacity="0.55"/>'
        hub = (
            f'<g transform="rotate({-tilt})">'
            f'<circle cx="0" cy="0" r="46" fill="url(#hub-grad)" stroke="{color}" stroke-width="1.6" stroke-opacity="0.65"/>'
            f'<circle cx="0" cy="0" r="36" fill="none" stroke="{BORDER}" stroke-width="1" stroke-dasharray="3 4"/>'
            + card.text(0, -2, "12", "bricolage-800", 22, color, anchor="middle")
            + card.text(0, 15, "TOOLS", "mono", 9.5, TEXT_MUTED, anchor="middle", letter_spacing=1.2)
            + "</g>"
        )

        if STATIC_MODE:
            card.add(
                f'<g transform="translate({rcx} {cy}) rotate({tilt})">'
                f'{back_arc}'
                f'<g clip-path="url(#ring-back-{r_idx})">{"".join(back_nodes)}</g>'
                f'{hub}'
                f'{front_arc}'
                f'<g clip-path="url(#ring-front-{r_idx})">{"".join(front_nodes)}</g>'
                f'</g>'
            )
        else:
            # Animated layer + reduced-motion static layer
            static_back = []
            static_front = []
            for i, slug in enumerate(items):
                icon = icons.get(slug) or icons["github"]
                brand_col = ensure_contrast_on_cream(icon["hex"])
                th0 = (2.0 * math.pi * i) / 12.0
                x = rx * math.cos(th0)
                y = ry * math.sin(th0)
                depth = (math.sin(th0) + 1.0) / 2.0
                sc = 0.64 + 0.46 * depth
                op = 0.42 + 0.58 * depth
                ball = (
                    f'<g transform="translate({x:.2f} {y:.2f})" opacity="{op:.2f}"><g transform="scale({sc:.3f})">'
                    f'<ellipse cx="0" cy="23" rx="16" ry="5" fill="url(#ball-shadow)"/>'
                    f'<circle cx="0" cy="0" r="19" fill="url(#cream-ball)"/>'
                    f'<circle cx="0" cy="0" r="19" fill="none" stroke="#8E8476" stroke-width="0.9" opacity="0.55"/>'
                    f'<ellipse cx="-6" cy="-7" rx="6.5" ry="3.5" transform="rotate(-24 -6 -7)" fill="#FFFFFF" opacity="0.8"/>'
                    f'<g transform="translate(-10.5 -10.5) scale(0.875)"><path d="{icon["path"]}" fill="{brand_col}"/></g>'
                    f'</g></g>'
                )
                if math.sin(th0) < 0:
                    static_back.append(ball)
                else:
                    static_front.append(ball)

            card.add(
                f'<g class="anim-only" transform="translate({rcx} {cy}) rotate({tilt})">'
                f'{back_arc}'
                f'<g clip-path="url(#ring-back-{r_idx})">{"".join(back_nodes)}</g>'
                f'{hub}'
                f'{front_arc}'
                f'<g clip-path="url(#ring-front-{r_idx})">{"".join(front_nodes)}</g>'
                f'</g>'
                f'<g class="reduced-only" transform="translate({rcx} {cy}) rotate({tilt})">'
                f'{back_arc}'
                f'<g>{"".join(static_back)}</g>'
                f'{hub}'
                f'{front_arc}'
                f'<g>{"".join(static_front)}</g>'
                f'</g>'
            )

        # Bottom subtle count/legend line under each ring
        sample_names = " · ".join((icons.get(s, {}).get("title") or s) for s in items[:4])
        card.add(card.text(rcx, 422, f"{sample_names} · +8", "mono", 10.5, TEXT_MUTED, anchor="middle"))

    return card.build()


# ---------------------------------------------------------------------------
# Card 04a: GitHub Stats (630 x 360)
# ---------------------------------------------------------------------------

def render_stats_half(data: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(630, 360, fonts)
    st = data["stats"]

    card.add(card.text(30, 42, "GITHUB METRICS", "mono", 11.5, TANGERINE, letter_spacing=1.2))
    card.add(card.text(30, 72, "GitHub Stats", "bricolage-700", 26, TEXT_PRIMARY))

    metrics = [
        ("Commits", st["commits"], TANGERINE),
        ("PRs", st["prs"], BUTTER),
        ("Issues", st["issues"], SAGE),
        ("Stars", st["stars"], BLUSH),
        ("Contrib", st["contributed"], "#E39B6D"),
    ]

    # Log-scaled heights so small & large metrics are visually balanced
    logs = [math.log10(max(1, v) + 1) for _, v, _ in metrics]
    max_log = max(logs) if logs else 1.0

    floor_y = 296.0
    card.add(f'<line x1="28" y1="{floor_y + 6}" x2="410" y2="{floor_y + 6}" stroke="{BORDER}" stroke-width="1.2"/>')

    bar_w = 34.0
    dx_iso = 14.0
    dy_iso = -10.0

    for idx, (label, val, col) in enumerate(metrics):
        bx = 44.0 + idx * 72.0
        h = 34.0 + (logs[idx] / max_log) * 145.0
        top_y = floor_y - h
        col_top = tint_color(col, 0.34)
        col_side = shade_color(col, 0.36)

        # Isometric 3D prism: front face, right side face, top diamond face
        front = f"M {bx:.1f} {top_y:.1f} L {bx + bar_w:.1f} {top_y:.1f} L {bx + bar_w:.1f} {floor_y:.1f} L {bx:.1f} {floor_y:.1f} Z"
        side = (
            f"M {bx + bar_w:.1f} {top_y:.1f} L {bx + bar_w + dx_iso:.1f} {top_y + dy_iso:.1f} "
            f"L {bx + bar_w + dx_iso:.1f} {floor_y + dy_iso:.1f} L {bx + bar_w:.1f} {floor_y:.1f} Z"
        )
        top_face = (
            f"M {bx:.1f} {top_y:.1f} L {bx + dx_iso:.1f} {top_y + dy_iso:.1f} "
            f"L {bx + bar_w + dx_iso:.1f} {top_y + dy_iso:.1f} L {bx + bar_w:.1f} {top_y:.1f} Z"
        )

        bar_cls = f"bar-grow bar-{idx}" if not STATIC_MODE else ""
        val_cls = f"val-pop val-{idx}" if not STATIC_MODE else ""

        card.add(
            f'<g class="{bar_cls}" style="transform-origin:{bx + bar_w / 2:.1f}px {floor_y:.1f}px">'
            f'<path d="{side}" fill="{col_side}"/>'
            f'<path d="{front}" fill="{col}"/>'
            f'<path d="{top_face}" fill="{col_top}"/>'
            f'</g>'
        )
        card.add(
            f'<g class="{val_cls}">'
            + card.text(bx + bar_w / 2.0 + 6.0, top_y - 16.0, fmt_num(val), "bricolage-700", 13.5, TEXT_PRIMARY, anchor="middle")
            + "</g>"
        )
        card.add(card.text(bx + bar_w / 2.0 + 4.0, floor_y + 26.0, label, "mono", 11, TEXT_MUTED, anchor="middle"))

        if not STATIC_MODE:
            delay = idx * 0.14
            card.add_style(f"""
            .bar-{idx} {{ animation: barGrow 8s cubic-bezier(0.22, 1, 0.36, 1) {delay:.2f}s infinite; }}
            .val-{idx} {{ animation: valPop 8s ease-out {delay:.2f}s infinite; }}
            """)

    # Gold 3D rank coin on right (S, A+, A, A-, B+, B)
    score = (
        min(st["commits"], 2500) * 0.025
        + min(st["stars"], 500) * 0.09
        + min(st["prs"], 150) * 0.18
        + min(st["followers"], 400) * 0.06
        + min(st["repos"], 60) * 0.25
    )
    if score >= 95:
        rank = "S"
    elif score >= 75:
        rank = "A+"
    elif score >= 55:
        rank = "A"
    elif score >= 38:
        rank = "A-"
    elif score >= 22:
        rank = "B+"
    else:
        rank = "B"

    coin_cx, coin_cy = 514.0, 186.0
    card.add_def(
        '<linearGradient id="gold-rim" x1="0%" y1="0%" x2="100%" y2="100%">'
        '  <stop offset="0%" stop-color="#FFF5C4"/>'
        '  <stop offset="45%" stop-color="#FFD45C"/>'
        '  <stop offset="85%" stop-color="#B87A14"/>'
        '  <stop offset="100%" stop-color="#754907"/>'
        '</linearGradient>'
        '<radialGradient id="gold-face" cx="35%" cy="30%" r="70%">'
        '  <stop offset="0%" stop-color="#FFF7D1"/>'
        '  <stop offset="55%" stop-color="#FFD45C"/>'
        '  <stop offset="100%" stop-color="#C98818"/>'
        '</radialGradient>'
    )
    card.add(
        f'<ellipse cx="{coin_cx}" cy="{coin_cy + 86}" rx="54" ry="9" fill="#000000" opacity="0.45"/>'
        f'<g class="{"coin-flip" if not STATIC_MODE else ""}" style="transform-origin:{coin_cx}px {coin_cy}px">'
        f'<circle cx="{coin_cx}" cy="{coin_cy}" r="68" fill="url(#gold-rim)"/>'
        f'<circle cx="{coin_cx}" cy="{coin_cy}" r="59" fill="url(#gold-face)" stroke="#754907" stroke-width="1.5"/>'
        f'<circle cx="{coin_cx}" cy="{coin_cy}" r="51" fill="none" stroke="#FFF4BE" stroke-width="1.2" stroke-dasharray="4 3" opacity="0.7"/>'
        + card.text(coin_cx, coin_cy + 16, rank, "bricolage-800", 50, "#2B1B04", anchor="middle")
        + "</g>"
    )
    card.add(card.text(coin_cx, 304, "DEV RANK", "mono", 11, BUTTER, anchor="middle", letter_spacing=1.2))
    card.add(card.text(coin_cx, 324, f"Score {int(min(100, score))}/100", "mono", 11, TEXT_MUTED, anchor="middle"))

    if not STATIC_MODE:
        card.add_style("""
        .coin-flip { animation: coinFlip 6s ease-in-out infinite; }
        @keyframes coinFlip {
          0%, 72% { transform: scaleX(1); }
          82% { transform: scaleX(0.06); }
          92%, 100% { transform: scaleX(1); }
        }
        @keyframes barGrow {
          0% { transform: scaleY(0.18); opacity: 0.85; }
          14%, 86% { transform: scaleY(1); opacity: 1; }
          96%, 100% { transform: scaleY(0.18); opacity: 0.85; }
        }
        @keyframes valPop {
          0%, 8% { opacity: 0.35; transform: translateY(6px); }
          18%, 84% { opacity: 1; transform: translateY(0px); }
          94%, 100% { opacity: 0.35; transform: translateY(6px); }
        }
        """)

    return card.build()


# ---------------------------------------------------------------------------
# Card 04b: Most Used Languages (630 x 360)
# ---------------------------------------------------------------------------

def render_languages_half(data: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(630, 360, fonts)
    langs = data["languages"][:5]

    card.add(card.text(30, 42, "CODEBASE MIX", "mono", 11.5, SAGE, letter_spacing=1.2))
    card.add(card.text(30, 72, "Most Used Languages", "bricolage-700", 26, TEXT_PRIMARY))

    cx, cy = 180.0, 198.0
    rx, ry = 120.0, 74.0
    irx, iry = 62.0, 38.0
    dz = 22.0

    # Build slices starting from -60 deg so top language is front-and-center/prominent
    slices: list[dict[str, Any]] = []
    cur_deg = 25.0
    for idx, lg in enumerate(langs):
        span = max(8.0, (lg["pct"] / 100.0) * 360.0)
        slices.append({
            **lg,
            "idx": idx,
            "a0": cur_deg,
            "a1": cur_deg + span,
        })
        cur_deg += span

    def pt(a_deg: float, r_x: float, r_y: float, z_off: float = 0.0) -> tuple[float, float]:
        rad = math.radians(a_deg)
        return cx + r_x * math.cos(rad), cy + r_y * math.sin(rad) + z_off

    def donut_top_path(a0: float, a1: float, z_off: float = 0.0) -> str:
        if (a1 - a0) >= 359.5:
            return (
                f"M {cx - rx:.2f} {cy + z_off:.2f} "
                f"A {rx} {ry} 0 1 0 {cx + rx:.2f} {cy + z_off:.2f} "
                f"A {rx} {ry} 0 1 0 {cx - rx:.2f} {cy + z_off:.2f} Z "
                f"M {cx - irx:.2f} {cy + z_off:.2f} "
                f"A {irx} {iry} 0 1 1 {cx + irx:.2f} {cy + z_off:.2f} "
                f"A {irx} {iry} 0 1 1 {cx - irx:.2f} {cy + z_off:.2f} Z"
            )
        large = 1 if (a1 - a0) > 180 else 0
        ox0, oy0 = pt(a0, rx, ry, z_off)
        ox1, oy1 = pt(a1, rx, ry, z_off)
        ix1, iy1 = pt(a1, irx, iry, z_off)
        ix0, iy0 = pt(a0, irx, iry, z_off)
        return (
            f"M {ox0:.2f} {oy0:.2f} "
            f"A {rx} {ry} 0 {large} 1 {ox1:.2f} {oy1:.2f} "
            f"L {ix1:.2f} {iy1:.2f} "
            f"A {irx} {iry} 0 {large} 0 {ix0:.2f} {iy0:.2f} Z"
        )

    def wall_arc(a0: float, a1: float, r_x: float, r_y: float, sweep: int) -> str:
        # Clamp span into sub-arcs so arc flags stay accurate
        x0, y0 = pt(a0, r_x, r_y, 0.0)
        x1, y1 = pt(a1, r_x, r_y, 0.0)
        xb1, yb1 = pt(a1, r_x, r_y, dz)
        xb0, yb0 = pt(a0, r_x, r_y, dz)
        large = 1 if abs(a1 - a0) > 180 else 0
        return (
            f"M {x0:.2f} {y0:.2f} "
            f"A {r_x} {r_y} 0 {large} {sweep} {x1:.2f} {y1:.2f} "
            f"L {xb1:.2f} {yb1:.2f} "
            f"A {r_x} {r_y} 0 {large} {1 - sweep} {xb0:.2f} {yb0:.2f} Z"
        )

    def intersect_intervals(a0: float, a1: float, b0: float, b1: float) -> list[tuple[float, float]]:
        res: list[tuple[float, float]] = []
        for shift in (-360.0, 0.0, 360.0):
            s0 = max(a0, b0 + shift)
            s1 = min(a1, b1 + shift)
            if s1 - s0 > 0.5:
                res.append((s0, s1))
        return res

    # Painter order: draw slices sorted by midpoint y (back to front)
    def mid_y(sl: dict[str, Any]) -> float:
        return math.sin(math.radians((sl["a0"] + sl["a1"]) / 2.0))

    for sl in sorted(slices, key=mid_y):
        a0, a1 = sl["a0"], sl["a1"]
        col = sl["color"]
        wall_col = shade_color(col, 0.40)
        inner_col = shade_color(col, 0.54)

        parts: list[str] = []
        # Inner hole front-facing wall (top half of hole: angles 180..360 where sin < 0)
        for s0, s1 in intersect_intervals(a0, a1, 180.0, 360.0):
            parts.append(f'<path d="{wall_arc(s0, s1, irx, iry, 1)}" fill="{inner_col}"/>')
        # Outer front wall (bottom half: angles 0..180 where sin > 0)
        for s0, s1 in intersect_intervals(a0, a1, 0.0, 180.0):
            parts.append(f'<path d="{wall_arc(s0, s1, rx, ry, 1)}" fill="{wall_col}"/>')
        # Top cap
        parts.append(f'<path d="{donut_top_path(a0, a1)}" fill="{col}" fill-rule="evenodd" stroke="{BG_CARD}" stroke-width="1.2"/>')

        cls = f"slice-{sl['idx']}" if not STATIC_MODE else ""
        if STATIC_MODE and sl["idx"] == 0:
            card.add(f'<g transform="translate(0 -9)">{"".join(parts)}</g>')
        else:
            card.add(f'<g class="{cls}">{"".join(parts)}</g>')

        if not STATIC_MODE:
            delay = sl["idx"] * 0.14
            if sl["idx"] == 0:
                card.add_style(f"""
                .slice-0 {{ animation: topSliceLift 9s cubic-bezier(0.22, 1, 0.36, 1) infinite; }}
                @keyframes topSliceLift {{
                  0% {{ opacity: 0.88; transform: translateY(-22px); }}
                  12%, 24% {{ opacity: 1; transform: translateY(0px); }}
                  34%, 72% {{ opacity: 1; transform: translateY(-11px); }}
                  84%, 92% {{ opacity: 1; transform: translateY(0px); }}
                  97%, 100% {{ opacity: 0.88; transform: translateY(-22px); }}
                }}
                """)
            else:
                card.add_style(f"""
                .slice-{sl['idx']} {{ animation: sliceDrop 9s cubic-bezier(0.22, 1, 0.36, 1) {delay:.2f}s infinite; }}
                """)

    if not STATIC_MODE:
        card.add_style("""
        @keyframes sliceDrop {
          0% { opacity: 0.88; transform: translateY(-20px); }
          14%, 88% { opacity: 1; transform: translateY(0px); }
          96%, 100% { opacity: 0.88; transform: translateY(-20px); }
        }
        """)

    # Center label inside donut
    if langs:
        card.add(card.text(cx, cy - 1, langs[0]["name"], "bricolage-700", 12.5, TEXT_PRIMARY, anchor="middle"))
        card.add(card.text(cx, cy + 15, f"{langs[0]['pct']:.1f}%", "mono", 10.5, langs[0]["color"], anchor="middle"))

    # Percentage legend on right
    lx = 342.0
    ly0 = 114.0
    for idx, lg in enumerate(langs):
        ly = ly0 + idx * 44.0
        bar_max = 248.0
        fill_w = max(8.0, (lg["pct"] / 100.0) * bar_max)
        card.add(
            f'<circle cx="{lx + 6:.1f}" cy="{ly - 4:.1f}" r="5.5" fill="{lg["color"]}"/>'
            + card.text(lx + 19.0, ly, lg["name"], "bricolage-700", 14.5, TEXT_PRIMARY)
            + card.text(594.0, ly, f"{lg['pct']:.1f}%", "mono", 13, lg["color"], anchor="end")
            + f'<rect x="{lx:.1f}" y="{ly + 10:.1f}" width="{bar_max}" height="6" rx="3" fill="{BG_ELEVATED}"/>'
            + f'<rect x="{lx:.1f}" y="{ly + 10:.1f}" width="{fill_w:.1f}" height="6" rx="3" fill="{lg["color"]}"/>'
        )

    return card.build()


# ---------------------------------------------------------------------------
# Card 05: Streak Card (1280 x 220)
# ---------------------------------------------------------------------------

def render_streak(data: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(1280, 232, fonts)
    st = data["stats"]
    sr = data["streaks"]

    # Two vertical dividers splitting into 3 zones
    card.add(
        f'<line x1="426" y1="30" x2="426" y2="202" stroke="{BORDER}" stroke-width="1.5"/>'
        f'<line x1="854" y1="30" x2="854" y2="202" stroke="{BORDER}" stroke-width="1.5"/>'
    )

    # Zone 1: Total Contributions
    card.add(card.text(213, 54, "TOTAL CONTRIBUTIONS", "mono", 12, TEXT_MUTED, anchor="middle", letter_spacing=1.2))
    card.add(card.text(213, 126, fmt_num(st["total_contribs"]), "bricolage-800", 52, TEXT_PRIMARY, anchor="middle"))
    card.add(
        card.text(
            213, 172,
            f"{fmt_date_short(sr['total_start'])} – {fmt_date_short(sr['total_end'])}",
            "mono", 12, TEXT_MUTED, anchor="middle",
        )
    )

    # Zone 2: Current Streak with animated flame & progress ring
    ccx, ccy = 640.0, 94.0
    ring_r = 58.0
    circ = 2.0 * math.pi * ring_r
    progress = min(1.0, sr["current"] / max(30.0, float(sr["longest"] or 30)))
    dash_target = circ * (1.0 - max(0.18, progress))

    card.add_def(
        f'<linearGradient id="streak-ring-grad" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'  <stop offset="0%" stop-color="{TANGERINE}"/>'
        f'  <stop offset="100%" stop-color="{BUTTER}"/>'
        f'</linearGradient>'
    )
    card.add(
        f'<circle cx="{ccx}" cy="{ccy}" r="{ring_r}" fill="none" stroke="{BG_ELEVATED}" stroke-width="7"/>'
        f'<circle class="{"streak-ring" if not STATIC_MODE else ""}" cx="{ccx}" cy="{ccy}" r="{ring_r}" '
        f'fill="none" stroke="url(#streak-ring-grad)" stroke-width="7" stroke-linecap="round" '
        f'stroke-dasharray="{circ:.2f}" stroke-dashoffset="{dash_target:.2f}" '
        f'transform="rotate(-90 {ccx} {ccy})"/>'
    )
    # Animated flame right above current streak number
    flame_cls = ' class="flame-flicker"' if not STATIC_MODE else ""
    card.add(
        f'<g{flame_cls} transform="translate({ccx - 12:.1f} {ccy - 54:.1f})">'
        f'<path d="M12 1C12 1 19 7.2 19 13.8C19 17.8 15.9 21 12 21C8.1 21 5 17.8 5 13.8C5 10.6 7.1 7.6 8.6 6.2C8.6 8.3 10.1 9.4 10.1 9.4C10.1 9.4 9.5 5.2 12 1Z" fill="{TANGERINE}"/>'
        f'<path d="M12 8.2C12 8.2 15.6 11.4 15.6 14.8C15.6 17.2 14 19 12 19C10 19 8.4 17.2 8.4 14.8C8.4 13.1 9.5 11.6 10.4 10.8C10.5 12 11.2 12.6 11.2 12.6C11.2 12.6 11 10.2 12 8.2Z" fill="{BUTTER}"/>'
        f'</g>'
    )
    card.add(card.text(ccx, ccy + 18, str(sr["current"]), "bricolage-800", 42, TANGERINE, anchor="middle"))
    card.add(card.text(ccx, 178, "CURRENT STREAK (DAYS)", "mono", 11.5, TEXT_PRIMARY, anchor="middle", letter_spacing=1.0))
    card.add(
        card.text(
            ccx, 199,
            f"{fmt_date_compact(sr['current_start'])} – {fmt_date_compact(sr['current_end'])}",
            "mono", 11.5, TEXT_MUTED, anchor="middle",
        )
    )

    # Zone 3: Longest Streak
    card.add(card.text(1067, 54, "LONGEST STREAK", "mono", 12, TEXT_MUTED, anchor="middle", letter_spacing=1.2))
    card.add(card.text(1067, 126, f"{sr['longest']}d", "bricolage-800", 52, SAGE, anchor="middle"))
    card.add(
        card.text(
            1067, 172,
            f"{fmt_date_short(sr['longest_start'])} – {fmt_date_short(sr['longest_end'])}",
            "mono", 12, TEXT_MUTED, anchor="middle",
        )
    )

    if not STATIC_MODE:
        card.add_style(f"""
        .flame-flicker {{
          transform-box: fill-box;
          transform-origin: center bottom;
          animation: flameFlicker 1.4s ease-in-out infinite;
        }}
        .streak-ring {{
          animation: ringPulse 5s ease-in-out infinite;
        }}
        @keyframes flameFlicker {{
          0%, 100% {{ transform: translate({ccx - 12:.1f}px, {ccy - 54:.1f}px) scaleY(1) skewX(0deg); }}
          35% {{ transform: translate({ccx - 12:.1f}px, {ccy - 54:.1f}px) scaleY(1.1) skewX(-3deg); }}
          70% {{ transform: translate({ccx - 12:.1f}px, {ccy - 54:.1f}px) scaleY(0.94) skewX(3deg); }}
        }}
        @keyframes ringPulse {{
          0%, 100% {{ stroke-dashoffset: {dash_target:.2f}; }}
          50% {{ stroke-dashoffset: {max(12.0, dash_target - 18.0):.2f}; }}
        }}
        """)

    return card.build()


# ---------------------------------------------------------------------------
# Card 06: Contribution Tetris (1280 x 350)
# ---------------------------------------------------------------------------

def render_tetris(data: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(1280, 350, fonts)
    days = data["calendar_days"]
    max_c = max((d["count"] for d in days), default=1)

    # Group into 53 weeks (columns)
    weeks: list[list[dict[str, Any]]] = []
    for i in range(0, len(days), 7):
        weeks.append(days[i: i + 7])
    weeks = weeks[-53:]

    # Header
    card.add(card.text(40, 40, "CONTRIBUTION TETRIS · 53 WEEKS", "mono", 12, BUTTER, letter_spacing=1.2))
    card.add(card.text(40, 68, f"{fmt_num(data['stats']['total_contribs'])} contributions in the last year", "bricolage-700", 22, TEXT_PRIMARY))

    # Less-to-More legend at top-right
    leg_x = 1044.0
    card.add(card.text(leg_x - 8, 63, "Less", "mono", 11, TEXT_MUTED, anchor="end"))
    for li, hcol in enumerate(HEAT_SCALE):
        card.add(f'<rect x="{leg_x + li * 20:.1f}" y="50" width="15" height="15" rx="3.5" fill="{hcol}" stroke="{BORDER}" stroke-width="0.8"/>')
    card.add(card.text(leg_x + len(HEAT_SCALE) * 20 + 6, 63, "More", "mono", 11, TEXT_MUTED))

    # Grid geometry
    x0 = 78.0
    y0 = 132.0
    pitch = 21.8
    cell = 17.0
    rail_y = 94.0
    rail_x0 = x0
    rail_x1 = x0 + (len(weeks) - 1) * pitch + cell / 2.0

    # Weekday labels
    for wd_idx, wd_lbl in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        card.add(card.text(x0 - 12, y0 + wd_idx * pitch + 13, wd_lbl, "mono", 11, TEXT_MUTED, anchor="end"))

    # Month labels along top of grid (enforce >= 3 columns spacing so labels never overlap)
    last_month = ""
    last_month_col = -10
    for c_idx, wk in enumerate(weeks):
        if not wk:
            continue
        m_name = dt.date.fromisoformat(wk[0]["date"]).strftime("%b")
        if m_name != last_month and c_idx - last_month_col >= 3 and c_idx < len(weeks) - 2:
            card.add(card.text(x0 + c_idx * pitch, y0 - 10, m_name, "mono", 11, TEXT_MUTED))
            last_month = m_name
            last_month_col = c_idx

    # Gantry crane rail
    card.add(
        f'<line x1="{rail_x0 - 10}" y1="{rail_y}" x2="{rail_x1 + 18}" y2="{rail_y}" stroke="#2E323A" stroke-width="3" stroke-linecap="round"/>'
        f'<line x1="{rail_x0 - 10}" y1="{rail_y + 3}" x2="{rail_x1 + 18}" y2="{rail_y + 3}" stroke="{BUTTER}" stroke-width="1" stroke-dasharray="6 8" opacity="0.5"/>'
    )

    # Locate busiest day & today
    peak_day = None
    peak_pos = (0, 0)
    today_pos = (0, 0)
    mask_rects: list[str] = []
    col_groups: list[str] = []

    for c_idx, wk in enumerate(weeks):
        cx_col = x0 + c_idx * pitch
        cells_in_col: list[str] = []
        for d in wk:
            r_idx = d["weekday"]
            cy_cell = y0 + r_idx * pitch
            col = heat_color(d["count"], max_c)
            if peak_day is None or d["count"] > peak_day["count"]:
                peak_day = d
                peak_pos = (c_idx, r_idx)
            today_pos = (c_idx, r_idx)

            rect = f'<rect x="{cx_col:.1f}" y="{cy_cell:.1f}" width="{cell}" height="{cell}" rx="3.5" fill="{col}"/>'
            cells_in_col.append(rect)
            mask_rects.append(f'<rect x="{cx_col:.1f}" y="{cy_cell:.1f}" width="{cell}" height="{cell}" rx="3.5" fill="white"/>')

        if STATIC_MODE:
            col_groups.append(f'<g>{"".join(cells_in_col)}</g>')
        else:
            delay = c_idx * 0.14  # 53 * 0.14 = 7.42s out of 16s loop
            col_groups.append(
                f'<g class="tcol" style="animation-delay:{delay:.2f}s">{"".join(cells_in_col)}</g>'
            )

    card.add("<g>" + "".join(col_groups) + "</g>")

    # Today pulsing indicator
    tx = x0 + today_pos[0] * pitch + cell / 2.0
    ty = y0 + today_pos[1] * pitch + cell / 2.0
    card.add(
        f'<circle class="{"today-pulse" if not STATIC_MODE else ""}" cx="{tx:.1f}" cy="{ty:.1f}" r="{cell * 0.68:.1f}" '
        f'fill="none" stroke="{TANGERINE}" stroke-width="2"/>'
    )

    # Light sweep through the squares via mask
    if not STATIC_MODE:
        card.add_def(
            '<mask id="tetris-mask">' + "".join(mask_rects) + "</mask>"
            '<linearGradient id="tetris-sweep" x1="0%" y1="0%" x2="100%" y2="0%">'
            '  <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
            '  <stop offset="50%" stop-color="#FFF5C4" stop-opacity="0.55"/>'
            '  <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
            '</linearGradient>'
        )
        card.add(
            f'<g mask="url(#tetris-mask)" class="anim-only">'
            f'<rect class="grid-sweep" x="{x0 - 120}" y="{y0 - 10}" width="110" height="180" fill="url(#tetris-sweep)" transform="skewX(-18)"/>'
            f'</g>'
        )

    # Gantry crane (yellow trolley, cable, claw holding block)
    crane_x0 = x0 + cell / 2.0
    crane_span = (len(weeks) - 1) * pitch
    crane_svg = (
        f'<g transform="translate({crane_x0:.1f} {rail_y:.1f})">'
        f'<g class="{"crane-move" if not STATIC_MODE else ""}">'
        # Trolley body
        f'<rect x="-15" y="-12" width="30" height="14" rx="4" fill="{BUTTER}" stroke="{BG_CARD}" stroke-width="1.2"/>'
        f'<circle cx="-8" cy="-1" r="3" fill="{BG_CARD}"/>'
        f'<circle cx="8" cy="-1" r="3" fill="{BG_CARD}"/>'
        # Cable + claw
        f'<line x1="0" y1="2" x2="0" y2="20" stroke="{TEXT_MUTED}" stroke-width="1.8"/>'
        f'<path d="M -7 20 L 0 16 L 7 20 M -7 20 L -5 25 M 7 20 L 5 25" fill="none" stroke="{BUTTER}" stroke-width="1.8" stroke-linecap="round"/>'
        f'<rect x="-5" y="21" width="10" height="10" rx="2.5" fill="{SAGE}"/>'
        f'</g></g>'
    )
    if STATIC_MODE:
        card.add(
            f'<g transform="translate({crane_span:.1f} 0)">{crane_svg}</g>'
        )
    else:
        card.add(f'<g class="anim-only">{crane_svg}</g>')
        card.add(f'<g class="reduced-only" transform="translate({crane_span:.1f} 0)">{crane_svg}</g>')

    # Busiest day tooltip (clamped inside card)
    if peak_day:
        px_cell = x0 + peak_pos[0] * pitch + cell / 2.0
        py_cell = y0 + peak_pos[1] * pitch
        tip_txt = f"Peak: {peak_day['count']} contribs · {fmt_date_compact(peak_day['date'])}"
        tip_w = fonts.measure(tip_txt, "mono", 11) + 22
        tip_x = max(24.0, min(1256.0 - tip_w, px_cell - tip_w / 2.0))
        place_above = peak_pos[1] >= 3
        tip_y = (py_cell - 34.0) if place_above else (py_cell + cell + 12.0)
        card.add(
            f'<g class="{"peak-tip" if not STATIC_MODE else ""}">'
            f'<rect x="{tip_x:.1f}" y="{tip_y:.1f}" width="{tip_w:.1f}" height="24" rx="7" '
            f'fill="{BG_CARD}" stroke="{BUTTER}" stroke-width="1.3"/>'
            + card.text(tip_x + tip_w / 2.0, tip_y + 15.5, tip_txt, "mono", 11, BUTTER, anchor="middle")
            + "</g>"
        )

    # Bottom caption
    card.add(card.text(78, 318, "16s loop · gantry drops each week · today pulses in tangerine", "mono", 11, TEXT_MUTED))

    if not STATIC_MODE:
        card.add_style(f"""
        .tcol {{
          opacity: 1;
          transform-box: fill-box;
          transform-origin: center;
          animation: tetrisDrop 16s cubic-bezier(0.22, 1, 0.36, 1) infinite;
        }}
        .crane-move {{
          animation: craneSlide 16s linear infinite;
        }}
        .grid-sweep {{
          opacity: 0;
          animation: tetrisSweep 16s ease-in-out infinite;
        }}
        .peak-tip {{
          opacity: 1;
          animation: tipShow 16s ease-in-out infinite;
        }}
        .today-pulse {{
          transform-box: fill-box;
          transform-origin: center;
          animation: todayPulse 1.8s ease-in-out infinite;
        }}
        @keyframes tetrisDrop {{
          0% {{ opacity: 0; transform: translateY(-48px) scale(0.9); }}
          8% {{ opacity: 1; transform: translateY(3px) scale(1); }}
          11%, 82% {{ opacity: 1; transform: translateY(0px) scale(1); }}
          90% {{ opacity: 0.9; transform: scale(1.14); }}
          94%, 100% {{ opacity: 0; transform: scale(0.3); }}
        }}
        @keyframes craneSlide {{
          0% {{ transform: translateX(0px); }}
          49%, 82% {{ transform: translateX({crane_span:.1f}px); }}
          96%, 100% {{ transform: translateX(0px); }}
        }}
        @keyframes tetrisSweep {{
          0%, 54% {{ opacity: 0; transform: translateX(0px) skewX(-18deg); }}
          58% {{ opacity: 0.95; }}
          74% {{ opacity: 0.95; transform: translateX(1320px) skewX(-18deg); }}
          78%, 100% {{ opacity: 0; transform: translateX(1320px) skewX(-18deg); }}
        }}
        @keyframes tipShow {{
          0%, 52% {{ opacity: 0; transform: translateY(6px); }}
          58%, 81% {{ opacity: 1; transform: translateY(0px); }}
          86%, 100% {{ opacity: 0; transform: translateY(4px); }}
        }}
        @keyframes todayPulse {{
          0%, 100% {{ transform: scale(0.95); opacity: 0.95; }}
          50% {{ transform: scale(1.28); opacity: 0.35; }}
        }}
        """)

    return card.build()


# ---------------------------------------------------------------------------
# Card 07: Contribution Activity 3D Ribbon (Last 60 Days) (1280 x 360)
# ---------------------------------------------------------------------------

def render_activity_3d(data: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(1280, 360, fonts)
    days = data["calendar_days"][-60:]
    if not days:
        return card.build()

    vals = [d["count"] for d in days]
    max_v = max(max(vals), 1)
    avg_v = sum(vals) / len(vals)
    peak_idx = vals.index(max(vals))
    peak_day = days[peak_idx]

    card.add(card.text(40, 44, "CONTRIBUTION ACTIVITY · LAST 60 DAYS", "mono", 12, TANGERINE, letter_spacing=1.2))
    card.add(card.text(40, 74, "3D Activity Ribbon", "bricolage-700", 26, TEXT_PRIMARY))
    card.add(
        card.text(
            1240, 68,
            f"Peak: {peak_day['count']}/day ({fmt_date_compact(peak_day['date'])}) · Avg: {avg_v:.1f}/day",
            "mono", 12, TEXT_MUTED, anchor="end",
        )
    )

    # Isometric projection helpers
    # Baseline runs from left-front (x=82, y=306) to right-back (x=1150, y=258), depth (+34, -22)
    x_start, y_base_start = 82.0, 306.0
    dx_step = 18.2
    dy_step = -0.80
    dz_x, dz_y = 34.0, -22.0
    max_h = 122.0

    def pt_front(i: int, h: float) -> tuple[float, float]:
        return x_start + i * dx_step, y_base_start + i * dy_step - h

    def pt_back(i: int, h: float) -> tuple[float, float]:
        fx, fy = pt_front(i, h)
        return fx + dz_x, fy + dz_y

    # Isometric floor grid
    floor_lines: list[str] = []
    # Floor pad
    f0 = pt_front(0, 0)
    f1 = pt_front(len(days) - 1, 0)
    b1 = pt_back(len(days) - 1, 0)
    b0 = pt_back(0, 0)
    floor_lines.append(
        f'<polygon points="{f0[0]:.1f},{f0[1]:.1f} {f1[0]:.1f},{f1[1]:.1f} {b1[0]:.1f},{b1[1]:.1f} {b0[0]:.1f},{b0[1]:.1f}" '
        f'fill="#14161A" stroke="{BORDER}" stroke-width="1"/>'
    )
    for row in range(1, 4):
        t = row / 4.0
        lx = f0[0] + dz_x * t
        ly = f0[1] + dz_y * t
        rx = f1[0] + dz_x * t
        ry = f1[1] + dz_y * t
        floor_lines.append(f'<line x1="{lx:.1f}" y1="{ly:.1f}" x2="{rx:.1f}" y2="{ry:.1f}" stroke="{BORDER}" stroke-width="0.9" opacity="0.7"/>')
    for i in range(0, len(days), 5):
        pf = pt_front(i, 0)
        pb = pt_back(i, 0)
        floor_lines.append(f'<line x1="{pf[0]:.1f}" y1="{pf[1]:.1f}" x2="{pb[0]:.1f}" y2="{pb[1]:.1f}" stroke="{BORDER}" stroke-width="0.9" opacity="0.7"/>')
    card.add("<g>" + "".join(floor_lines) + "</g>")

    # Gradient for front extruded face
    card.add_def(
        f'<linearGradient id="ribbon-front" x1="0%" y1="0%" x2="0%" y2="100%">'
        f'  <stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.95"/>'
        f'  <stop offset="65%" stop-color="#8E3B12" stop-opacity="0.88"/>'
        f'  <stop offset="100%" stop-color="#261712" stop-opacity="0.95"/>'
        f'</linearGradient>'
    )

    heights = [8.0 + (v / max_v) * max_h for v in vals]

    # Front face polygon
    ridge_pts = [pt_front(i, heights[i]) for i in range(len(days))]
    base_right = pt_front(len(days) - 1, 0)
    base_left = pt_front(0, 0)
    front_path = (
        f"M {base_left[0]:.2f} {base_left[1]:.2f} "
        + " ".join(f"L {px:.2f} {py:.2f}" for px, py in ridge_pts)
        + f" L {base_right[0]:.2f} {base_right[1]:.2f} Z"
    )
    ridge_path_d = f"M {ridge_pts[0][0]:.2f} {ridge_pts[0][1]:.2f} " + " ".join(
        f"L {px:.2f} {py:.2f}" for px, py in ridge_pts[1:]
    )

    # 59 roof quads shaded butter -> tangerine by height
    roof_quads: list[str] = []
    for i in range(len(days) - 1):
        p0 = pt_front(i, heights[i])
        p1 = pt_front(i + 1, heights[i + 1])
        q1 = pt_back(i + 1, heights[i + 1])
        q0 = pt_back(i, heights[i])
        avg_t = ((heights[i] + heights[i + 1]) * 0.5 - 8.0) / max_h
        qcol = lerp_color(BUTTER, TANGERINE, avg_t)
        roof_quads.append(
            f'<polygon points="{p0[0]:.1f},{p0[1]:.1f} {p1[0]:.1f},{p1[1]:.1f} {q1[0]:.1f},{q1[1]:.1f} {q0[0]:.1f},{q0[1]:.1f}" '
            f'fill="{qcol}" stroke="{qcol}" stroke-width="0.6"/>'
        )

    # Right end cap
    e0 = pt_front(len(days) - 1, heights[-1])
    e1 = pt_back(len(days) - 1, heights[-1])
    e2 = pt_back(len(days) - 1, 0)
    e3 = pt_front(len(days) - 1, 0)
    end_cap = (
        f'<polygon points="{e0[0]:.1f},{e0[1]:.1f} {e1[0]:.1f},{e1[1]:.1f} {e2[0]:.1f},{e2[1]:.1f} {e3[0]:.1f},{e3[1]:.1f}" '
        f'fill="#5C280E"/>'
    )

    ribbon_cls = ' class="ribbon-rise"' if not STATIC_MODE else ""
    card.add_def(f'<path id="activity-ridge" d="{ridge_path_d}"/>')

    # Riding dot + Peak tag placed inside the rising ribbon group so they stay attached
    if STATIC_MODE:
        px_pk, py_pk = ridge_pts[peak_idx]
        dot_svg = (
            f'<circle cx="{px_pk:.1f}" cy="{py_pk:.1f}" r="10" fill="{BUTTER}" opacity="0.28"/>'
            f'<circle cx="{px_pk:.1f}" cy="{py_pk:.1f}" r="5.5" fill="#FFF7D6" stroke="{TANGERINE}" stroke-width="2"/>'
        )
    else:
        dot_svg = (
            f'<g class="anim-only">'
            f'<circle r="11" fill="{BUTTER}" opacity="0.28">'
            f'<animateMotion dur="7.5s" repeatCount="indefinite"><mpath href="#activity-ridge"/></animateMotion>'
            f'</circle>'
            f'<circle r="5.5" fill="#FFF7D6" stroke="{TANGERINE}" stroke-width="2">'
            f'<animateMotion dur="7.5s" repeatCount="indefinite"><mpath href="#activity-ridge"/></animateMotion>'
            f'</circle></g>'
        )

    pkx, pky = ridge_pts[peak_idx]
    pk_txt = f"Peak · {peak_day['count']}"
    pk_w = fonts.measure(pk_txt, "mono", 11.5) + 20
    pk_box_x = max(32.0, min(1248.0 - pk_w, pkx - pk_w / 2.0))
    pk_box_y = max(84.0, pky - 42.0)
    peak_tag_svg = (
        f'<line x1="{pkx:.1f}" y1="{pky:.1f}" x2="{pkx:.1f}" y2="{pk_box_y + 24:.1f}" stroke="{BUTTER}" stroke-width="1.2" stroke-dasharray="3 2"/>'
        f'<rect x="{pk_box_x:.1f}" y="{pk_box_y:.1f}" width="{pk_w:.1f}" height="24" rx="8" fill="{BG_CARD}" stroke="{BUTTER}" stroke-width="1.3"/>'
        + card.text(pk_box_x + pk_w / 2.0, pk_box_y + 15.5, pk_txt, "mono", 11.5, BUTTER, anchor="middle")
    )

    card.add(
        f'<g{ribbon_cls} style="transform-origin:640px 280px">'
        f'<path d="{front_path}" fill="url(#ribbon-front)"/>'
        f'{"".join(roof_quads)}'
        f'{end_cap}'
        f'<path d="{ridge_path_d}" fill="none" stroke="#FFF1C2" stroke-width="2" opacity="0.85"/>'
        f'{dot_svg}'
        f'{peak_tag_svg}'
        f'</g>'
    )

    # Axis date markers
    card.add(card.text(f0[0], 332, fmt_date_compact(days[0]["date"]), "mono", 11, TEXT_MUTED))
    card.add(card.text(pt_front(30, 0)[0], 332, fmt_date_compact(days[30]["date"]), "mono", 11, TEXT_MUTED, anchor="middle"))
    card.add(card.text(f1[0], 332, fmt_date_compact(days[-1]["date"]), "mono", 11, TEXT_MUTED, anchor="end"))

    if not STATIC_MODE:
        card.add_style("""
        .ribbon-rise { animation: ribbonRise 9s cubic-bezier(0.22, 1, 0.36, 1) infinite; }
        @keyframes ribbonRise {
          0% { opacity: 0.72; transform: scaleY(0.32); }
          15%, 86% { opacity: 1; transform: scaleY(1); }
          96%, 100% { opacity: 0.72; transform: scaleY(0.32); }
        }
        """)

    return card.build()


# ---------------------------------------------------------------------------
# Card 08: Trophy Cabinet (1280 x 315)
# ---------------------------------------------------------------------------

def render_trophies(data: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(1280, 315, fonts)
    st = data["stats"]

    specs = [
        ("Commits", st["commits"], 100, 500, 1500),
        ("Stars", st["stars"], 10, 50, 200),
        ("PRs", st["prs"], 10, 40, 100),
        ("Repos", st["repos"], 5, 15, 30),
        ("Followers", st["followers"], 10, 50, 200),
        ("Issues", st["issues"], 5, 25, 80),
        ("Years", st["years"], 1, 3, 5),
    ]

    tier_defs = {
        "GOLD": {"code": "S", "accent": BUTTER, "c0": "#9A670E", "c1": "#FFF2B2", "c2": "#FFD45C", "c3": "#8C5808"},
        "SILVER": {"code": "A", "accent": "#DCE1EA", "c0": "#5A6270", "c1": "#FFFFFF", "c2": "#CBD2DE", "c3": "#4F5664"},
        "BRONZE": {"code": "B", "accent": TANGERINE, "c0": "#693214", "c1": "#FFD6BA", "c2": "#D9824C", "c3": "#5C2A10"},
    }

    counts = {"GOLD": 0, "SILVER": 0, "BRONZE": 0}
    evaluated: list[dict[str, Any]] = []
    for title, val, t_b, t_s, t_g in specs:
        if val >= t_g:
            tier = "GOLD"
            prog = 1.0
        elif val >= t_s:
            tier = "SILVER"
            prog = (val - t_s) / max(1, t_g - t_s)
        else:
            tier = "BRONZE"
            prog = min(1.0, val / max(1, t_s))
        counts[tier] += 1
        evaluated.append({"title": title, "val": val, "tier": tier, "prog": max(0.12, prog)})

    # Cylindrical turntable gradients + spotlights
    for tname, td in tier_defs.items():
        if STATIC_MODE:
            anim_gx = ""
        else:
            anim_gx = '<animate attributeName="x1" values="-100%;100%" dur="5.5s" repeatCount="indefinite"/><animate attributeName="x2" values="0%;200%" dur="5.5s" repeatCount="indefinite"/>'
        card.add_def(
            f'<linearGradient id="metal-{tname}" x1="0%" y1="0%" x2="100%" y2="0%" spreadMethod="reflect">'
            f'  <stop offset="0%" stop-color="{td["c0"]}"/>'
            f'  <stop offset="35%" stop-color="{td["c2"]}"/>'
            f'  <stop offset="50%" stop-color="{td["c1"]}"/>'
            f'  <stop offset="68%" stop-color="{td["c2"]}"/>'
            f'  <stop offset="100%" stop-color="{td["c3"]}"/>'
            f'  {anim_gx}'
            f'</linearGradient>'
            f'<linearGradient id="spot-{tname}" x1="0%" y1="0%" x2="0%" y2="100%">'
            f'  <stop offset="0%" stop-color="{td["accent"]}" stop-opacity="0.22"/>'
            f'  <stop offset="100%" stop-color="{td["accent"]}" stop-opacity="0"/>'
            f'</linearGradient>'
        )

    card.add(card.text(40, 42, "TROPHY CABINET · AUTO-RANKED", "mono", 12, BUTTER, letter_spacing=1.2))
    card.add(card.text(40, 72, "Achievements & Milestones", "bricolage-700", 26, TEXT_PRIMARY))
    card.add(
        card.text(
            1240, 68,
            f"{counts['GOLD']} Gold · {counts['SILVER']} Silver · {counts['BRONZE']} Bronze",
            "mono", 12, TEXT_MUTED, anchor="end",
        )
    )

    for idx, item in enumerate(evaluated):
        cx = 112.0 + idx * 176.0
        td = tier_defs[item["tier"]]
        grad = f"url(#metal-{item['tier']})"

        # Spotlight cone
        card.add(f'<polygon points="{cx - 22},88 {cx + 22},88 {cx + 62},232 {cx - 62},232" fill="url(#spot-{item["tier"]})"/>')

        # 3D Pedestal
        card.add(
            f'<ellipse cx="{cx}" cy="236" rx="46" ry="10" fill="#111317"/>'
            f'<path d="M {cx - 46} 220 L {cx - 46} 236 A 46 10 0 0 0 {cx + 46} 236 L {cx + 46} 220 Z" fill="#1B1E24" stroke="{BORDER}" stroke-width="1"/>'
            f'<ellipse cx="{cx}" cy="220" rx="46" ry="10" fill="#252932" stroke="{td["accent"]}" stroke-opacity="0.45" stroke-width="1.2"/>'
        )

        # Floating 3D metal trophy cup
        bob_cls = f' class="trophy-bob" style="animation-delay:{idx * 0.35:.2f}s"' if not STATIC_MODE else ""
        card.add(
            f'<g{bob_cls}>'
            # Handles
            f'<path d="M {cx - 24} 122 C {cx - 42} 122, {cx - 42} 152, {cx - 19} 154" fill="none" stroke="{grad}" stroke-width="4.5" stroke-linecap="round"/>'
            f'<path d="M {cx + 24} 122 C {cx + 42} 122, {cx + 42} 152, {cx + 19} 154" fill="none" stroke="{grad}" stroke-width="4.5" stroke-linecap="round"/>'
            # Cup body
            f'<path d="M {cx - 25} 116 L {cx + 25} 116 C {cx + 24} 154, {cx + 12} 168, {cx + 5} 174 L {cx - 5} 174 C {cx - 12} 168, {cx - 24} 154, {cx - 25} 116 Z" fill="{grad}"/>'
            # Rim
            f'<ellipse cx="{cx}" cy="116" rx="25" ry="5" fill="{td["c1"]}" stroke="{td["c0"]}" stroke-width="1"/>'
            # Stem & Base
            f'<rect x="{cx - 4.5}" y="173" width="9" height="18" fill="{grad}"/>'
            f'<path d="M {cx - 19} 191 L {cx + 19} 191 L {cx + 23} 202 L {cx - 23} 202 Z" fill="{grad}"/>'
            # Engraved rank letter
            + card.text(cx, 151, td["code"], "bricolage-800", 20, td["c3"], anchor="middle")
            + "</g>"
        )

        # Label, count & progress bar
        card.add(card.text(cx, 260, item["title"], "bricolage-700", 14.5, TEXT_PRIMARY, anchor="middle"))
        card.add(card.text(cx, 278, f"{fmt_num(item['val'])} · {item['tier']}", "mono", 11, td["accent"], anchor="middle"))
        pw = 96.0
        card.add(
            f'<rect x="{cx - pw / 2:.1f}" y="288" width="{pw}" height="5" rx="2.5" fill="{BG_ELEVATED}"/>'
            f'<rect x="{cx - pw / 2:.1f}" y="288" width="{pw * item["prog"]:.1f}" height="5" rx="2.5" fill="{td["accent"]}"/>'
        )

    if not STATIC_MODE:
        card.add_style("""
        .trophy-bob { animation: trophyBob 3.2s ease-in-out infinite; }
        @keyframes trophyBob {
          0%, 100% { transform: translateY(0px); }
          50% { transform: translateY(-7px); }
        }
        """)

    return card.build()


# ---------------------------------------------------------------------------
# Card 09: GitHub Achievements (1280 x 260)
# ---------------------------------------------------------------------------

def _hex_points(cx: float, cy: float, r: float) -> str:
    pts = []
    for k in range(6):
        ang = math.radians(60 * k - 30)
        pts.append(f"{cx + r * math.cos(ang):.2f},{cy + r * math.sin(ang):.2f}")
    return " ".join(pts)


def _achievement_glyph(slug: str, color: str) -> str:
    if slug == "pull-shark":
        return (
            f'<path d="M-16 10 C-10 -8, 2 -16, 12 -18 C8 -8, 9 2, 16 10 Z" fill="{color}"/>'
            f'<path d="M-18 12 Q0 7 18 12" fill="none" stroke="{TEXT_PRIMARY}" stroke-width="2.5" stroke-linecap="round"/>'
        )
    if slug == "galaxy-brain":
        return (
            f'<circle cx="0" cy="0" r="5" fill="{color}"/>'
            f'<circle cx="-13" cy="-8" r="3.5" fill="{TEXT_PRIMARY}"/><circle cx="13" cy="-8" r="3.5" fill="{TEXT_PRIMARY}"/>'
            f'<circle cx="-13" cy="9" r="3.5" fill="{TEXT_PRIMARY}"/><circle cx="13" cy="9" r="3.5" fill="{TEXT_PRIMARY}"/>'
            f'<path d="M-10 -6 L0 0 L10 -6 M-10 7 L0 0 L10 7" stroke="{color}" stroke-width="2"/>'
        )
    if slug == "starstruck":
        return f'<path d="M0 -18 L5 -5 L18 -5 L7 3 L11 16 L0 8 L-11 16 L-7 3 L-18 -5 L-5 -5 Z" fill="{color}"/>'
    if slug == "quickdraw":
        return f'<path d="M3 -18 L-11 2 H-1 L-4 18 L12 -2 H2 Z" fill="{color}"/>'
    if slug == "yolo":
        return (
            f'<path d="M0 -18 C7 -10 8 2 4 10 L-4 10 C-8 2 -7 -10 0 -18 Z" fill="{color}"/>'
            f'<path d="M-4 10 L0 18 L4 10 Z" fill="{BUTTER}"/>'
            f'<circle cx="0" cy="-4" r="3" fill="{BG_CARD}"/>'
        )
    return (
        f'<circle cx="-7" cy="-5" r="5" fill="{color}"/>'
        f'<circle cx="7" cy="-5" r="5" fill="{TEXT_PRIMARY}"/>'
        f'<path d="M-16 13 C-16 6, -2 6, -2 13 M2 13 C2 6, 16 6, 16 13" fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round"/>'
    )


def render_achievements(data: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(1280, 260, fonts)
    badges = data["achievements"][:6]

    card.add(card.text(40, 42, "GITHUB ACHIEVEMENTS", "mono", 12, SAGE, letter_spacing=1.2))
    card.add(card.text(40, 72, "Earned Badges & Tiers", "bricolage-700", 26, TEXT_PRIMARY))
    card.add(card.text(1240, 68, f"{len(badges)} badges unlocked", "mono", 12, TEXT_MUTED, anchor="end"))

    n = len(badges)
    spacing = min(198.0, 1140.0 / max(1, n))
    start_x = 640.0 - ((n - 1) * spacing) / 2.0
    cy = 152.0

    for idx, b in enumerate(badges):
        cx = start_x + idx * spacing
        col = b["color"]
        flip_cls = f' class="hex-flip" style="transform-origin:{cx}px {cy}px;animation-delay:{idx * 0.7:.2f}s"' if not STATIC_MODE else ""

        tier_chip = ""
        if b["tier"] > 1:
            tier_chip = (
                f'<rect x="{cx + 22:.1f}" y="{cy + 20:.1f}" width="32" height="22" rx="11" '
                f'fill="{BG_CARD}" stroke="{col}" stroke-width="1.5"/>'
                + card.text(cx + 38.0, cy + 35.0, f"x{b['tier']}", "mono", 11.5, col, anchor="middle")
            )

        card.add(
            f'<g{flip_cls}>'
            f'<polygon points="{_hex_points(cx, cy, 52)}" fill="{BG_ELEVATED}" stroke="{BORDER}" stroke-width="2"/>'
            f'<polygon points="{_hex_points(cx, cy, 44)}" fill="{BG_SURFACE}" stroke="{col}" stroke-width="2.2" stroke-opacity="0.85"/>'
            f'<g transform="translate({cx} {cy})">{_achievement_glyph(b["slug"], col)}</g>'
            f'{tier_chip}'
            f'</g>'
        )
        label = b["name"] if len(b["name"]) <= 20 else b["name"].replace(" Contributor", "")
        card.add(card.text(cx, 228, label, "bricolage-700", 14, TEXT_PRIMARY, anchor="middle"))

    if not STATIC_MODE:
        card.add_style("""
        .hex-flip { animation: hexFlip 10s ease-in-out infinite; }
        @keyframes hexFlip {
          0%, 78% { transform: scaleX(1) rotate(0deg); }
          85% { transform: scaleX(0.08) rotate(8deg); }
          92%, 100% { transform: scaleX(1) rotate(0deg); }
        }
        """)

    return card.build()


# ---------------------------------------------------------------------------
# Card 10: Competitive Programming (1280 x 260)
# ---------------------------------------------------------------------------

def render_competitive(data: dict[str, Any], icons: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(1280, 260, fonts)
    items = data["competitive"][:4]

    card.add(card.text(40, 40, "COMPETITIVE PROGRAMMING", "mono", 12, BLUSH, letter_spacing=1.2))
    card.add(card.text(40, 68, "Problem Solving & Contests", "bricolage-700", 24, TEXT_PRIMARY))

    card.add_def(
        '<linearGradient id="shine-grad" x1="0%" y1="0%" x2="100%" y2="0%">'
        '  <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
        '  <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.38"/>'
        '  <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        '</linearGradient>'
    )

    cw = 286.0
    ch = 160.0
    gap = 18.6
    x0 = 40.0
    y0 = 84.0

    for idx, cp in enumerate(items):
        cx = x0 + idx * (cw + gap)
        col = cp["color"]
        icon = icons.get(cp["slug"]) or icons["leetcode"]
        card.add_def(f'<clipPath id="cp-clip-{idx}"><rect x="{cx:.1f}" y="{y0}" width="{cw}" height="{ch}" rx="16"/></clipPath>')

        float_cls = f' class="cp-float" style="animation-delay:{idx * 0.45:.2f}s"' if not STATIC_MODE else ""
        shine = (
            f'<rect class="cp-shine" x="{cx - 90:.1f}" y="{y0 - 20}" width="75" height="{ch + 40}" '
            f'fill="url(#shine-grad)" transform="skewX(-20)" style="animation-delay:{idx * 0.9:.2f}s"/>'
            if not STATIC_MODE
            else ""
        )

        # Badge pill width
        bw = fonts.measure(cp["badge"], "mono", 10.5) + 16
        prog_w = cw - 36.0

        wm_scale = 3.2 if cp["slug"] == "hackerrank" else 4.0
        wm_off = 82.0 if cp["slug"] == "hackerrank" else 92.0
        card.add(
            f'<g{float_cls}>'
            f'<rect x="{cx:.1f}" y="{y0}" width="{cw}" height="{ch}" rx="16" fill="{col}"/>'
            f'<g clip-path="url(#cp-clip-{idx})">'
            # Big faded logo watermark
            f'<g transform="translate({cx + cw - wm_off:.1f} {y0 + ch - wm_off + 6:.1f}) scale({wm_scale})" opacity="0.10">'
            f'<path d="{icon["path"]}" fill="{BG_CARD}"/></g>'
            f'{shine}'
            f'</g>'
            # Small dark icon + platform title + badge pill
            f'<g transform="translate({cx + 18:.1f} {y0 + 18:.1f}) scale(0.75)"><path d="{icon["path"]}" fill="{BG_CARD}"/></g>'
            + card.text(cx + 42.0, y0 + 32.0, cp["platform"], "bricolage-700", 16.5, BG_CARD)
            + f'<rect x="{cx + cw - 16 - bw:.1f}" y="{y0 + 16}" width="{bw:.1f}" height="22" rx="11" fill="{BG_CARD}" fill-opacity="0.14"/>'
            + card.text(cx + cw - 16 - bw / 2.0, y0 + 30.5, cp["badge"], "mono", 10.5, BG_CARD, anchor="middle")
            # Big count + metric
            + card.text(cx + 18.0, y0 + 82.0, cp["count"], "bricolage-800", 36, BG_CARD)
            + card.text(cx + 18.0, y0 + 105.0, cp["metric"], "bricolage-500", 13.5, BG_CARD, opacity=0.82)
            # Bottom progress bar
            + card.text(cx + 18.0, y0 + 128.0, cp["progress_label"], "mono", 10.5, BG_CARD, opacity=0.8)
            + f'<rect x="{cx + 18:.1f}" y="{y0 + 136}" width="{prog_w}" height="6" rx="3" fill="{BG_CARD}" fill-opacity="0.18"/>'
            + f'<rect x="{cx + 18:.1f}" y="{y0 + 136}" width="{prog_w * cp["progress"]:.1f}" height="6" rx="3" fill="{BG_CARD}"/>'
            + "</g>"
        )

    if not STATIC_MODE:
        card.add_style("""
        .cp-float { animation: cpFloat 4.2s ease-in-out infinite; }
        .cp-shine { animation: cpShine 6.5s ease-in-out infinite; }
        @keyframes cpFloat {
          0%, 100% { transform: translateY(0px); }
          50% { transform: translateY(-4px); }
        }
        @keyframes cpShine {
          0%, 55% { opacity: 0; transform: translateX(0px) skewX(-20deg); }
          68% { opacity: 1; }
          85%, 100% { opacity: 0; transform: translateX(460px) skewX(-20deg); }
        }
        """)

    return card.build()


# ---------------------------------------------------------------------------
# Card 11: Four Pinned-Repo Style Project Half-Cards (630 x 205 each)
# ---------------------------------------------------------------------------

def render_project_card(proj: dict[str, Any], idx: int, icons: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(630, 205, fonts, card_bg=proj["color"], radius=18)
    col = proj["color"]

    card.add_def(
        f'<clipPath id="proj-clip-{idx}"><rect x="0" y="0" width="630" height="205" rx="18"/></clipPath>'
        f'<linearGradient id="proj-shine-{idx}" x1="0%" y1="0%" x2="100%" y2="0%">'
        f'  <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
        f'  <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.34"/>'
        f'  <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        f'</linearGradient>'
    )

    # Big subtle watermark repo icon in bottom-right
    gh_icon = icons["github"]
    shine_el = (
        f'<rect class="proj-shine" x="-140" y="-20" width="110" height="250" fill="url(#proj-shine-{idx})" transform="skewX(-20)"/>'
        if not STATIC_MODE
        else ""
    )

    inner: list[str] = []
    inner.append(
        f'<g clip-path="url(#proj-clip-{idx})">'
        f'<g transform="translate(495 92) scale(5.6)" opacity="0.08"><path d="{gh_icon["path"]}" fill="{BG_CARD}"/></g>'
        f'{shine_el}'
        f'</g>'
    )

    # Top row: repo bookmark icon + name + Public chip + stars
    repo_svg = (
        f'<path d="M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8Z" fill="{BG_CARD}"/>'
    )
    pub_w = fonts.measure("Public", "mono", 11) + 18.0
    star_txt = f"★ {proj['stars']}"
    star_w = fonts.measure(star_txt, "mono", 12) + 20.0
    max_title_w = (602.0 - star_w - 14.0) - (58.0 + 12.0 + pub_w)
    title_sz = 24.0
    while title_sz > 15.5 and fonts.measure(proj["name"], "bricolage-800", title_sz) > max_title_w:
        title_sz -= 1.0
    name_w = fonts.measure(proj["name"], "bricolage-800", title_sz)
    pub_x = 58.0 + name_w + 12.0

    inner.append(
        f'<g transform="translate(28 31) scale(1.25)">{repo_svg}</g>'
        + card.text(56, 46, proj["name"], "bricolage-800", title_sz, BG_CARD)
        + f'<rect x="{pub_x:.1f}" y="27" width="{pub_w:.1f}" height="22" rx="11" fill="none" stroke="{BG_CARD}" stroke-opacity="0.45" stroke-width="1.3"/>'
        + card.text(pub_x + pub_w / 2.0, 41.5, "Public", "mono", 11, BG_CARD, anchor="middle")
        + f'<rect x="{602 - star_w:.1f}" y="26" width="{star_w:.1f}" height="24" rx="12" fill="{BG_CARD}" fill-opacity="0.14"/>'
        + card.text(602 - star_w / 2.0, 42, star_txt, "mono", 12, BG_CARD, anchor="middle")
    )

    # Two-line description
    lines = fonts.wrap(proj["description"], "bricolage-500", 15.5, 560.0, max_lines=2)
    for li, ln in enumerate(lines):
        inner.append(card.text(28, 86 + li * 23, ln, "bricolage-500", 15.5, BG_CARD, opacity=0.9))

    # Bottom row: language pill + tech-logo chips
    lang_w = fonts.measure(proj["language"], "mono", 11.5) + 34.0
    inner.append(
        f'<rect x="28" y="150" width="{lang_w:.1f}" height="28" rx="14" fill="{BG_CARD}"/>'
        f'<circle cx="43" cy="164" r="4.5" fill="{col}"/>'
        + card.text(55, 168, proj["language"], "mono", 11.5, TEXT_PRIMARY)
    )

    chip_x = 28.0 + lang_w + 10.0
    for tslug in proj["tech"][:4]:
        ticon = icons.get(tslug)
        if not ticon or ticon["title"].lower() == proj["language"].lower():
            continue
        tname = ticon["title"]
        cw = fonts.measure(tname, "mono", 11) + 34.0
        if chip_x + cw > 602.0:
            break
        inner.append(
            f'<rect x="{chip_x:.1f}" y="150" width="{cw:.1f}" height="28" rx="14" fill="{BG_CARD}" fill-opacity="0.13"/>'
            f'<g transform="translate({chip_x + 10:.1f} 157) scale(0.58)"><path d="{ticon["path"]}" fill="{BG_CARD}"/></g>'
            + card.text(chip_x + 28.0, 168, tname, "mono", 11, BG_CARD)
        )
        chip_x += cw + 8.0

    # Wrap in SVG <a> link as well (and README wraps the img in <a>)
    card.add(f'<a href="{esc(proj["url"])}" target="_blank">{"".join(inner)}</a>')

    if not STATIC_MODE:
        card.add_style("""
        .proj-shine { animation: projShine 7.5s ease-in-out infinite; }
        @keyframes projShine {
          0%, 60% { opacity: 0; transform: translateX(0px) skewX(-20deg); }
          74% { opacity: 1; }
          90%, 100% { opacity: 0; transform: translateX(840px) skewX(-20deg); }
        }
        """)

    return card.build(with_border=False)


# ---------------------------------------------------------------------------
# Card 12: 7 Link Buttons + Monospace Footer
# ---------------------------------------------------------------------------

def render_link_button(link: dict[str, Any], idx: int, icons: dict[str, Any], fonts: FontStore) -> str:
    card = SvgCard(172, 68, fonts, radius=14)
    icon = icons.get(link["slug"]) or icons["github"]
    col = link["color"]

    card.add_def(
        f'<linearGradient id="btn-glow-{idx}" x1="0%" y1="0%" x2="100%" y2="0%">'
        f'  <stop offset="0%" stop-color="{col}" stop-opacity="0.15"/>'
        f'  <stop offset="50%" stop-color="{col}" stop-opacity="1"/>'
        f'  <stop offset="100%" stop-color="{col}" stop-opacity="0.15"/>'
        f'</linearGradient>'
    )

    label_w = fonts.measure(link["label"], "bricolage-700", 14.5)
    total_w = 22.0 + 8.0 + label_w
    start_x = (172.0 - total_w) / 2.0
    ul_cls = f' class="ul-glow" style="animation-delay:{idx * 0.3:.2f}s"' if not STATIC_MODE else ""

    inner = (
        f'<g transform="translate({start_x:.1f} 20) scale(0.84)"><path d="{icon["path"]}" fill="{col}"/></g>'
        + card.text(start_x + 28.0, 35.5, link["label"], "bricolage-700", 14.5, TEXT_PRIMARY)
        + f'<rect{ul_cls} x="22" y="55" width="128" height="3.5" rx="1.8" fill="url(#btn-glow-{idx})"/>'
    )
    card.add(f'<a href="{esc(link["url"])}" target="_blank">{inner}</a>')

    if not STATIC_MODE:
        card.add_style("""
        .ul-glow { animation: ulPulse 3.2s ease-in-out infinite; transform-box: fill-box; transform-origin: center; }
        @keyframes ulPulse {
          0%, 100% { opacity: 0.55; transform: scaleX(0.75); }
          50% { opacity: 1; transform: scaleX(1); }
        }
        """)

    return card.build()


def render_footer(fonts: FontStore) -> str:
    card = SvgCard(1280, 74, fonts, radius=18)
    msg = "Thanks for stopping by — let's build something that scales."
    font_sz = 17.0
    cw = fonts.measure("M", "mono", font_sz)
    n = len(msg)
    full_w = n * cw
    start_x = (1280.0 - full_w) / 2.0
    y = 43.0

    if STATIC_MODE:
        card.add(
            card.text(start_x, y, msg, "mono", font_sz, TEXT_PRIMARY)
            + f'<rect x="{start_x + full_w + 5:.1f}" y="{y - 14:.1f}" width="{cw:.1f}" height="19" rx="2" fill="{TANGERINE}"/>'
        )
    else:
        # Reduced motion fallback
        card.add(
            '<g class="reduced-only">'
            + card.text(start_x, y, msg, "mono", font_sz, TEXT_PRIMARY)
            + f'<rect x="{start_x + full_w + 5:.1f}" y="{y - 14:.1f}" width="{cw:.1f}" height="19" rx="2" fill="{TANGERINE}"/>'
            + "</g>"
        )

        # Discrete SMIL typewriter over 10s loop
        dur = 10.0
        kt = ["0"]
        w_vals = ["0"]
        x_vals = [f"{start_x:.1f}"]
        for s in range(1, n + 1):
            frac = (3.4 * s / n) / dur
            kt.append(f"{frac:.4f}")
            w_vals.append(f"{s * cw + 2:.1f}")
            x_vals.append(f"{start_x + s * cw + 5:.1f}")
        kt.extend(["0.8800", "0.9600", "1.0000"])
        w_vals.extend([f"{full_w + 2:.1f}", "0", "0"])
        x_vals.extend([f"{start_x + full_w + 5:.1f}", f"{start_x:.1f}", f"{start_x:.1f}"])

        kt_s = ";".join(kt)
        w_s = ";".join(w_vals)
        x_s = ";".join(x_vals)

        card.add_def(
            f'<clipPath id="footer-clip"><rect x="{start_x:.1f}" y="18" width="0" height="36">'
            f'<animate attributeName="width" calcMode="discrete" values="{w_s}" keyTimes="{kt_s}" dur="10s" repeatCount="indefinite"/>'
            f'</rect></clipPath>'
        )
        card.add(
            '<g class="anim-only">'
            f'<g clip-path="url(#footer-clip)">'
            + card.text(start_x, y, msg, "mono", font_sz, TEXT_PRIMARY)
            + "</g>"
            f'<rect class="fcur" x="{start_x:.1f}" y="{y - 14:.1f}" width="{cw:.1f}" height="19" rx="2" fill="{TANGERINE}">'
            f'<animate attributeName="x" calcMode="discrete" values="{x_s}" keyTimes="{kt_s}" dur="10s" repeatCount="indefinite"/>'
            f'</rect></g>'
        )
        card.add_style("""
        .fcur { animation: fBlink 0.7s steps(2, start) infinite; }
        @keyframes fBlink { 0%, 100% { opacity: 1; } 50% { opacity: 0.15; } }
        """)

    return card.build()


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def load_config() -> dict[str, Any]:
    if CONFIG_PATH.exists():
        with CONFIG_PATH.open("r", encoding="utf-8") as fh:
            loaded = json.load(fh)
        merged = {**DEFAULT_PROFILE, **loaded}
        return merged
    return dict(DEFAULT_PROFILE)


def main() -> None:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    with ICONS_PATH.open("r", encoding="utf-8") as fh:
        icons = json.load(fh)
    fonts = FontStore(FONTS_DIR)
    config = load_config()
    data = collect_profile_data(config)

    outputs: dict[str, str] = {
        "01-header.svg": render_header(data, icons, fonts),
        "02-about.svg": render_about_chat(data, fonts),
        "03-tech-stack.svg": render_tech_stack(data, icons, fonts),
        "04a-stats.svg": render_stats_half(data, fonts),
        "04b-languages.svg": render_languages_half(data, fonts),
        "05-streak.svg": render_streak(data, fonts),
        "06-tetris.svg": render_tetris(data, fonts),
        "07-activity-3d.svg": render_activity_3d(data, fonts),
        "08-trophies.svg": render_trophies(data, fonts),
        "09-achievements.svg": render_achievements(data, fonts),
        "10-competitive.svg": render_competitive(data, icons, fonts),
        "13-footer.svg": render_footer(fonts),
    }

    for idx, proj in enumerate(data["projects"][:4]):
        outputs[f"11{chr(ord('a') + idx)}-project-{idx + 1}.svg"] = render_project_card(proj, idx, icons, fonts)

    for idx, link in enumerate(data["links"][:7]):
        outputs[f"12{chr(ord('a') + idx)}-link-{idx + 1}.svg"] = render_link_button(link, idx, icons, fonts)

    for fname, content in sorted(outputs.items()):
        out_path = CARDS_DIR / fname
        out_path.write_text(content, encoding="utf-8")
        print(f"Wrote {out_path.relative_to(ROOT_DIR)} ({len(content):,} bytes)")

    print(f"Done ({len(outputs)} SVGs, data_source={data['data_source']}, static={STATIC_MODE})")


if __name__ == "__main__":
    main()
