import requests
from pathlib import Path
import re


def greenhouse_api_from_seed(seed: str) -> str | None:
    m = re.search(r"greenhouse\.io/(?:job-boards\.)?([^/\s]+)", seed)
    if not m:
        m = re.search(r"boards\.greenhouse\.io/([^/\s]+)", seed)
    if not m:
        return None
    token = m.group(1)
    return f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"


def main():
    seeds = [l.strip() for l in Path("seeds.txt").read_text().splitlines() if l.strip() and not l.strip().startswith("#")]
    bad = []
    for s in seeds:
        try:
            api = greenhouse_api_from_seed(s)
            url = api if api else s
            r = requests.get(url, timeout=15, allow_redirects=True)
            ok = (r.status_code < 400)
            print(f"[{'OK' if ok else 'BAD'}] {r.status_code} {s}")
            if not ok:
                bad.append((r.status_code, s))
        except Exception as e:
            print(f"[BAD] {type(e).__name__} {s}")
            bad.append((-1, s))

    if bad:
        print("\nBad seeds:")
        for code, s in bad:
            print(f"  {code} {s}")

if __name__ == "__main__":
    main()
