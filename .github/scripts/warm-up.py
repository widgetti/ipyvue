"""Start what the first ui-tests start, so that they don't start it cold.

The ui-test job runs this while it waits for the build job. Each pytest worker starts
all servers (solara, voila, jupyter), in both ui-test jobs.
"""

import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

# importing them compiles and loads what the servers import
import ipyvuetify  # noqa: F401
import jupyterlab  # noqa: F401
import notebook  # noqa: F401
import solara.server.app  # noqa: F401
import voila.app  # noqa: F401
from playwright.sync_api import sync_playwright

APP = """
import solara


@solara.component
def Page():
    solara.Text("warm")
"""

SERVERS = {
    "http://localhost:8891/": ["solara", "run", "{app}", "--port=8891", "--no-open"],
    "http://localhost:8890/lab": [
        "jupyter",
        "lab",
        "--no-browser",
        "--port=8890",
        "--ServerApp.token=",
    ],
}
URLS = [*SERVERS, "http://localhost:8890/tree"]


def wait_for(url):
    for _ in range(120):
        try:
            urllib.request.urlopen(url)
            return
        except OSError:
            time.sleep(0.5)


def main():
    app = Path(tempfile.mkdtemp()) / "warm_up_app.py"
    app.write_text(APP)
    servers = [
        subprocess.Popen(
            [arg.format(app=app) for arg in command],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for command in SERVERS.values()
    ]
    try:
        with sync_playwright() as p:
            page = p.chromium.launch().new_page()
            for url in URLS:
                wait_for(url)
                page.goto(url)
    finally:
        for server in servers:
            server.terminate()


if __name__ == "__main__":
    main()
