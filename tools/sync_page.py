"""Refresh the two embedded texts, keeping the page usable offline."""
from pathlib import Path
import argparse
import json

ROOT = Path(__file__).resolve().parents[1]
def js_string(file):
    content = (ROOT / file).read_text(encoding="utf-8").strip()
    return json.dumps(content, ensure_ascii=False).replace("<", r"\u003c").replace("\u2028", r"\u2028").replace("\u2029",r"\u2029")

def main():
    flags = argparse.ArgumentParser()
    flags.add_argument("--check", action="store_true")
    args = flags.parse_args()
    html = ROOT / "start.html"
    page = html.read_text(encoding="utf-8")
    start = page.index("const promptText=")
    stop = page.index("\nconst el=id=>",start)
    new = page[:start] + "const promptText=" + js_string("chatgpt/START.md") + ",caseText=" + js_string("examples/springs.md") + ";" + page[stop:]
    if new == page:
        print("Offline page is in sync.")
    elif args.check:
        raise SystemExit("Run python tools/sync_page.py")
    else:
        html.write_bytes(new.encode("utf-8"))
        print("Updated offline page.")
if __name__ == "__main__":
    main()
