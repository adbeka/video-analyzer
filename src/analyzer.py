"""YouTube Trending Video Analyzer.

Fetches the YouTube Trending page, parses video metadata, and produces
basic insights and plots to help understand what makes a video go viral.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from typing import Iterable

import pandas as pd
import requests
import seaborn as sns
from bs4 import BeautifulSoup
from matplotlib import pyplot as plt


TRENDING_URL = "https://www.youtube.com/feed/trending"
DEFAULT_OUTPUT = "trending_analysis.csv"


@dataclass
class Video:
    title: str
    channel: str
    views: int | None
    published: str | None
    duration: str | None
    category: str | None


def _parse_views(text: str) -> int | None:
    if not text:
        return None
    cleaned = text.lower().replace("views", "").strip()
    multiplier = 1
    if cleaned.endswith("k"):
        multiplier = 1_000
        cleaned = cleaned[:-1]
    elif cleaned.endswith("m"):
        multiplier = 1_000_000
        cleaned = cleaned[:-1]
    elif cleaned.endswith("b"):
        multiplier = 1_000_000_000
        cleaned = cleaned[:-1]
    try:
        return int(float(cleaned) * multiplier)
    except ValueError:
        return None


def _extract_initial_data(soup: BeautifulSoup) -> dict:
    for script in soup.find_all("script"):
        if not script.string:
            continue
        if "ytInitialData" in script.string:
            text = script.string
            start = text.find("ytInitialData")
            if start == -1:
                continue
            start = text.find("=", start)
            end = text.rfind(";")
            if start == -1 or end == -1:
                continue
            json_text = text[start + 1 : end].strip()
            try:
                return json.loads(json_text)
            except json.JSONDecodeError:
                continue
    return {}


def _extract_video_entries(initial_data: dict) -> Iterable[dict]:
    def walk(node: object) -> Iterable[dict]:
        if isinstance(node, dict):
            if "videoRenderer" in node:
                yield node["videoRenderer"]
            for value in node.values():
                yield from walk(value)
        elif isinstance(node, list):
            for item in node:
                yield from walk(item)

    return walk(initial_data)


def _safe_get_text(node: dict, key: str) -> str | None:
    if key not in node:
        return None
    value = node[key]
    if isinstance(value, dict) and "runs" in value:
        return "".join(run.get("text", "") for run in value.get("runs", []))
    if isinstance(value, dict) and "simpleText" in value:
        return value.get("simpleText")
    return None


def parse_trending(html: str) -> list[Video]:
    soup = BeautifulSoup(html, "lxml")
    initial_data = _extract_initial_data(soup)
    videos: list[Video] = []

    for entry in _extract_video_entries(initial_data):
        title = _safe_get_text(entry, "title") or ""
        channel = _safe_get_text(entry, "ownerText")
        channel = channel or ""

        view_text = None
        if "viewCountText" in entry:
            view_text = _safe_get_text(entry, "viewCountText")
        views = _parse_views(view_text or "")

        published = None
        if "publishedTimeText" in entry:
            published = _safe_get_text(entry, "publishedTimeText")

        duration = None
        if "lengthText" in entry:
            duration = _safe_get_text(entry, "lengthText")

        category = None
        if "category" in entry:
            category = entry.get("category")

        if title:
            videos.append(
                Video(
                    title=title,
                    channel=channel,
                    views=views,
                    published=published,
                    duration=duration,
                    category=category,
                )
            )

    return videos


def fetch_trending() -> str:
    response = requests.get(TRENDING_URL, timeout=20)
    response.raise_for_status()
    return response.text


def build_dataframe(videos: list[Video]) -> pd.DataFrame:
    data = [video.__dict__ for video in videos]
    df = pd.DataFrame(data)
    if df.empty:
        return df

    df["views"] = pd.to_numeric(df["views"], errors="coerce")
    df["channel"] = df["channel"].fillna("Unknown")
    return df


def plot_insights(df: pd.DataFrame, output_prefix: str) -> None:
    if df.empty:
        return

    sns.set_theme(style="whitegrid")

    top_channels = df["channel"].value_counts().head(10)
    plt.figure(figsize=(10, 6))
    sns.barplot(x=top_channels.values, y=top_channels.index, palette="viridis")
    plt.title("Top Channels on Trending")
    plt.xlabel("Trending Videos Count")
    plt.ylabel("Channel")
    plt.tight_layout()
    plt.savefig(f"{output_prefix}_top_channels.png")
    plt.close()

    if "views" in df.columns:
        plt.figure(figsize=(10, 6))
        sns.histplot(df["views"].dropna(), bins=30, kde=True, color="steelblue")
        plt.title("Distribution of Views")
        plt.xlabel("Views")
        plt.ylabel("Frequency")
        plt.tight_layout()
        plt.savefig(f"{output_prefix}_views_distribution.png")
        plt.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze YouTube trending videos.")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="CSV output path")
    parser.add_argument(
        "--plots-prefix",
        default="trending",
        help="Prefix for saved plot images",
    )
    args = parser.parse_args()

    try:
        html = fetch_trending()
    except requests.RequestException as exc:
        print(f"Failed to fetch trending page: {exc}", file=sys.stderr)
        return 1

    videos = parse_trending(html)
    df = build_dataframe(videos)

    if df.empty:
        print("No videos found. YouTube may have changed markup.")
        return 1

    df.to_csv(args.output, index=False)
    plot_insights(df, args.plots_prefix)

    print(f"Saved {len(df)} rows to {args.output}.")
    print("Generated plots with prefix:", args.plots_prefix)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
