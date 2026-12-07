# Manhuathai Offline Reader (`manga-dl`)

Offline ManhuaThai downloader and local web reader.

## Features

- **Download / Update Manhua**: Fetch manga metadata, cover image, and chapters from `manhuathai.com` (supports selecting chapter ranges or `all`).
- **Delete Downloaded Manhua**: Remove downloaded manga entries and local image files.
- **Offline Reader**: Built-in local HTTP server serving the web reader UI (`client/dist`).

## Quick Start (Release Binary)

1. Download `manga-dl.exe` (Windows), `manga-dl-linux` (Linux x86_64), or `manga-dl-linux-arm64` (Linux ARM64 / Termux Debian) from the [Releases](../../releases) page.
2. Run the executable in your terminal:

```powershell
.\manga-dl.exe
```

## Development Setup

### Prerequisites

- Python `>= 3.10`
- [uv](https://docs.astral.sh/uv/)
- Node.js & npm (for building the web reader in `client/`)

### Run from Source

```bash
uv sync --locked
uv run python app.py
```

### Build Client UI

```bash
cd client
npm install
npm run build
```

### Run Tests

```bash
uv sync --locked --group test
uv run --locked --no-sync pytest
```

### Build Standalone Executable

```bash
uv sync --locked --group build
uv run --locked --no-sync pyinstaller --clean --noconfirm --onefile --console --name manga-dl --collect-all pyclack --collect-all tldextract --copy-metadata readchar app.py
```
