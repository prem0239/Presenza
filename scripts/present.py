"""Boot the disposable presentation mode, including on a laptop without Internet."""
import argparse
import os
import sys
import threading
import time
import webbrowser
from urllib.request import urlopen


def open_demo():
    for _ in range(100):
        try:
            with urlopen("http://127.0.0.1:8000/api/config", timeout=1) as response:
                import json
                if json.load(response).get("preview") is True:
                    webbrowser.open("http://127.0.0.1:8000")
                return
        except OSError:
            time.sleep(.15)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cloud", action="store_true", help="Require HTTPS origin and preview mode")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a local browser")
    args = parser.parse_args()
    if args.cloud:
        if os.getenv("PRESENZA_ENV") != "preview" or not os.getenv("PRESENZA_ORIGIN","").startswith("https://"):
            sys.exit("Set preview mode and its HTTPS origin first.")
        if hasattr(os, "getuid") and os.getuid() == 0:
            os.setgroups([])
            os.setgid(65534)
            os.setuid(65534)
    else:
        for key in list(os.environ):
            if key.startswith("PRESENZA_"):
                del os.environ[key]
        os.environ.update(PRESENZA_ENV="preview", PRESENZA_ORIGIN="http://127.0.0.1:8000")
        if not args.no_browser:
            threading.Thread(target=open_demo, daemon=True).start()
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0" if args.cloud else "127.0.0.1",
                port=8000, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
