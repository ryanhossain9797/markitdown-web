# MarkItDown — Serverless Web App

A tiny web app that wraps [microsoft/markitdown](https://github.com/microsoft/markitdown)
and runs entirely on [Vercel](https://vercel.com). Drag in a document, get Markdown back.

- **Frontend:** one static `index.html` (drag-drop upload, rendered + raw preview, copy, download).
- **Backend:** a single Python serverless function at `api/convert.py` — no server to run, scales to zero.

## How it works

```
Browser ──POST raw file bytes──▶  /api/convert (Python, on-demand)
        ◀──── { markdown } ────    └─ MarkItDown().convert(tmpfile)
```

The browser sends the file as the request body with the original name in an
`x-filename` header. The function writes it to `/tmp` with the right extension so
MarkItDown's type detection works, converts it, returns JSON, and shuts down. Files
are processed in memory/tmp and never persisted.

## Supported formats

PDF · DOCX · PPTX · XLSX · XLS · CSV · JSON · XML · HTML · ZIP · EPub · Outlook `.msg`

Defined by the extras in [`requirements.txt`](requirements.txt). Deliberately **excluded**
because they don't fit Vercel's serverless model:

- **Audio transcription** — needs an `ffmpeg` binary.
- **Azure Document Intelligence / Content Understanding** — external service + credentials.
- **Image captioning** — needs an LLM API key (can be added later; see below).

## Deploy

### Option A — Vercel CLI

```bash
npm i -g vercel
vercel          # preview deploy
vercel --prod   # production
```

### Option B — Git import

Push this folder to a GitHub repo, then in the Vercel dashboard: **Add New → Project →
Import**. Vercel auto-detects the static frontend and the Python function — no build
settings needed. It reads `requirements.txt` and `pip install`s at build time.

## Local development

```bash
npm i -g vercel
vercel dev      # serves index.html + runs api/convert.py locally at http://localhost:3000
```

`vercel dev` needs Python 3.12 available on your PATH.

## Limits (worth knowing)

| Limit | Value | Why |
|-------|-------|-----|
| Request body | ~4.5 MB | Vercel serverless hard cap. The UI blocks larger files. |
| Execution time | 60 s (`vercel.json`) | Long PDFs may time out. Hobby tier max is 60 s. |
| Bundle size | 250 MB unzipped | The document extras land ~150–180 MB — comfortably under. |

To handle bigger files you'd upload directly to blob storage (e.g. Vercel Blob) and pass
a URL to the function instead of the raw body.

## Extending it

- **Add image captioning:** `pip`-add the `openai` extra and pass an `llm_client` +
  `llm_model` to `MarkItDown(...)` in `api/convert.py`, reading the key from a Vercel
  env var (`OPENAI_API_KEY`).
- **Add URL / YouTube conversion:** accept a JSON `{ "url": ... }` body and call
  `md.convert(url)`; add the `youtube-transcription` extra to `requirements.txt`.

## Project layout

```
.
├── api/convert.py     # Python serverless function
├── index.html         # static frontend
├── requirements.txt   # MarkItDown + document extras
├── vercel.json        # function maxDuration config
└── .gitignore
```
