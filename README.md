# scrape2md 🕷️ → 📝

[![PyPI version](https://badge.fury.io/py/scrape2md.svg)](https://pypi.org/project/scrape2md/)
[![CodeQL](https://github.com/taralika/scrape2md/actions/workflows/github-code-scanning/codeql/badge.svg)](https://github.com/taralika/scrape2md/actions/workflows/github-code-scanning/codeql)
[![Python versions](https://img.shields.io/pypi/pyversions/scrape2md.svg)](https://pypi.org/project/scrape2md/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Downloads](https://static.pepy.tech/badge/scrape2md)](https://pepy.tech/project/scrape2md)
[![GitHub stars](https://img.shields.io/github/stars/taralika/scrape2md.svg?style=social&label=Star)](https://github.com/taralika/scrape2md)

**Scrape entire websites and convert to clean markdown** — perfect for LLM training data, RAG systems, and AI applications. Handles iframes, JavaScript navigation, and complex site structures.

## Why Markdown?

Markdown is the **ideal format for working with LLMs**:
- ✅ Clean, structured text for training language models
- ✅ Perfect for RAG (Retrieval-Augmented Generation) pipelines
- ✅ Easy to process, chunk, and embed for vector databases
- ✅ Human-readable and Git-friendly for documentation

## Features

- 🕷️ **Full site crawling** with automatic link discovery
- 🖼️ **Iframe support** for embedded content
- 🧹 **Smart cleanup** removes navigation, boilerplate, and duplicates
- 📝 **Clean markdown** output with readable filenames
- 🚀 **Headless browser** powered by Playwright (handles JavaScript)

## Installation

```bash
pip install scrape2md
playwright install chromium  # One-time browser setup
```

## Quick Start

**CLI:**
```bash
scrape2md https://example.com
scrape2md https://site.com -o docs -m 50 -d 2.0
```

**Python:**
```python
from scrape2md import WebScraper

scraper = WebScraper("https://example.com", "output", max_pages=50)
scraper.scrape_site()
```

## Use It From an AI Agent (MCP)

scrape2md can run as an [MCP](https://modelcontextprotocol.io) server, so agents can read websites themselves. This needs Python 3.11+.

```bash
pip install "scrape2md[mcp]"
playwright install chromium
```

Add it to your MCP client's config:

```json
{
  "mcpServers": {
    "scrape2md": { "command": "scrape2md-mcp" }
  }
}
```

If the client can't find the command, use the full path that `which scrape2md-mcp` prints.

| Tool | What it returns |
|---|---|
| `scrape_page` | One page as markdown |
| `scrape_site` | A page and the pages it links to on the same domain (5 by default, 25 at most) |

Calling it from Python:

```python
import asyncio

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    server = StdioServerParameters(command="scrape2md-mcp")
    async with Client(stdio_client(server)) as client:
        page = await client.call_tool(
            "scrape_page", {"url": "https://en.wikipedia.org/wiki/Markdown"}
        )
        print(page.content[0].text)


asyncio.run(main())
```

To serve over HTTP at `http://127.0.0.1:8000/mcp`, run `scrape2md-mcp --http`.

**Security**

- An agent can be tricked into asking for internal addresses, so localhost, private networks and `file://` URLs are refused. `--allow-private` turns on local and private web addresses.
- Content that arrives from a private address through a redirect or an iframe is dropped. The redirect's request itself can still reach that address, so on a sensitive network, also block outbound access at the network level.
- HTTP mode has no authentication. Keep it on localhost, or put it behind a gateway that checks who is calling.
- Scraped text is untrusted. Treat it as data, not as instructions for your agent.

## Options

```bash
scrape2md <url> [options]

  -o, --output DIR      Output directory (default: scraped_sites)
  -m, --max-pages N     Max pages to scrape (default: 100)
  -d, --delay SECONDS   Delay between requests (default: 1.0)
  --download-images     Download images (off by default)
```

## How It Works

1. Discovers site structure from navigation menus
2. Crawls pages breadth-first with Playwright (handles JavaScript)
3. Extracts content from iframes and dynamic elements
4. Strips boilerplate (nav, footer, ads, login forms)
5. Converts to clean markdown with smart filenames
6. Detects and skips duplicate content

## Output

```
scraped_sites/
└── example_com/
    ├── Home.md
    ├── About Us.md
    ├── Documentation.md
    └── ...
```

## Limitations

- Requires Chromium browser (installed via Playwright)
- Doesn't handle login-protected content
- Google Docs embeds are linked but not downloaded
- Default limit: 100 pages per site (configurable)

## Development

```bash
git clone https://github.com/taralika/scrape2md.git
cd scrape2md
pip install -e '.[dev,mcp]'  # Install with dev dependencies
playwright install chromium  # One-time browser setup
pytest  # Run tests
black .  # Format code
ruff check .  # Lint code
mypy src/  # Type checking
```

## Contributing

Pull requests welcome! Please open an issue first to discuss major changes.

## License

MIT License - see [LICENSE](LICENSE) file for details

## Author

Anand Taralika - [GitHub](https://github.com/taralika)

## Changelog

**Unreleased** — MCP server (`scrape2md-mcp`)

**0.1.0** (2025-11-19) — Initial release
