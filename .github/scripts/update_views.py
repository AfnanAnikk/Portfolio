"""Automatically updates view counts for any <a data-video-id="..."> card in index.html.

To track any additional YouTube video later, copy-paste a <a class="hit-card" ...>
block in index.html and include data-video-id="<VIDEO_ID>".
"""

from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess

HTML_PATH = Path("index.html")


def format_views(count: int) -> str:
    if count >= 1_000_000:
        val = count / 1_000_000
        return f"{val:.1f}".rstrip("0").rstrip(".") + "M views"
    if count >= 1_000:
        val = count / 1_000
        if val >= 100:
            return f"{round(val)}k views"
        return f"{val:.1f}".rstrip("0").rstrip(".") + "k views"
    return f"{count} views"


def fetch_view_count(video_id: str) -> int | None:
    url = f"https://www.youtube.com/watch?v={video_id}"
    try:
        res = subprocess.run(
            ["yt-dlp", "--skip-download", "--no-warnings", "--print", "view_count", url],
            capture_output=True,
            text=True,
            timeout=30,
        )
        raw = [line.strip() for line in res.stdout.splitlines() if line.strip()]
        if res.returncode == 0 and raw and raw[-1].isdigit():
            return int(raw[-1])
    except Exception as exc:
        print(f"Skipping {video_id}: {exc}")
    return None


def main() -> None:
    html = HTML_PATH.read_text(encoding="utf-8")

    pattern = re.compile(
        r'(<a\b([^>]*?)data-video-id="([A-Za-z0-9_-]{6,})"([^>]*)>.*?<span class="hit-views">)([^<]*)(</span>)',
        re.S,
    )

    updated = 0

    def replacer(match: re.Match) -> str:
        nonlocal updated
        prefix, attrs_before, vid, attrs_after, old_text, suffix = match.groups()
        attrs = attrs_before + attrs_after
        min_match = re.search(r'data-min-views="(\d+)"', attrs)
        min_views = int(min_match.group(1)) if min_match else 0

        count = fetch_view_count(vid)
        if count is None:
            print(f"[{vid}] kept existing: {old_text}")
            return match.group(0)
        if count < min_views:
            print(f"[{vid}] below threshold ({count:,} < {min_views:,}); kept: {old_text}")
            return match.group(0)
        new_text = format_views(count)
        if new_text != old_text:
            print(f"[{vid}] {old_text} -> {new_text} ({count:,})")
            updated += 1
        else:
            print(f"[{vid}] unchanged: {old_text} ({count:,})")
        return f"{prefix}{new_text}{suffix}"

    new_html = pattern.sub(replacer, html)
    if updated > 0 and new_html != html:
        now = datetime.now(timezone.utc)
        date_str = f"{now.strftime('%b')} {now.day}, {now.year}"
        new_html = re.sub(
            r"<footer>Last updated [^<]*</footer>",
            f"<footer>Last updated {date_str}.</footer>",
            new_html,
            count=1,
        )
        HTML_PATH.write_text(new_html, encoding="utf-8")
        print(f"Updated {updated} video(s) and footer date ({date_str}) in index.html.")
    else:
        print("No view count changes needed.")


if __name__ == "__main__":
    main()
