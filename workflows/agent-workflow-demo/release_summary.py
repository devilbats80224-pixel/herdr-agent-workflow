#!/usr/bin/env python3
"""發布交接摘要產生器（練習用，僅用 Python 3.11+ 標準庫，不連網）。

用法：
    python3 workflows/agent-workflow-demo/release_summary.py INPUT --out-dir DIR

INPUT 為 UTF-8 JSON（可用 "-" 讀標準輸入），輸出 DIR/release-summary.md 與
DIR/release-summary.html（自足離線，無外部資源）。

輸入形狀（虛構資料）：
    {
      "version": "非空字串",
      "changes": ["字串", ...],       # 省略 = 空
      "risks": ["字串", ...],         # 省略 = 空
      "next_steps": ["字串", ...],    # 省略 = 空
      "tests": [                      # 省略 = 空
        {"name": "...", "status": "pass" | "fail", "evidence": "..."}
      ]
    }

判定規則：
  * 單筆測試的 name / status / evidence 任一無效 => 未驗證（不會算通過）。
  * 同名且各自有效的 pass 與 fail 同時存在 => 待釐清，兩筆證據都保留。
  * 輸入無效或空白 => 非零結束碼、stderr 可讀訊息，且不寫入任何新報告。

報告內容只在 build_report() 計算一次；Markdown 與 HTML 兩個 renderer 只負責排版。
輸入內容一律視為資料：不執行、不解讀為指令。
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info < (3, 11):  # pragma: no cover
    sys.exit("錯誤：需要 Python 3.11 或更新版本。")

MD_NAME = "release-summary.md"
HTML_NAME = "release-summary.html"
MAX_INPUT_BYTES = 5 * 1024 * 1024

# 四種狀態：代碼 -> (繁中標籤, 符號, 說明)。符號讓不靠顏色也能辨識。
PASS, FAIL, UNVERIFIED, CLARIFY = "pass", "fail", "unverified", "clarify"
STATUS_LABEL = {PASS: "通過", FAIL: "失敗", UNVERIFIED: "未驗證", CLARIFY: "待釐清"}
STATUS_ICON = {PASS: "✔", FAIL: "✖", UNVERIFIED: "？", CLARIFY: "≠"}
STATUS_HINT = {
    PASS: "有效證據顯示通過",
    FAIL: "有效證據顯示失敗",
    UNVERIFIED: "證據缺漏或無效，不能視為通過",
    CLARIFY: "同名測項出現互相矛盾的通過與失敗",
}
# 詳列順序：風險高者在前（失敗 > 待釐清 > 未驗證 > 通過）；同級維持輸入順序。
STATUS_ORDER = [FAIL, CLARIFY, UNVERIFIED, PASS]

SECTION_TITLES = {
    "changes": "變更內容",
    "risks": "風險",
    "next_steps": "下一步",
}
EMPTY_TEXT = {
    "changes": "本次輸入沒有列出變更。",
    "risks": "本次輸入沒有列出風險（不代表沒有風險，請與發布負責人確認）。",
    "next_steps": "本次輸入沒有列出下一步。",
    "tests": "本次輸入沒有任何測試紀錄，因此無法判定通過；請視為尚未驗證。",
}


class InputError(Exception):
    """輸入無效；訊息會原樣印到 stderr。"""


# --------------------------------------------------------------------------
# 資料模型與驗證（報告邏輯唯一來源）
# --------------------------------------------------------------------------
@dataclass
class TestEntry:
    number: int  # 在輸入 tests 陣列中的 1 起算編號
    name: str
    status: str  # PASS / FAIL / UNVERIFIED / CLARIFY
    evidence: str
    reasons: list[str] = field(default_factory=list)  # 未驗證原因
    declared: str = ""  # 輸入宣稱的 status（原樣，供對照）
    exact_name: str = ""
    conflict_with: list[int] = field(default_factory=list)


@dataclass
class Report:
    version: str
    changes: list[str]
    risks: list[str]
    next_steps: list[str]
    tests: list[TestEntry]  # 已依 STATUS_ORDER 排序
    counts: dict[str, int]
    headline_level: str  # "ok" | "warn" | "bad"
    headline: str


_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f‪-‮⁦-⁩]")


def clean(text: str) -> str:
    """移除控制字元與雙向覆寫字元，統一換行；保留一般換行與 tab。"""
    try:
        text.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise InputError("文字含無效 Unicode，無法輸出 UTF-8。") from None
    return _CTRL.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))


def _str_list(data: dict, key: str) -> list[str]:
    value = data.get(key, [])
    if not isinstance(value, list):
        raise InputError(f"欄位 {key} 必須是字串陣列。")
    out: list[str] = []
    for i, item in enumerate(value, 1):
        if not isinstance(item, str):
            raise InputError(f"欄位 {key} 的第 {i} 項必須是字串。")
        item = clean(item).strip()
        if item:
            out.append(item)
    return out


def _parse_test(number: int, raw: object) -> TestEntry:
    if not isinstance(raw, dict):
        raise InputError(f"欄位 tests 的第 {number} 項必須是 JSON 物件。")
    reasons: list[str] = []

    def test_text(key: str) -> str:
        value = raw.get(key)
        if not isinstance(value, str):
            return ""
        try:
            return clean(value).strip()
        except InputError:
            return ""

    name_raw = raw.get("name")
    name = test_text("name")
    if not name:
        reasons.append("name 缺少、空白或無效")

    status_raw = raw.get("status")
    if status_raw not in (PASS, FAIL):
        reasons.append("status 必須是 pass 或 fail")
    declared = test_text("status")

    evidence = test_text("evidence")
    if not evidence:
        reasons.append("evidence 缺少、空白或無效")

    status = UNVERIFIED if reasons else status_raw
    return TestEntry(number, name, status, evidence, reasons, declared,
                     exact_name=name_raw if isinstance(name_raw, str) else "")


def build_report(data: object) -> Report:
    if not isinstance(data, dict):
        raise InputError("頂層必須是 JSON 物件。")
    version = data.get("version")
    if not isinstance(version, str) or not clean(version).strip():
        raise InputError("欄位 version 必須是非空字串。")
    version = clean(version).strip()

    changes = _str_list(data, "changes")
    risks = _str_list(data, "risks")
    next_steps = _str_list(data, "next_steps")

    raw_tests = data.get("tests", [])
    if not isinstance(raw_tests, list):
        raise InputError("欄位 tests 必須是物件陣列。")
    tests = [_parse_test(i, t) for i, t in enumerate(raw_tests, 1)]

    # 同名且各自有效的 pass 與 fail => 兩邊都標待釐清，保留證據。
    groups: dict[str, list[TestEntry]] = {}
    for t in tests:
        if t.status in (PASS, FAIL):
            groups.setdefault(t.exact_name, []).append(t)
    for members in groups.values():
        if {m.status for m in members} == {PASS, FAIL}:
            for m in members:
                m.status = CLARIFY
                m.conflict_with = [o.number for o in members if o.declared != m.declared]

    counts = {s: 0 for s in STATUS_ORDER}
    for t in tests:
        counts[t.status] += 1

    if counts[FAIL]:
        level, headline = "bad", "有測試失敗，不建議放行。"
    elif counts[CLARIFY]:
        level, headline = "warn", "有測項結果互相矛盾，需先釐清。"
    elif counts[UNVERIFIED]:
        level, headline = "warn", "有測項未驗證，不能視為全數通過。"
    elif not tests:
        level, headline = "warn", "沒有任何測試證據，視為未驗證。"
    else:
        level, headline = "ok", "所有測項均有證據且通過。"

    tests.sort(key=lambda t: (STATUS_ORDER.index(t.status), t.number))
    return Report(version, changes, risks, next_steps, tests, counts, level, headline)


# --------------------------------------------------------------------------
# Markdown renderer
# --------------------------------------------------------------------------
_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+!|~>$])")


def md(text: str) -> str:
    """把動態字串轉成安全的 Markdown 行內文字（跳脫標記、HTML、換行）。"""
    text = re.sub(r"\s*\n\s*", " ", text)
    text = html.escape(text, quote=False)
    text = _MD_SPECIAL.sub(r"\\\1", text)
    text = re.sub(r"^(\s*)(-+|=+)(?=\s|$)", r"\1\\\2", text)
    return re.sub(r"^(\s*\d+)(\.)(?=\s|$)", r"\1\\\2", text)


def _md_items(items: list[str], empty: str) -> list[str]:
    if not items:
        return [f"_{empty}_", ""]
    return [f"- {md(i)}" for i in items] + [""]


def render_markdown(r: Report) -> str:
    L: list[str] = [f"# 發布交接摘要：{md(r.version)}", "", f"**結論：{r.headline}**", ""]
    L += ["## 測試狀態總覽", ""]
    for s in STATUS_ORDER:
        L.append(f"- {STATUS_ICON[s]} {STATUS_LABEL[s]}：{r.counts[s]}（{STATUS_HINT[s]}）")
    L.append("")

    L += ["## 測試證據", ""]
    if not r.tests:
        L += [f"_{EMPTY_TEXT['tests']}_", ""]
    for t in r.tests:
        title = md(t.name) if t.name else "（名稱缺少或無效）"
        L.append(f"### #{t.number} {title} — {STATUS_ICON[t.status]} {STATUS_LABEL[t.status]}")
        L.append("")
        if t.status == UNVERIFIED:
            L.append(f"- 原因：{'；'.join(t.reasons)}")
            if t.declared:
                L.append(f"- 輸入宣稱的 status：{md(t.declared)}（不採信）")
        if t.status == CLARIFY:
            others = "、".join(f"#{n}" for n in t.conflict_with)
            L.append(f"- 與 {others} 同名但結果相反（本項宣告：{t.declared}）")
        L.append(f"- 證據：{md(t.evidence) if t.evidence else '（無）'}")
        L.append("")

    for key, items in (("changes", r.changes), ("risks", r.risks), ("next_steps", r.next_steps)):
        L += [f"## {SECTION_TITLES[key]}", ""]
        L += _md_items(items, EMPTY_TEXT[key])

    return "\n".join(L).rstrip() + "\n"


# --------------------------------------------------------------------------
# HTML renderer（所有動態字串經 esc()）
# --------------------------------------------------------------------------
def esc(text: str) -> str:
    return html.escape(text, quote=True)


_CSS = """
:root{--bg:#f5f6f8;--card:#fff;--ink:#1c2230;--muted:#5b6475;--line:#dde1e8;
--pass:#0f7b3f;--pass-bg:#e6f5ec;--fail:#b3261e;--fail-bg:#fdeceb;
--unv:#8a5a00;--unv-bg:#fff4dc;--clr:#5b3fb3;--clr-bg:#efeaff;--accent:#24407a}
@media (prefers-color-scheme:dark){:root{--bg:#12151b;--card:#1b2029;--ink:#e8ebf1;
--muted:#a3abbb;--line:#2e3542;--pass:#6fd39b;--pass-bg:#13301f;--fail:#ff8d85;
--fail-bg:#3a1917;--unv:#ffcb6b;--unv-bg:#38290a;--clr:#bba8ff;--clr-bg:#28204a;--accent:#9db7f5}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-size:17px;line-height:1.75;
font-family:-apple-system,"PingFang TC","Noto Sans TC","Microsoft JhengHei",
"Segoe UI",system-ui,sans-serif}
.wrap{max-width:900px;margin:0 auto;padding:32px 20px 64px}
header.top{margin-bottom:24px}
.eyebrow{color:var(--muted);font-size:.85rem;letter-spacing:.08em}
h1{margin:.2em 0 .3em;font-size:1.9rem;line-height:1.3;overflow-wrap:anywhere}
h1 .ver{color:var(--accent)}
h2{font-size:1.25rem;margin:2.2em 0 .7em;padding-bottom:.35em;border-bottom:2px solid var(--line)}
.banner{display:flex;gap:.7em;align-items:flex-start;padding:14px 18px;border-radius:12px;
font-weight:600;border:1px solid var(--line)}
.banner.ok{background:var(--pass-bg);color:var(--pass)}
.banner.warn{background:var(--unv-bg);color:var(--unv)}
.banner.bad{background:var(--fail-bg);color:var(--fail)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;
margin:20px 0 0;padding:0;list-style:none}
.stat{background:var(--card);border:1px solid var(--line);border-top:5px solid var(--line);
border-radius:12px;padding:12px 16px}
.stat .n{font-size:2rem;font-weight:700;line-height:1.2}
.stat .l{font-weight:600}
.stat .h{color:var(--muted);font-size:.82rem;line-height:1.5}
.s-pass{border-top-color:var(--pass)}.s-pass .n,.s-pass .l{color:var(--pass)}
.s-fail{border-top-color:var(--fail)}.s-fail .n,.s-fail .l{color:var(--fail)}
.s-unverified{border-top-color:var(--unv)}.s-unverified .n,.s-unverified .l{color:var(--unv)}
.s-clarify{border-top-color:var(--clr)}.s-clarify .n,.s-clarify .l{color:var(--clr)}
.tests{display:grid;gap:14px;padding:0;margin:0;list-style:none}
.test{background:var(--card);border:1px solid var(--line);border-left:6px solid var(--line);
border-radius:12px;padding:14px 18px;break-inside:avoid}
.test.s-pass{border-left-color:var(--pass)}.test.s-fail{border-left-color:var(--fail)}
.test.s-unverified{border-left-color:var(--unv)}.test.s-clarify{border-left-color:var(--clr)}
.test h3{margin:0 0 .4em;font-size:1.05rem;display:flex;flex-wrap:wrap;gap:.5em;align-items:center}
.num{color:var(--muted);font-weight:400}
.nm{min-width:0;max-width:100%;overflow-wrap:anywhere}
.badge{display:inline-block;font-size:.85rem;font-weight:700;padding:1px 10px;border-radius:999px}
.badge.s-pass{background:var(--pass-bg);color:var(--pass)}
.badge.s-fail{background:var(--fail-bg);color:var(--fail)}
.badge.s-unverified{background:var(--unv-bg);color:var(--unv)}
.badge.s-clarify{background:var(--clr-bg);color:var(--clr)}
dl{margin:0}dt{font-size:.8rem;color:var(--muted);margin-top:.5em}
dd{margin:0;white-space:pre-wrap;overflow-wrap:anywhere}
dd.ev{background:var(--bg);border-radius:8px;padding:8px 12px;margin-top:2px}
.note{font-size:.92rem;color:var(--muted)}
.lst{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:0;
padding:12px 18px 12px 40px}
.lst li{margin:.35em 0;overflow-wrap:anywhere;white-space:pre-wrap}
.empty{border:2px dashed var(--line);border-radius:12px;padding:16px 18px;color:var(--muted)}
footer{margin-top:3em;color:var(--muted);font-size:.85rem}
@media (max-width:520px){body{font-size:16px}.wrap{padding:20px 14px 48px}h1{font-size:1.5rem}}
@media print{:root{--bg:#fff;--card:#fff}body{font-size:12pt;color:#000}
.wrap{max-width:none;padding:0}.test,.stat,.lst,.banner{box-shadow:none}
h2{break-after:avoid}.stat,.test,.banner{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
""".strip()


def _html_list(items: list[str], empty: str) -> str:
    if not items:
        return f'<p class="empty">{esc(empty)}</p>'
    return '<ul class="lst">' + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"


def _html_test(t: TestEntry) -> str:
    name = esc(t.name) if t.name else "（名稱缺少或無效）"
    parts = [
        f'<li class="test s-{t.status}">',
        f'<h3><span class="num">#{t.number}</span><span class="nm">{name}</span>'
        f'<span class="badge s-{t.status}">{STATUS_ICON[t.status]} {STATUS_LABEL[t.status]}</span></h3>',
        "<dl>",
    ]
    if t.status == UNVERIFIED:
        parts.append(f"<dt>未驗證原因</dt><dd>{esc('；'.join(t.reasons))}</dd>")
        if t.declared:
            parts.append(f"<dt>輸入宣稱的 status（不採信）</dt><dd>{esc(t.declared)}</dd>")
    if t.status == CLARIFY:
        others = "、".join(f"#{n}" for n in t.conflict_with)
        parts.append(
            f"<dt>待釐清</dt><dd>與 {esc(others)} 同名但結果相反（本項宣告：{esc(t.declared)}）。"
            "兩筆證據都保留，請人工核對。</dd>"
        )
    ev = esc(t.evidence) if t.evidence else "（無）"
    parts.append(f'<dt>證據</dt><dd class="ev">{ev}</dd></dl></li>')
    return "".join(parts)


def render_html(r: Report) -> str:
    stats = "".join(
        f'<li class="stat s-{s}"><div class="n">{r.counts[s]}</div>'
        f'<div class="l">{STATUS_ICON[s]} {STATUS_LABEL[s]}</div>'
        f'<div class="h">{esc(STATUS_HINT[s])}</div></li>'
        for s in STATUS_ORDER
    )
    if r.tests:
        tests_html = '<ol class="tests" style="list-style:none">' + "".join(
            _html_test(t) for t in r.tests
        ) + "</ol>"
    else:
        tests_html = f'<p class="empty">{esc(EMPTY_TEXT["tests"])}</p>'
    icon = {"ok": "✔", "warn": "！", "bad": "✖"}[r.headline_level]
    sections = "".join(
        f"<section><h2>{SECTION_TITLES[k]}</h2>{_html_list(items, EMPTY_TEXT[k])}</section>"
        for k, items in (
            ("changes", r.changes),
            ("risks", r.risks),
            ("next_steps", r.next_steps),
        )
    )
    return (
        '<!DOCTYPE html>\n<html lang="zh-Hant">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<meta http-equiv=\"Content-Security-Policy\" "
        "content=\"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">\n"
        f"<title>發布交接摘要｜{esc(r.version)}</title>\n<style>\n{_CSS}\n</style>\n</head>\n<body>\n"
        '<main class="wrap">\n<header class="top">\n<div class="eyebrow">發布交接摘要</div>\n'
        f'<h1>版本 <span class="ver">{esc(r.version)}</span></h1>\n'
        f'<div class="banner {r.headline_level}" role="status"><span aria-hidden="true">{icon}</span>'
        f"<span>{esc(r.headline)}</span></div>\n"
        f'<ul class="stats" aria-label="測試狀態統計">{stats}</ul>\n</header>\n'
        f"<section><h2>測試證據</h2>{tests_html}</section>\n{sections}\n"
        "<footer>本頁為離線靜態頁，內容皆為輸入資料的呈現，不包含任何可執行指令。"
        "詳列順序：失敗、待釐清、未驗證、通過；編號對應輸入中的測試順序。</footer>\n"
        "</main>\n</body>\n</html>\n"
    )


# --------------------------------------------------------------------------
# I/O
# --------------------------------------------------------------------------
def _reject_constant(name: str):
    raise ValueError(f"不接受的數值常數 {name}")


def load_input(path: str) -> object:
    try:
        if path == "-":
            raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        else:
            with open(path, "rb") as fh:
                raw = fh.read(MAX_INPUT_BYTES + 1)
    except OSError as exc:
        raise InputError(f"無法讀取輸入：{exc.strerror or exc}（{path}）") from None
    if len(raw) > MAX_INPUT_BYTES:
        raise InputError("輸入超過 5 MB 上限。")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputError("輸入不是有效的 UTF-8 文字。") from None
    if not text.strip():
        raise InputError("輸入是空白，沒有可處理的內容。")
    try:
        return json.loads(text, parse_constant=_reject_constant)
    except (ValueError, RecursionError) as exc:
        raise InputError(f"輸入不是有效的 JSON：{exc}") from None


def write_reports(out_dir: Path, md_text: str, html_text: str) -> list[Path]:
    """先完整寫成暫存檔再改名；任何一步失敗都清掉本次新增的檔案。"""
    created_dir = not out_dir.exists()
    if out_dir.exists() and not out_dir.is_dir():
        raise OSError(f"輸出路徑不是資料夾：{out_dir}")
    targets = [(out_dir / MD_NAME, md_text), (out_dir / HTML_NAME, html_text)]
    pre_existing = {p: p.exists() for p, _ in targets}
    backups: dict[Path, bytes] = {}
    temps: list[str] = []
    replaced: list[Path] = []
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        for path, text in targets:
            fd, tmp = tempfile.mkstemp(prefix=".release-summary-", suffix=".tmp", dir=out_dir)
            temps.append(tmp)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        for (path, _), tmp in zip(targets, temps):
            if pre_existing[path]:
                backups[path] = path.read_bytes()
            os.replace(tmp, path)
            replaced.append(path)
    except BaseException:
        for path in replaced:
            if path in backups:
                path.write_bytes(backups[path])
            else:
                path.unlink(missing_ok=True)
        for tmp in temps:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        if created_dir:
            try:
                out_dir.rmdir()
            except OSError:
                pass
        raise
    return [p for p, _ in targets]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="由 JSON 發布資料產生繁中 Markdown 與離線 HTML 發布交接摘要。"
    )
    ap.add_argument("input", help='輸入 JSON 檔路徑（"-" 表示標準輸入）')
    ap.add_argument("--out-dir", required=True, help="輸出資料夾（不存在會建立）")
    args = ap.parse_args(argv)

    try:
        report = build_report(load_input(args.input))
        md_text = render_markdown(report)
        html_text = render_html(report)
    except InputError as exc:
        print(f"錯誤：{exc}", file=sys.stderr)
        return 2

    try:
        paths = write_reports(Path(args.out_dir), md_text, html_text)
    except OSError as exc:
        print(f"錯誤：無法寫入報告：{exc}", file=sys.stderr)
        return 1
    for p in paths:
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
