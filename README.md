# YouTube Trending Video Analyzer

Discover what makes a video go viral using Python, Pandas, BeautifulSoup, and Seaborn.

## Features
- Scrapes YouTube Trending data (title, channel, views, publish time, duration).
- Saves a clean CSV dataset for analysis.
- Generates quick visual insights (top channels and view distribution).

## Setup
1) Create a virtual environment (recommended).
2) Install dependencies:

```
pip install -r requirements.txt
```

## Run
```
python src/analyzer.py --output trending_analysis.csv --plots-prefix trending
```

## Outputs
- `trending_analysis.csv` with parsed trending metadata.
- `trending_top_channels.png` bar chart.
- `trending_views_distribution.png` histogram.

## Notes
YouTube may change its page structure; if no data is found, try again later or update the parser.