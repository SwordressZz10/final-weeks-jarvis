"""Read-only local inventory. No network requests, uploads, moves or deletes."""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

EXT = set(".pdf .ppt .pptx .doc .docx .odt .odp .xls .xlsx .csv .md .txt .rtf .tex .png .jpg .jpeg .heic .webp .mp3 .mp4 .m4a .wav".split())
FOLDERS = ("00 考纲与公式表", "01 课件与笔记", "02 作业原题", "03 参考答案", "04 往年试卷", "05 讨论与补充", None)
RULES = [
    (0, r"公式表|考纲|考试范围|大纲|复习范围|formula\s*sheet|cheat\s*sheet|syllabus|exam\s*(?:scope|outline)"),
    (3, r"答案|题解|解析|解答|\b(?:ans(?:wers?)?|solutions?|sols?|keys?|mark\s*scheme|rubric)(?![a-z])"),
    (4, r"试卷|历年|往年|真题|模拟卷|期中|期末卷|\b(?:finals?|midterms?|exams?|past\s*papers?|quiz(?:zes)?|mock)(?![a-z])"),
    (2, r"习题|作业|练习|\b(?:hw|homework|assignment|pset|problem\s*set|exercise|worksheet)s?(?![a-z])"),
    (5, r"讨论|辅导|补充|\b(?:discussion|tutorial|recitation|lab)s?(?![a-z])"),
    (1, r"课件|讲义|笔记|第\s*\d+\s*[讲章节]|\b(?:lec(?:ture)?|notes?|slides?|week|chapter|unit)s?(?![a-z])"),
]
NUMBER = re.compile(r"(?:\b(?:lecture|lec|week|chapter|unit|l)\s*0*(\d+)(?!\d)|第\s*0*(\d+)\s*[讲章节])")
PRIVATE = re.compile(r"成绩单|花名册|密码|身份证|学号名单|个人信息|\b(?:roster|grades?|passwords?|credentials?|transcripts?)\b")
def norm(s):
    return re.sub(r"[_\W]+", " ", unicodedata.normalize("NFKC", s).casefold()).strip()

def categorize(relative):
    path = Path(relative)
    title = norm(path.stem)
    context = [title] + [norm(s) for s in reversed(path.parts[:-1])]
    if any(PRIVATE.search(part) for part in context):
        return 6, None, "可能含个人资料，请单独确认"
    match = next((m for part in context if (m := NUMBER.search(part))), None)
    number = int(match.group(1) or match.group(2)) if match else None
    # A downloaded answer key may keep the original assignment's filename.
    if any(re.search(RULES[1][1], part) for part in context[1:]) and not re.search(RULES[0][1], title):
        return 3, number, None
    for part in context:
        for i, pattern in RULES:
            if re.search(pattern, part):
                return i, number, None
        if part == title and number is not None and NUMBER.search(title):
            return 1, number, None
    return 6, number, "需查看内容确认分类"

def files(path, label, issues):
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        issues.append({"file": label, "reason": "跳过链接"})
        return
    if path.name.startswith((".", "~$", "_MACOSX")):
        return
    if path.is_dir():
        try:
            children = sorted(path.iterdir(), key=lambda x:x.name.casefold())
        except OSError:
            issues.append({"file": label, "reason": "无法列出目录"})
            return
        for child in children:
            yield from files(child, label + "/" + child.name, issues)
    elif path.is_file() and path.suffix.lower() in EXT:
        yield path, label
    else:
        issues.append({"file": label, "reason": "文件不存在或类型未支持"})

def inventory(paths):
    rows, issues, seen, names = [], [], {}, defaultdict(set)
    for path in paths:
        for p, label in files(path, path.name, issues):
            kind, num, review = categorize(label)
            try:
                before = p.stat()
                digest = hashlib.sha256()
                with p.open("rb") as source:
                    for chunk in iter(lambda:source.read(1024 * 1024), b""):
                        digest.update(chunk)
                after = p.stat()
            except OSError:
                issues.append({"file":label, "reason":"读取失败"})
                continue
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                issues.append({"file":label, "reason":"文件正在更改，请重试"})
                continue
            key = digest.hexdigest()
            if not after.st_size:
                review = "空文件"
            row = {"file":label, "folder":FOLDERS[kind], "lecture_hint":num,
                   "bytes":after.st_size, "sha256":key}
            if review:
                row["review"] = review
            if key in seen:
                row["duplicate_of"] = seen[key]
            elif not review:
                seen[key] = label
            names[(row["folder"],p.name.casefold())].add(key)
            rows.append(row)
    for row in rows:
        if len(names[(row["folder"],Path(row["file"]).name.casefold())]) > 1:
            row["review"] = "同名内容不同，保留各版本并核对"
    rows.sort(key=lambda r:(r["folder"] or "99", r["lecture_hint"] is None, r["lecture_hint"] or 0, r["file"]))
    return {"files":rows, "issues":issues, "counts":dict(Counter(r["folder"] or "待核对" for r in rows))}

if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path)
    args=parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(inventory(args.sources), ensure_ascii=False, indent=2))
