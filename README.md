# GrabbyTube

A list oriented dirty video archiving application. These days content is removed regularly from the public square maliciously for the purposes of preventing unauthorized ideas and information from propagating, therefore archiving is important.

GrabbyTube takes a list of YouTube videos, downloads the audio, converts it to MP3 (160k CBR by default, configurable), and keeps a catalog of what it has. It shares its cache directory with DrivePod, exposes a REST API for queueing and library management, and can hand a track to the tunester pipeline for a studio-quality replacement.

## Layout

| Path | Purpose |
|------|---------|
| `api/routes.py` | FastAPI routes: queue, jobs, tracks, reset-source, tunester batch |
| `db.py` | SQLite catalog + LLM duplicate detection |
| `processor.py` | Download/convert worker loop |
| `config.py` | Pydantic settings (`GRABBY_*` env vars) |
| `static/` | Web UI (library cards, sources panel, retune queue) |
| `Dockerfile` / `docker-compose.yml` | Container build and deployment |

## Configuration

Settings come from environment variables (see `.env.example`): output directory, audio format/bitrate, concurrency, and the tunester pipeline URL.

## License

MIT — see [LICENSE](LICENSE).