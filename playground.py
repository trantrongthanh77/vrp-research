"""Double-click this file on Windows to open the local playground."""

import webbrowser
from http.server import ThreadingHTTPServer
from urllib.request import urlopen

from vrp.r2.__main__ import Handler


def main():
    address = ("127.0.0.1", 8766)
    url = "http://127.0.0.1:8766/"
    try:
        server = ThreadingHTTPServer(address, Handler)
    except OSError:
        with urlopen(url, timeout=2) as result:
            if b"VRP Playground" not in result.read():
                raise RuntimeError(
                    "Port 8766 occupied. Run python -m vrp.r2 --port 8767."
                )
        webbrowser.open(url)
        return
    with server:
        print(url, flush=True)
        print("Keep this window open. Ctrl+C to exit.", flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
