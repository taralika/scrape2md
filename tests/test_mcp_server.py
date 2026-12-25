"""Tests for the MCP server."""

import asyncio
import http.server
import os
import socket
import sys
import threading

import pytest

pytest.importorskip("mcp", reason="needs the 'mcp' extra (Python 3.11+)")

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

from scrape2md import mcp_server
from scrape2md.mcp_server import create_server, make_url_check

PARAGRAPH = "<p>" + "Real sentences that make this page worth keeping. " * 16 + "</p>"


def call(server, tool, **arguments):
    """Call a tool the way an agent would and return (is_error, text)."""

    async def run():
        async with Client(server) as client:
            result = await client.call_tool(tool, arguments)
            return result.is_error, result.content[0].text

    return asyncio.run(run())


@pytest.fixture
def site():
    """A small local website. Yields (base URL, list of requested paths)."""
    requested = []
    pages = {
        "/": f"<h1>Front page</h1>{PARAGRAPH}<a href='/second'>Second</a>",
        "/second": f"<h1>Second page</h1><p>Only on page two.</p>{PARAGRAPH}",
        "/short": "<p>Hi</p>",
        "/secret": f"<h1>Internal secret</h1>{PARAGRAPH}",
    }

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            requested.append(self.path)
            port = self.server.server_address[1]
            if self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", f"http://localhost:{port}/secret")
                self.end_headers()
                return
            if self.path == "/framed":
                body = (
                    f"<h1>Outer page</h1>{PARAGRAPH}"
                    f"<iframe src='http://localhost:{port}/secret'></iframe>"
                    "<iframe src='/redirect'></iframe>"
                )
            else:
                body = pages.get(self.path, "")
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", requested
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def only_127_is_public(monkeypatch):
    """Treat 127.0.0.1 as a public host and everything else as private."""
    monkeypatch.setattr(mcp_server, "is_public_host", lambda host: host == "127.0.0.1")


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://localhost/",
        "http://10.0.0.5/",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://2130706433/",
        "http://0.0.0.0/",
        "file:///etc/passwd",
        "ftp://example.com/",
        "http://",
        "not a url",
    ],
)
def test_private_and_non_web_urls_are_rejected(url):
    assert not make_url_check()(url)


def test_public_address_is_allowed():
    assert make_url_check()("https://8.8.8.8/")


def test_host_with_any_private_address_is_rejected(monkeypatch):
    infos = [(None, None, None, "", (ip, 0)) for ip in ("8.8.8.8", "10.0.0.1")]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: infos)
    assert not make_url_check()("https://mixed.example/")


def test_allow_private_still_rejects_files():
    url_allowed = make_url_check(allow_private=True)
    assert url_allowed("http://localhost:3000/")
    assert not url_allowed("file:///etc/passwd")


def test_private_url_is_refused_without_a_request(site):
    base, requested = site
    is_error, text = call(create_server(), "scrape_page", url=base)
    assert is_error
    assert "public internet" in text
    assert requested == []


def test_scrape_page_returns_one_page(site):
    base, _ = site
    is_error, text = call(create_server(allow_private=True), "scrape_page", url=base)
    assert not is_error
    assert text.startswith(f"# Source: {base}")
    assert "Front page" in text
    assert "Only on page two" not in text


def test_scrape_site_follows_links(site, monkeypatch):
    monkeypatch.setattr(mcp_server, "SITE_DELAY", 0)
    base, _ = site
    is_error, text = call(create_server(allow_private=True), "scrape_site", url=base)
    assert not is_error
    assert "Front page" in text
    assert "Only on page two" in text


def test_long_results_say_they_were_cut(site):
    base, _ = site
    server = create_server(allow_private=True)
    is_error, text = call(server, "scrape_site", url=base, max_pages=2, max_chars=1000)
    assert not is_error
    assert "Cut at 1000 of" in text


def test_empty_page_is_an_error(site):
    base, _ = site
    is_error, text = call(create_server(allow_private=True), "scrape_page", url=f"{base}/short")
    assert is_error
    assert "too little text" in text


def test_page_limit_is_enforced(site):
    base, _ = site
    is_error, _ = call(create_server(allow_private=True), "scrape_site", url=base, max_pages=1000)
    assert is_error


def test_redirect_to_private_host_returns_nothing(site, only_127_is_public):
    base, _ = site
    is_error, text = call(create_server(), "scrape_page", url=f"{base}/redirect")
    assert is_error
    assert "not allowed" in text
    assert "Internal secret" not in text


def test_iframes_from_private_hosts_are_left_out(site, only_127_is_public):
    base, _ = site
    is_error, text = call(create_server(), "scrape_page", url=f"{base}/framed")
    assert not is_error
    assert "Outer page" in text
    assert "Internal secret" not in text


def test_stdio_server_end_to_end(site):
    """Start the real command and call it over stdio, as a desktop agent does."""
    base, _ = site
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "scrape2md.mcp_server", "--allow-private"],
        env=dict(os.environ),  # Keeps PLAYWRIGHT_BROWSERS_PATH, if it is set
    )

    async def run():
        async with Client(stdio_client(params)) as client:
            tools = [tool.name for tool in (await client.list_tools()).tools]
            result = await client.call_tool("scrape_page", {"url": base})
            return tools, result.content[0].text

    tools, text = asyncio.run(run())
    assert tools == ["scrape_page", "scrape_site"]
    assert "Front page" in text
