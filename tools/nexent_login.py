"""Create a private local Nexent Mozilla cookie jar without logging credentials."""

from __future__ import annotations

import argparse
import getpass
import http.cookiejar
import json
import urllib.request
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:3000/api")
    parser.add_argument("--cookie-jar", required=True, type=Path)
    args = parser.parse_args()
    email = input("Nexent account email: ").strip()
    password = getpass.getpass("Nexent password (hidden): ")
    jar = http.cookiejar.MozillaCookieJar(str(args.cookie_jar))
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar)
    )
    request = urllib.request.Request(
        args.base_url.rstrip("/") + "/user/signin",
        data=json.dumps({"email": email, "password": password}).encode(),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with opener.open(request, timeout=30) as response:
        json.load(response)
    if not list(jar):
        raise RuntimeError("No session cookie returned; check the target sign-in configuration.")
    args.cookie_jar.parent.mkdir(parents=True, exist_ok=True)
    jar.save(ignore_discard=True, ignore_expires=True)
    print("Session saved privately. Do not add this cookie file to the submission or Git.")


if __name__ == "__main__":
    main()
