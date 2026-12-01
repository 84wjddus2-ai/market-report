#!/usr/bin/env python3
"""블로그 HTML의 /*DATA*/ 자리에 build/YYYYMMDD/blog_data.json 을 넣는다.
사용: python3 inject_blog.py blog/draft.html YYYYMMDD  → blog/kospi_YYYYMMDD.html"""
import sys
from pathlib import Path
src, day = Path(sys.argv[1]), sys.argv[2]
data = (Path(__file__).parent / "build" / day / "blog_data.json").read_text(encoding="utf-8")
html = src.read_text(encoding="utf-8")
assert "/*DATA*/" in html, "/*DATA*/ 자리표시가 없습니다"
out = Path(__file__).parent / "blog" / f"kospi_{day}.html"
out.write_text(html.replace("/*DATA*/", data), encoding="utf-8")
print(out)
