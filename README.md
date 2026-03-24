# Lex Fridman Podcast Archiver

A Python tool that scrapes and archives the [Lex Fridman Podcast](https://lexfridman.com/podcast/) — downloading HQ episode thumbnails, video frame screenshots (with subtitles burned in), full transcripts, and generating Notion-ready Markdown notes for each episode.

## Data Source

All content is sourced from:

- **Podcast website**: [lexfridman.com/podcast](https://lexfridman.com/podcast/)
- **Video thumbnails & frames**: YouTube via `yt-dlp`
- **Transcripts**: Individual episode pages on lexfridman.com
- **Audio links**: Episode pages (PowerPress player)

> This tool is for personal archiving and study purposes only.
> All podcast content belongs to Lex Fridman.

## What It Downloads (per episode)

```
Lex_Fridman_Podcasts_HQ/
└── {Episode Title}/
    ├── cover_hq.jpg        # Highest quality YouTube thumbnail
    ├── frames/
    │   ├── combined_01.jpg  # 2 video frames merged vertically (with subtitles)
    │   ├── combined_02.jpg
    │   └── combined_03.jpg
    ├── transcript.txt       # Full episode transcript
    ├── info.txt             # Links: YouTube, episode page, audio, transcript
    └── README.md            # Notion-ready Markdown with all content
```

## Features

- Scrapes episode list from lexfridman.com/podcast
- Downloads the single highest-resolution YouTube thumbnail via `yt-dlp`
- Extracts 6 evenly-spaced video frames and merges them into 3 paired images
- Burns English subtitles into frame screenshots using `ffmpeg`
- Saves full episode transcripts as plain text
- Generates a structured Markdown file per episode (Notion-importable)

## Requirements

- Python 3.8+
- [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) — `pip install yt-dlp` or `brew install yt-dlp`
- [`ffmpeg`](https://ffmpeg.org/) — `brew install ffmpeg`

```bash
pip install -r requirements.txt
```

## Usage

```bash
python enhance_with_hq_screenshots.py
```

By default, downloads the **10 most recent episodes**. Edit `num_to_download` in `main()` to change the count.

> Note: Each episode with video frame extraction takes 2–5 minutes due to video download + ffmpeg processing.

## Configuration

Inside `enhance_with_hq_screenshots.py`, adjust:

```python
num_to_download = 10   # Number of episodes to process
num_frames = 6         # Number of frames to extract per video (produces num_frames/2 combined images)
```

## License

MIT — Tool only. All podcast content © Lex Fridman.
