# -*- coding: utf-8 -*-
"""CLI tự động: tải báo cáo theo mã -> trích xuất -> học giọng văn -> brief.

Ví dụ:
    python -m report_intel.cli pipeline --tickers DHC,BCM
    python -m report_intel.cli download --watchlist config/watchlist.yaml
    python -m report_intel.cli extract
    python -m report_intel.cli learn-voice
    python -m report_intel.cli brief --tickers DHC
    python -m report_intel.cli self-test
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sqlite3
import sys
import threading
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional

from . import downloader_core as core
from .brief import render_brief
from .extract import extract_report, read_document_text
from .voice import aggregate_metrics, render_voice_profile, style_metrics

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "data" / "reports"
DEFAULT_KNOWLEDGE = ROOT / "knowledge"
REPORT_EXTS = {".pdf", ".docx", ".doc", ".xlsx", ".xls"}


def load_watchlist(path: Path) -> List[Dict[str, object]]:
    """Đọc watchlist YAML; thiếu PyYAML thì dùng parser tối giản cho đúng format mẫu."""
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        items = data.get("tickers") or []
        out: List[Dict[str, object]] = []
        for item in items:
            if isinstance(item, str):
                out.append({"ticker": item.upper()})
            elif isinstance(item, dict) and item.get("ticker"):
                item = dict(item)
                item["ticker"] = str(item["ticker"]).upper()
                out.append(item)
        return out
    except ImportError:
        out = []
        current: Optional[Dict[str, object]] = None
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("- ticker:"):
                current = {"ticker": stripped.split(":", 1)[1].strip().upper()}
                out.append(current)
            elif current is not None and ":" in stripped and not stripped.startswith("#"):
                key, _, value = stripped.partition(":")
                current[key.strip()] = value.strip().strip('"')
        return out


def resolve_watch(args: argparse.Namespace) -> List[Dict[str, object]]:
    watch = load_watchlist(Path(args.watchlist))
    if getattr(args, "tickers", ""):
        wanted = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
        by_ticker = {str(w["ticker"]): w for w in watch}
        return [by_ticker.get(t, {"ticker": t}) for t in wanted]
    return watch


# ---------------------------------------------------------------- download
def cmd_download(args: argparse.Namespace) -> int:
    watch = resolve_watch(args)
    tickers = [str(w["ticker"]) for w in watch]
    if not tickers and not args.all_tickers:
        print("Chưa có mã nào: thêm --tickers DHC,BCM hoặc điền config/watchlist.yaml, "
              "hoặc --all-tickers để tải mọi mã như bản Tkinter gốc.")
        return 2

    end = core.parse_vn_date(args.end) if args.end else date.today()
    start = core.parse_vn_date(args.start) if args.start else end - timedelta(days=args.lookback_days)
    if not start or not end or start > end:
        print("Khoảng ngày không hợp lệ. Dùng --start dd/mm/yyyy --end dd/mm/yyyy.")
        return 2

    sources = []
    if args.sources in ("both", "cafef"):
        sources.append(core.BASE_URL)
    if args.sources in ("both", "vietstock"):
        sources.append(core.VIETSTOCK_BASE_URL)

    out_dir = Path(args.output)
    core.ensure_dir(out_dir)

    # Ưu tiên sử dụng lại kho đã có (chốt 30/12/2026): kiểm kê báo cáo hợp lệ
    # đã tải, khử trùng sha256, TRƯỚC khi chạm mạng. Đủ mục tiêu thì bỏ qua
    # hẳn bước quét nguồn; thiếu mã nào chỉ quét mã đó. Chỉ khi người dùng
    # chủ động --refresh (hoặc --no-cache) mới quét lại để tìm báo cáo mới
    # hơn, và ngay cả khi đó cache theo report_url/file vẫn chặn tải lại
    # báo cáo đã biết.
    refresh = bool(getattr(args, "refresh", False) or args.no_cache)
    download_tickers = list(tickers)
    if tickers and not args.all_tickers and args.max_per_ticker > 0:
        existing = _count_reports_per_ticker(
            out_dir, tickers, Path(args.knowledge))
        deficit = _broker_deficit(existing, args.max_per_ticker)
        print(f"[DÙNG LẠI] Kho đã có {existing} báo cáo hợp lệ "
              f"(mục tiêu {args.max_per_ticker}/mã).")
        if not refresh:
            if not deficit:
                print("[DÙNG LẠI] Mọi mã đã đủ báo cáo trong kho, "
                      "bỏ qua tải mới. Thêm --refresh nếu muốn kiểm tra "
                      "báo cáo mới hơn.")
                return 0
            download_tickers = [t for t in tickers if t in deficit]
            print(f"[DÙNG LẠI] Chỉ tải bổ sung phần còn thiếu {deficit}; "
                  "mã đã đủ không quét lại.")
        else:
            print("[REFRESH] Quét nguồn để tìm báo cáo mới hơn; báo cáo đã "
                  "có trong cache/file sẽ được bỏ qua, không tải lại.")

    stop_event = threading.Event()
    lock = threading.Lock()
    cache_hits: Counter = Counter()
    per_ticker_seen: Dict[str, set] = defaultdict(set)
    status_counts: Counter = Counter()

    def maybe_stop() -> None:
        # Tự dừng 1: mỗi nguồn đạt quota cache (giữ nguyên cơ chế AUTO_STOP_CACHE50).
        if args.cache_stop > 0 and len(cache_hits) >= len(sources) and \
                all(cache_hits[s] >= args.cache_stop for s in
                    ("cafef", "vietstock")[:len(sources)] if s in cache_hits):
            if all(cache_hits.get(s, 0) >= args.cache_stop
                   for s in (["cafef", "vietstock"] if len(sources) == 2 else
                             ["vietstock" if core.is_vietstock_url(sources[0]) else "cafef"])):
                print(f"AUTO STOP: cache mỗi nguồn đã đạt {args.cache_stop}.")
                stop_event.set()
                return
        # Tự dừng 2: mọi mã cần tải bổ sung đã đủ số báo cáo yêu cầu.
        if download_tickers and args.max_per_ticker > 0 and all(
                len(per_ticker_seen.get(t, set())) >= args.max_per_ticker
                for t in download_tickers):
            print(f"AUTO STOP: mọi mã đã đủ {args.max_per_ticker} báo cáo.")
            stop_event.set()

    def on_item(item: core.ReportItem) -> None:
        with lock:
            status_counts[item.status] += 1
            source = "vietstock" if core.is_vietstock_url(item.report_url) else "cafef"
            if item.status == "SKIPPED_CACHED":
                cache_hits[source] += 1
            if item.status in ("DOWNLOADED", "DOWNLOADED_SELENIUM", "EXISTS", "SKIPPED_CACHED"):
                per_ticker_seen[item.ticker].add(core.normalize_report_url(item.report_url))
            maybe_stop()

    crawlers = []
    for url in sources:
        crawler = core.CafeFCrawler(
            base_url=url,
            output_dir=out_dir,
            start_date=start,
            end_date=end,
            max_pages=args.max_pages,
            delay=args.delay,
            use_selenium_fallback=args.selenium,
            insecure_ssl=args.insecure_ssl,
            use_cache=not args.no_cache,
            log_func=lambda msg: print(msg, flush=True),
            item_func=on_item,
            stop_event=stop_event,
            ticker_allowlist=None if args.all_tickers else download_tickers,
            strict_ticker_scan=args.strict_ticker_scan,
        )
        crawler.ticker_universe.update(download_tickers)
        crawlers.append(crawler)

    if not args.selenium:
        print("Lưu ý: chưa bật --selenium. Listing vẫn đọc được, nhưng nút tải/"
              "phân trang dùng JS có thể cho INVALID_DOWNLOAD hoặc timeout; "
              "trên máy cá nhân nên bật --selenium như bản Tkinter gốc.")
    print(f"Tải báo cáo cho: {', '.join(download_tickers) if download_tickers else 'TẤT CẢ MÃ'} | "
          f"{start.isoformat()} -> {end.isoformat()} | nguồn: {args.sources} | "
          f"max_pages={args.max_pages}, cache_stop={args.cache_stop}, "
          f"max_per_ticker={args.max_per_ticker}")
    threads = [threading.Thread(target=c.run, daemon=True) for c in crawlers]
    for t in threads:
        t.start()
    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        stop_event.set()
        print("Đã nhận Ctrl+C, đang dừng an toàn...")
        for t in threads:
            t.join(timeout=10)
    finally:
        for c in crawlers:
            c.close_listing_driver()
    if len(crawlers) >= 2:
        core.export_combined_metadata(out_dir)
    print("Tổng kết trạng thái:", dict(status_counts))
    print("Số báo cáo hợp lệ theo mã:",
          {t: len(per_ticker_seen.get(t, set())) for t in download_tickers} if download_tickers else "(mọi mã)")
    return 0


# ----------------------------------------------------------------- extract
def _metadata_by_filename(data_dir: Path) -> Dict[str, Dict[str, object]]:
    meta: Dict[str, Dict[str, object]] = {}
    # Metadata đa nguồn: environments/<id>/metadata.json (sinh bởi lệnh crawl).
    env_root = ROOT / "environments"
    if env_root.exists():
        for meta_path in sorted(env_root.glob("*/metadata.json")):
            try:
                rows = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for row in rows if isinstance(rows, list) else []:
                local = str(row.get("local_file") or "")
                if local:
                    meta[Path(local).name] = {
                        "ticker": row.get("ticker") or "",
                        "report_date": row.get("report_date") or "",
                        "title": row.get("title") or "",
                        "source_internal": row.get("source_id") or meta_path.parent.name,
                        "category": row.get("category") or "",
                        "sector": row.get("sector") or "",
                        "report_url": row.get("url") or row.get("file_url") or "",
                        "summary": "",
                        "downloaded_from": row.get("source_id") or meta_path.parent.name,
                    }
    for db_name, website in (("cafef_reports_2026.sqlite", "CafeF"),
                             ("vietstock_reports_2026.sqlite", "Vietstock")):
        db = data_dir / db_name
        if not db.exists():
            continue
        try:
            with sqlite3.connect(db) as con:
                rows = con.execute(
                    "SELECT ticker, report_date, title, source, local_file, report_url, summary "
                    "FROM reports").fetchall()
        except sqlite3.Error:
            continue
        for ticker, report_date, title, source, local_file, report_url, summary in rows:
            if local_file:
                meta.setdefault(Path(local_file).name, {
                    "ticker": ticker, "report_date": report_date, "title": title,
                    "source_internal": source, "report_url": report_url,
                    "summary": summary, "downloaded_from": website,
                })
    return meta



def _text_root(data_dir: Path) -> Path:
    """Thư mục text toàn văn tương ứng với kho báo cáo.

    Kho chuẩn data/reports/... (kể cả thư mục con theo nguồn/ngành khi
    extract riêng một folder) dùng chung data/text/. Kho tùy chỉnh ngoài
    repo (kiểm thử/cache riêng) dùng thư mục text cạnh thư mục reports.
    """
    try:
        data_dir.resolve().relative_to((ROOT / "data" / "reports").resolve())
        return ROOT / "data" / "text"
    except ValueError:
        return data_dir.parent / "text"

def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_reusable_record(path: Path, json_path: Path,
                          text_path: Path) -> Optional[Dict[str, object]]:
    """Record trích xuất đã có còn dùng lại được cho file nguồn này không.

    Dùng lại khi JSON + text toàn văn đã tồn tại và file nguồn không đổi:
    khớp sha256 đã lưu, hoặc (record cũ chưa có sha256) JSON mới hơn file
    nguồn. File nguồn đổi nội dung thì trả None để trích xuất lại.
    """
    if not json_path.exists() or not text_path.exists() \
            or text_path.stat().st_size == 0:
        return None
    try:
        record = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(record, dict):
        return None
    local_file = str(record.get("local_file") or "")
    if local_file and Path(local_file).name != path.name:
        return None
    stored_sha = str(record.get("source_sha256") or "")
    if stored_sha:
        return record if stored_sha == _sha256_file(path) else None
    if json_path.stat().st_mtime >= path.stat().st_mtime:
        return record
    return None


def _index_rows_from_knowledge(knowledge: Path) -> List[Dict[str, object]]:
    """Chỉ mục gom từ toàn bộ record đã có, không chỉ phần vừa chạy.

    Chạy extract cho một mã không được xóa chỉ mục của các mã khác đã
    trích xuất trước đó.
    """
    rows: List[Dict[str, object]] = []
    if not knowledge.exists():
        return rows
    for json_path in sorted(knowledge.glob("*/reports/*.json")):
        try:
            record = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(record, dict):
            continue
        local_file = str(record.get("local_file") or "")
        rows.append({
            "ticker": record.get("ticker") or "",
            "category": record.get("category") or "",
            "sector": record.get("sector") or "",
            "source_internal": record.get("source_internal") or "",
            "report_date": record.get("report_date") or "",
            "title": record.get("title") or json_path.stem,
            "rating": record.get("rating"),
            "target_price_vnd": record.get("target_price_vnd"),
            "upside_stated_pct": record.get("upside_stated_pct"),
            "file": Path(local_file).name if local_file else json_path.name,
        })
    rows.sort(key=lambda r: (str(r["ticker"]), str(r["report_date"]),
                             str(r["file"])))
    return rows


def _write_index(knowledge: Path, rows: List[Dict[str, object]]) -> None:
    knowledge.mkdir(parents=True, exist_ok=True)
    (knowledge / "index.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(knowledge / "index.csv", "w", newline="",
              encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0].keys()) if rows else
            ["ticker", "report_date", "title", "rating",
             "target_price_vnd", "upside_stated_pct", "file"])
        writer.writeheader()
        writer.writerows(rows)


def cmd_extract(args: argparse.Namespace) -> int:
    """Trích xuất báo cáo đã tải, ưu tiên dùng lại kết quả đã có.

    File nguồn không đổi (khớp sha256, hoặc JSON cũ mới hơn file nguồn)
    thì dùng lại JSON + text đã trích xuất, không đọc lại PDF. Chỉ file
    mới/file đã đổi mới trích xuất; --force trích xuất lại toàn bộ.
    """
    data_dir, knowledge = Path(args.output), Path(args.knowledge)
    watch = set() if getattr(args, "all", False) else {
        str(w["ticker"]) for w in resolve_watch(args)}
    force = bool(getattr(args, "force", False)
                 or getattr(args, "force_extract", False))
    meta = _metadata_by_filename(data_dir)
    files = [p for p in sorted(data_dir.rglob("*"))
             if p.is_file() and p.suffix.lower() in REPORT_EXTS
             and "_selenium_tmp" not in p.parts] if data_dir.exists() else []
    if not files:
        rows = _index_rows_from_knowledge(knowledge)
        if rows:
            _write_index(knowledge, rows)
            print(f"[DÙNG LẠI] Không có file báo cáo trong {data_dir}, "
                  f"dùng lại {len(rows)} record đã trích xuất trong "
                  f"{knowledge}. Chỉ mục: {knowledge / 'index.csv'}")
            return 0
        print(f"Chưa có file báo cáo trong {data_dir}. Chạy download trước.")
        return 2

    done = reused = skipped = 0
    for path in files:
        info = meta.get(path.name, {})
        # Ticker: metadata (lõi cũ hoặc environments/*) trước, rồi thư mục cha
        # (output/YYYY/TICKER/file của lõi cũ; data/reports/<nguồn>/<category>/<TICKER|sector>/).
        ticker = str(info.get("ticker") or "").upper()
        if not ticker and re.fullmatch(r"[A-Z0-9]{3,4}", path.parent.name.upper()):
            ticker = path.parent.name.upper()
        category = str(info.get("category") or "")
        sector = str(info.get("sector") or "")
        group = ticker or sector or "_chung"
        if watch and ticker not in watch:
            skipped += 1
            continue
        text_path = _text_root(data_dir) / group / f"{path.stem}.txt"
        json_path = knowledge / group / "reports" / f"{path.stem}.json"
        record = None if force else _load_reusable_record(
            path, json_path, text_path)
        if record is not None:
            reused += 1
            if not record.get("source_sha256"):
                # Bổ sung dấu vân tay cho record cũ để lần sau đối chiếu
                # bằng sha256 thay vì thời gian sửa file.
                record["source_sha256"] = _sha256_file(path)
                record["source_bytes"] = path.stat().st_size
                json_path.write_text(
                    json.dumps(record, ensure_ascii=False, indent=2),
                    encoding="utf-8")
            print(f"[DÙNG LẠI] {group} | {record.get('report_date') or '-'} | "
                  f"{str(record.get('title') or path.stem)[:80]}")
            continue
        text, pages, method, warnings = read_document_text(path)
        record = {
            "ticker": ticker,
            "category": category,
            "sector": sector,
            "title": info.get("title") or path.stem,
            "report_date": info.get("report_date") or "",
            "source_internal": info.get("source_internal") or "",
            "downloaded_from": info.get("downloaded_from") or "",
            "report_url": info.get("report_url") or "",
            "local_file": str(path),
            "source_sha256": _sha256_file(path),
            "source_bytes": path.stat().st_size,
            "pages": pages,
            "read_method": method,
            "read_warnings": warnings,
            **extract_report(text, str(info.get("title") or "")),
        }
        text_path.parent.mkdir(parents=True, exist_ok=True)
        text_path.write_text(text, encoding="utf-8")
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        done += 1
        print(f"[EXTRACT] {group} | {category or '-'} | {record['report_date']} | "
              f"{str(record['title'])[:80]}")

    rows = _index_rows_from_knowledge(knowledge)
    _write_index(knowledge, rows)
    print(f"Đã trích xuất mới {done} báo cáo, dùng lại {reused} record đã có, "
          f"bỏ qua {skipped} file ngoài watchlist. "
          f"Chỉ mục {len(rows)} record: {knowledge / 'index.csv'}")
    return 0


def _load_records(knowledge: Path, ticker: str) -> List[Dict[str, object]]:
    folder = knowledge / ticker / "reports"
    if not folder.exists():
        return []
    records = []
    for path in sorted(folder.glob("*.json")):
        try:
            records.append(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            print(f"Bỏ qua JSON hỏng: {path}")
    return records


def _tickers_in_knowledge(knowledge: Path) -> List[str]:
    if not knowledge.exists():
        return []
    return sorted(p.name for p in knowledge.iterdir()
                  if p.is_dir() and (p / "reports").exists())


# ------------------------------------------------------------- learn voice
def cmd_learn_voice(args: argparse.Namespace) -> int:
    knowledge = Path(args.knowledge)
    # Dùng lại đúng kho text đã trích xuất thay vì đọc lại PDF.
    text_root = _text_root(Path(args.output))
    wanted = (_tickers_in_knowledge(knowledge) if getattr(args, "all", False)
              else [str(w["ticker"]) for w in resolve_watch(args)]
              or _tickers_in_knowledge(knowledge))
    if not wanted:
        print("Chưa có dữ liệu text. Chạy extract trước.")
        return 2
    all_metrics: List[Dict[str, object]] = []
    for ticker in wanted:
        texts = sorted((text_root / ticker).glob("*.txt")) if (text_root / ticker).exists() else []
        metrics = [style_metrics(p.read_text(encoding="utf-8", errors="ignore"))
                   for p in texts]
        metrics = [m for m in metrics if int(m["words"]) > 300]
        if not metrics:
            print(f"[{ticker}] chưa đủ text (>300 từ/báo cáo) để học giọng văn.")
            continue
        all_metrics.extend(metrics)
        agg = aggregate_metrics(metrics)
        out = knowledge / ticker / "VOICE_PROFILE.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_voice_profile(ticker, agg), encoding="utf-8")
        (knowledge / ticker / "voice_metrics.json").write_text(
            json.dumps(agg, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[VOICE] {ticker}: {len(metrics)} báo cáo -> {out}")
    if all_metrics:
        agg = aggregate_metrics(all_metrics)
        out = knowledge / "VOICE_PROFILE_TONG.md"
        out.write_text(render_voice_profile("toàn bộ watchlist", agg), encoding="utf-8")
        print(f"[VOICE] Tổng hợp {len(all_metrics)} báo cáo -> {out}")
    return 0


# ------------------------------------------------------------------- brief
def cmd_brief(args: argparse.Namespace) -> int:
    knowledge = Path(args.knowledge)
    watch_list = resolve_watch(args)
    watch_map = {str(w["ticker"]): w for w in watch_list}
    tickers = list(watch_map) or _tickers_in_knowledge(knowledge)
    if not tickers:
        print("Chưa có mã nào để làm brief.")
        return 2
    for ticker in tickers:
        records = _load_records(knowledge, ticker)
        out = knowledge / ticker / "BRIEF.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_brief(ticker, records, watch_map.get(ticker)), encoding="utf-8")
        print(f"[BRIEF] {ticker}: {len(records)} báo cáo -> {out}")
    return 0


# ------------------------------------------------- crawl CTCK theo mã (pipeline)
def _count_reports_per_ticker(data_dir: Path, tickers: List[str],
                              knowledge: Optional[Path] = None) -> Dict[str, int]:
    """Đếm báo cáo hợp lệ đã có theo mã, khử trùng bằng sha256 nội dung.

    Một báo cáo tải từ cả nguồn tổng hợp lẫn CTCK chỉ tính một lần. Mã của
    file lấy từ metadata (lõi cũ/environments) hoặc thư mục cha tên mã.
    File giả định dạng (HTML/icon đội lốt PDF) không tính là đã có.
    Record đã trích xuất trong knowledge/ cũng tính là dữ liệu đã có, kể
    cả khi file PDF gốc không còn, để không tải lại thứ đã đọc rồi.
    """
    wanted = {t.upper() for t in tickers}
    meta = _metadata_by_filename(data_dir)
    seen: Dict[str, set] = {t: set() for t in wanted}
    file_names: Dict[str, set] = {t: set() for t in wanted}
    if data_dir.exists():
        for path in sorted(data_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in REPORT_EXTS \
                    or "_selenium_tmp" in path.parts:
                continue
            info = meta.get(path.name, {})
            ticker = str(info.get("ticker") or "").upper()
            if ticker not in wanted and path.parent.name.upper() in wanted:
                ticker = path.parent.name.upper()
            if ticker not in wanted:
                continue
            ok, _reason = core.validate_downloaded_file(path, None)
            if not ok:
                continue
            try:
                digest = _sha256_file(path)
            except OSError:
                continue
            seen[ticker].add(digest)
            file_names[ticker].add(path.name)
    if knowledge is not None:
        for ticker in wanted:
            for record in _load_records(knowledge, ticker):
                sha = str(record.get("source_sha256") or "")
                if sha and sha in seen[ticker]:
                    continue
                local_file = str(record.get("local_file") or "")
                if local_file and Path(local_file).name in file_names[ticker]:
                    continue
                identity = sha or "|".join(str(record.get(k) or "") for k in
                                           ("report_date", "title",
                                            "target_price_vnd"))
                if identity.strip("|"):
                    seen[ticker].add(f"record:{identity}")
    return {t: len(seen[t]) for t in wanted}


def _broker_deficit(counts: Dict[str, int], target: int) -> Dict[str, int]:
    return {t: target - n for t, n in counts.items() if n < target}


def _order_broker_sources(sources: list) -> list:
    """CTCK seed đã kiểm chứng trước, nguồn công khai trước login_maybe."""
    return sorted(sources, key=lambda s: (
        0 if s.seed_status == "verified_seed" else 1,
        0 if s.access == "public" else 1))


def cmd_broker_crawl(args: argparse.Namespace) -> int:
    """Bổ sung báo cáo từ CTCK khi CafeF/Vietstock chưa đủ số báo cáo/mã.

    Mặc định chỉ quét CTCK verified_seed; --broker-sources all quét mọi CTCK
    enabled, hoặc liệt kê id cụ thể. Nguồn lỗi/rate-limit chỉ dừng nguồn đó,
    không làm hỏng pipeline. Chỉ tải tài liệu công khai, tôn trọng robots.
    """
    if getattr(args, "no_brokers", False) or getattr(args, "all_tickers", False):
        print("[CTCK] Bỏ qua tầng crawl CTCK (--no-brokers/--all-tickers).")
        return 0
    tickers = [str(w["ticker"]) for w in resolve_watch(args)]
    if not tickers:
        print("[CTCK] Chưa có mã nào để crawl CTCK.")
        return 0
    target = args.max_per_ticker if args.max_per_ticker > 0 else 20
    data_dir = Path(args.output)
    counts = _count_reports_per_ticker(
        data_dir, tickers, Path(args.knowledge))
    deficit = _broker_deficit(counts, target)
    print(f"[CTCK] Đã có {counts} (mục tiêu {target}/mã).")
    if not deficit:
        print("[CTCK] Mọi mã đã đủ báo cáo, không cần crawl CTCK.")
        return 0

    from . import sources as src_mod
    all_sources = src_mod.load_sources()
    choice = (getattr(args, "broker_sources", "") or "").strip().lower()
    if choice in ("", "auto", "verified"):
        selected = [s for s in all_sources if s.type == "broker" and s.enabled
                    and s.seed_status == "verified_seed"]
    elif choice == "all":
        selected = [s for s in all_sources if s.type == "broker" and s.enabled]
    else:
        ids = _csv_list(choice)
        by_id = {s.id: s for s in all_sources}
        unknown = [i for i in ids if i not in by_id]
        if unknown:
            print(f"[CTCK] Nguồn không có trong registry: {', '.join(unknown)}")
            return 2
        selected = [by_id[i] for i in ids if by_id[i].type == "broker"]
    selected = _order_broker_sources(selected)
    print(f"[CTCK] Thiếu {deficit}; quét {len(selected)} CTCK: "
          f"{', '.join(s.id for s in selected)}")

    for source in selected:
        if not deficit:
            break
        filters = src_mod.CrawlFilters(categories=["company"],
                                       tickers=sorted(deficit))
        max_reports = max(1, min(args.broker_max_per_source,
                                 sum(deficit.values()) * 2))
        print(f"== [CTCK] {source.id} ({source.name}) | {source.seed_status} | "
              f"mã thiếu: {', '.join(sorted(deficit))} | "
              f"max_reports={max_reports}, max_pages={args.broker_max_pages}")
        try:
            summary = src_mod.crawl_source(
                source, filters, max_reports=max_reports,
                max_pages=args.broker_max_pages, dry_run=False,
                timeout=args.broker_timeout)
        except Exception as exc:  # nguồn lỗi không dừng pipeline
            print(f"   -> LỖI nguồn {source.id}: {exc} (chạy tiếp nguồn sau)")
            continue
        print(f"   -> trang: {summary['pages_fetched']}, ứng viên: "
              f"{summary['candidates']}, tải mới: {summary['downloaded']}, "
              f"cache: {summary['skipped_cached']}, "
              f"chỉ chi tiết: {summary['detail_only']}, lỗi: {summary['errors']}"
              + (f", dừng: {summary['stopped_reason']}"
                 if summary["stopped_reason"] else ""))
        counts = _count_reports_per_ticker(
            data_dir, tickers, Path(args.knowledge))
        deficit = _broker_deficit(counts, target)
        print(f"[CTCK] Sau {source.id}: đã có {counts}"
              + (f", còn thiếu {deficit}" if deficit else ", đã đủ mọi mã."))
    if deficit:
        print(f"[CTCK] Quét hết CTCK đã chọn, vẫn thiếu {deficit}. "
              "Thử --broker-sources all hoặc bổ sung discovery bundle.")
    return 0


def cmd_pipeline(args: argparse.Namespace) -> int:
    for step in (cmd_download, cmd_broker_crawl, cmd_extract,
                 cmd_learn_voice, cmd_brief):
        code = step(args)
        if code != 0:
            print(f"Dừng pipeline tại {step.__name__} (mã {code}).")
            return code
    print("Pipeline hoàn tất: tải tổng hợp -> crawl CTCK bổ sung -> "
          "trích xuất -> học giọng văn -> brief.")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    print(f"Python {sys.version.split()[0]} | gốc repo: {ROOT}")
    for module in ("requests", "bs4", "lxml", "pypdf", "yaml", "openpyxl", "pandas", "selenium"):
        try:
            __import__(module)
            print(f"  OK      {module}")
        except Exception:
            print(f"  THIẾU   {module} (selenium/pandas là tùy chọn)")
    watch = load_watchlist(Path(args.watchlist))
    print("Watchlist:", ", ".join(str(w["ticker"]) for w in watch) or "(trống)")
    print("Thư mục dữ liệu:", DEFAULT_DATA, "| kiến thức:", DEFAULT_KNOWLEDGE)
    return 0


def cmd_self_test(args: argparse.Namespace) -> int:
    sample = (
        "DHC - Khuyến nghị Mua, giá mục tiêu 36.000 đồng/cp, upside 20,0%. "
        "Thị giá hiện tại 30.000 đồng/cp. Chúng tôi cho rằng doanh thu thuần "
        "năm 2027F đạt 2.100 tỷ đồng, tăng 15% YoY nhờ bàn giao dự án mới và "
        "mở rộng công suất. Lợi nhuận sau thuế 2027F ước tính 450 tỷ đồng. "
        "EPS 2027F đạt 3.850 đồng, P/E 7,8 lần. Do đó định giá vẫn còn dư địa. "
        "Tuy nhiên rủi ro chính là biến động giá nguyên liệu đầu vào và nợ vay. "
        "Chúng tôi kỳ vọng biên lợi nhuận gộp cải thiện nhờ đó dòng tiền mạnh hơn."
    )
    record = extract_report(sample, "DHC cập nhật")
    assert record["target_price_vnd"] == 36000, record
    assert record["current_price_vnd"] == 30000, record
    assert record["upside_computed_pct"] == 20.0, record
    assert record["forecast_lines"], record
    metrics = style_metrics(sample * 4)
    assert metrics["words"] > 300 and metrics["pct_sentences_with_number"] > 0
    profile = render_voice_profile("DHC (mẫu kiểm thử)", aggregate_metrics([metrics]))
    assert "Không sao chép" in profile
    brief = render_brief("DHC", [{**record, "report_date": "2026-12-29",
                                  "title": "Mẫu kiểm thử"}], {"question": "Kiểm thử"})
    assert "không phải quan điểm nhà" in brief
    print("SELF-TEST OK: trích xuất, giọng văn và brief chạy đúng trên dữ liệu mẫu.")
    return 0


# ------------------------------------------------- đa nguồn (v2): sources/crawl/envs
def _csv_list(value: str) -> List[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def _select_sources(ids: List[str]):
    from . import sources as src_mod
    all_sources = src_mod.load_sources()
    if not ids:
        return src_mod, all_sources
    by_id = {s.id: s for s in all_sources}
    unknown = [i for i in ids if i not in by_id]
    if unknown:
        raise SystemExit(f"Nguồn không có trong config/sources.yaml: {', '.join(unknown)}. "
                         f"Hợp lệ: {', '.join(by_id)}")
    return src_mod, [by_id[i] for i in ids]


def cmd_sources_list(args: argparse.Namespace) -> int:
    src_mod, sources = _select_sources([])
    rows = [s for s in sources if not args.type or s.type == args.type]
    print(f"{'id':<14}{'nguồn':<30}{'loại':<12}{'seed_status':<16}{'access':<12}seed đầu tiên")
    for s in rows:
        print(f"{s.id:<14}{s.name[:29]:<30}{s.type:<12}{s.seed_status:<16}{s.access:<12}"
              f"{s.seeds[0].url if s.seeds else '(chưa có seed)'}"
              f"{'' if s.enabled else '  [disabled]'}")
    print(f"Tổng {len(rows)} nguồn. Chi tiết: docs/SOURCES.md, environments/README.md")
    return 0


def cmd_sources_doctor(args: argparse.Namespace) -> int:
    src_mod, sources = _select_sources(_csv_list(args.source))
    for source in sources:
        print(f"== {source.id} ({source.name}) | {source.seed_status} | {source.access}")
        for r in src_mod.doctor_source(source, timeout=args.timeout,
                                       delay=max(args.delay, 0.0) or None):
            robots = {True: "robots: cho phép", False: "robots: CẤM", None: "robots: ?"}[r.robots_allowed]
            if r.error:
                print(f"  {r.seed_url}\n    LỖI: {r.error} | {robots}")
            else:
                print(f"  {r.seed_url}\n    HTTP {r.status_code} | {r.content_type or '-'} | "
                      f"link file: {r.file_links} | link chi tiết: {r.detail_links} | {robots}"
                      + (f" | final: {r.final_url}" if r.final_url != r.seed_url else ""))
    print("Doctor chỉ probe seed (1 GET/seed + robots.txt), không tải PDF.")
    return 0


def _crawl_filters(args: argparse.Namespace):
    from . import sources as src_mod
    sectors = src_mod.load_sectors()
    return src_mod.CrawlFilters(
        categories=_csv_list(getattr(args, "category", "")),
        tickers=[t.upper() for t in _csv_list(getattr(args, "tickers", ""))],
        sectors=src_mod.resolve_sector_ids(_csv_list(getattr(args, "sectors", "")), sectors)
        if getattr(args, "sectors", "") else [],
        keywords=_csv_list(getattr(args, "keywords", "")),
    )


def cmd_crawl(args: argparse.Namespace) -> int:
    src_mod, sources = _select_sources(_csv_list(args.source))
    if not sources:
        print("Chưa chọn nguồn: --source vietcap,ssi,mbs (xem `sources list`).")
        return 2
    filters = _crawl_filters(args)
    for source in sources:
        print(f"== Crawl {source.id} ({source.name}) | {source.seed_status} | "
              f"{'DRY-RUN' if args.dry_run else 'tải thật'} | max_reports={args.max_reports}, "
              f"max_pages={args.max_pages}")
        summary = src_mod.crawl_source(
            source, filters, max_reports=args.max_reports, max_pages=args.max_pages,
            dry_run=args.dry_run, delay=args.delay if args.delay > 0 else None,
            timeout=args.timeout, discovery=not args.no_discovery)
        print(f"   -> trang: {summary['pages_fetched']}, ứng viên: {summary['candidates']}, "
              f"tải mới: {summary['downloaded']}, cache: {summary['skipped_cached']}, "
              f"chỉ chi tiết: {summary['detail_only']}, lỗi: {summary['errors']}"
              + (f", dừng: {summary['stopped_reason']}" if summary["stopped_reason"] else ""))
    return 0


def cmd_crawl_all(args: argparse.Namespace) -> int:
    src_mod, sources = _select_sources([])
    enabled = [s for s in sources if s.enabled]
    filters = _crawl_filters(args)
    totals = Counter()
    print(f"Crawl-all: {len(enabled)} nguồn enabled, tuần tự từng môi trường.")
    for source in enabled:
        print(f"== {source.id} ({source.name}) | {source.seed_status}")
        try:
            summary = src_mod.crawl_source(
                source, filters, max_reports=args.max_reports, max_pages=args.max_pages,
                dry_run=args.dry_run, delay=args.delay if args.delay > 0 else None,
                timeout=args.timeout, discovery=not args.no_discovery)
        except Exception as exc:  # nguồn lỗi không dừng các nguồn khác
            print(f"   -> LỖI nguồn {source.id}: {exc} (chạy tiếp nguồn sau)")
            totals["source_errors"] += 1
            continue
        for key in ("pages_fetched", "candidates", "downloaded", "skipped_cached",
                    "detail_only", "invalid", "errors"):
            totals[key] += summary[key]
        print(f"   -> trang: {summary['pages_fetched']}, ứng viên: {summary['candidates']}, "
              f"tải mới: {summary['downloaded']}, cache: {summary['skipped_cached']}"
              + (f", dừng: {summary['stopped_reason']}" if summary["stopped_reason"] else ""))
    print("TỔNG KẾT crawl-all:", dict(totals))
    return 0


def cmd_envs_init(args: argparse.Namespace) -> int:
    from . import sources as src_mod
    src_mod.init_environments()
    return 0


def cmd_bundle(args: argparse.Namespace) -> int:
    """Nạp discovery JSON (ID/URL do agent/trình duyệt phát hiện) -> manifest."""
    from .discovery import run_bundle
    items = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if isinstance(items, dict):
        items = items.get("items") or items.get("entries") or []
    subject_type = "sector" if args.sector else "ticker"
    subject_value = args.sector or args.ticker
    if not subject_value:
        print("Cần --ticker hoặc --sector")
        return 2
    manifest = run_bundle(items, subject_type, subject_value,
                          Path(args.out), delay=args.delay)
    print(f"Bundle {subject_value}: {len(manifest['entries'])} mục "
          f"(dùng lại {manifest.get('summary_reused', 0)} file đã có), "
          f"theo mức truy cập {manifest['summary_by_access']}")
    print(f"Manifest: {Path(args.out) / 'manifest.json'}")
    return 0


def cmd_envs_list(args: argparse.Namespace) -> int:
    src_mod, sources = _select_sources([])
    for s in sources:
        env_dir = ROOT / "environments" / s.id
        state = "có state" if (env_dir / "state.sqlite").exists() else "chưa crawl"
        print(f"{s.id:<14}{s.seed_status:<16}{'OK' if (env_dir / 'README.md').exists() else 'THIẾU (chạy envs init)':<26}{state}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="report-intel",
        description="Tự động tải báo cáo phân tích theo mã, trích xuất dữ liệu, học giọng văn, tạo brief.")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--tickers", default="", help="Danh sách mã, ví dụ DHC,BCM")
        p.add_argument("--watchlist", default=str(ROOT / "config" / "watchlist.yaml"))
        p.add_argument("--output", default=str(DEFAULT_DATA), help="Thư mục lưu báo cáo tải về")
        p.add_argument("--knowledge", default=str(DEFAULT_KNOWLEDGE),
                       help="Thư mục kiến thức trích xuất/brief/giọng văn")
        p.add_argument("--all", action="store_true",
                       help="Mọi báo cáo đã tải (doanh nghiệp + ngành), không lọc watchlist")

    p = sub.add_parser("download", help="Tải báo cáo CafeF + Vietstock theo mã")
    common(p)
    p.add_argument("--all-tickers", action="store_true", help="Tải mọi mã như bản Tkinter gốc")
    p.add_argument("--sources", choices=("both", "cafef", "vietstock"), default="both")
    p.add_argument("--start", default="", help="dd/mm/yyyy")
    p.add_argument("--end", default="", help="dd/mm/yyyy")
    p.add_argument("--lookback-days", type=int, default=365)
    p.add_argument("--max-pages", type=int, default=200)
    p.add_argument("--delay", type=float, default=0.8)
    p.add_argument("--cache-stop", type=int, default=core.DEFAULT_CACHE_STOP_LIMIT,
                   help="Tự dừng khi cache mỗi nguồn đạt ngưỡng này (0 = tắt)")
    p.add_argument("--max-per-ticker", type=int, default=20,
                   help="Đủ số báo cáo/mã thì tự dừng (0 = không giới hạn)")
    p.add_argument("--selenium", action="store_true",
                   help="Bật Selenium click phân trang + fallback tải JS (cần Chrome)")
    p.add_argument("--insecure-ssl", action="store_true", default=core.DEFAULT_SSL_INSECURE)
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--refresh", action="store_true",
                   help="Quét lại nguồn để tìm báo cáo mới hơn; mặc định "
                        "dùng lại kho đã có và bỏ qua tải khi đã đủ "
                        "--max-per-ticker. Báo cáo đã biết vẫn không tải lại")
    p.add_argument("--strict-ticker-scan", action="store_true",
                   help="Mở trang chi tiết mọi báo cáo để xác nhận mã (chậm nhưng chắc)")
    p.set_defaults(func=cmd_download)

    for name, func, help_text in (
            ("extract", cmd_extract, "Trích xuất thông tin/dữ liệu từ file đã tải"),
            ("learn-voice", cmd_learn_voice, "Học giọng văn phân tích từ text đã trích"),
            ("brief", cmd_brief, "Tạo brief theo mã"),
            ("doctor", cmd_doctor, "Kiểm tra môi trường và watchlist"),
            ("self-test", cmd_self_test, "Kiểm thử offline bằng dữ liệu mẫu")):
        p = sub.add_parser(name, help=help_text)
        common(p)
        if name == "extract":
            p.add_argument("--force", action="store_true",
                           help="Trích xuất lại toàn bộ; mặc định dùng lại "
                                "record/text đã có khi file nguồn không đổi")
        p.set_defaults(func=func)

    p = sub.add_parser("pipeline", help="Chạy đủ: tải -> trích xuất -> học giọng văn -> brief")
    common(p)
    p.add_argument("--all-tickers", action="store_true")
    p.add_argument("--sources", choices=("both", "cafef", "vietstock"), default="both")
    p.add_argument("--start", default="")
    p.add_argument("--end", default="")
    p.add_argument("--lookback-days", type=int, default=365)
    p.add_argument("--max-pages", type=int, default=200)
    p.add_argument("--delay", type=float, default=0.8)
    p.add_argument("--cache-stop", type=int, default=core.DEFAULT_CACHE_STOP_LIMIT)
    p.add_argument("--max-per-ticker", type=int, default=20)
    p.add_argument("--selenium", action="store_true")
    p.add_argument("--insecure-ssl", action="store_true", default=core.DEFAULT_SSL_INSECURE)
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--refresh", action="store_true",
                   help="Quét lại nguồn tổng hợp để tìm báo cáo mới hơn; "
                        "mặc định dùng lại kho đã có, chỉ tải phần còn thiếu")
    p.add_argument("--force-extract", action="store_true",
                   help="Trích xuất lại toàn bộ thay vì dùng lại record đã có")
    p.add_argument("--strict-ticker-scan", action="store_true")
    p.add_argument("--broker-sources", default="auto",
                   help="CTCK bổ sung khi mã còn thiếu báo cáo: auto = CTCK "
                        "verified_seed, all = mọi CTCK enabled, hoặc id cách "
                        "nhau bằng dấu phẩy")
    p.add_argument("--no-brokers", action="store_true",
                   help="Tắt tầng crawl CTCK, chỉ CafeF/Vietstock")
    p.add_argument("--broker-max-pages", type=int, default=12,
                   help="Số trang tối đa quét mỗi CTCK")
    p.add_argument("--broker-max-per-source", type=int, default=20,
                   help="Số ứng viên tối đa lấy mỗi CTCK")
    p.add_argument("--broker-timeout", type=float, default=30.0)
    p.set_defaults(func=cmd_pipeline)

    p = sub.add_parser("broker-crawl",
                       help="Chỉ chạy tầng crawl CTCK bổ sung theo mã")
    common(p)
    p.add_argument("--max-per-ticker", type=int, default=20,
                   help="Mục tiêu số báo cáo/mã để tính phần thiếu")
    p.add_argument("--broker-sources", default="auto")
    p.add_argument("--no-brokers", action="store_true")
    p.add_argument("--broker-max-pages", type=int, default=12)
    p.add_argument("--broker-max-per-source", type=int, default=20)
    p.add_argument("--broker-timeout", type=float, default=30.0)
    p.set_defaults(func=cmd_broker_crawl)

    # --- Đa nguồn v2: registry CTCK + môi trường crawl riêng từng nguồn ---
    p = sub.add_parser("sources", help="Registry nguồn crawl (CafeF, Vietstock, các CTCK)")
    src_sub = p.add_subparsers(dest="sources_command", required=True)
    q = src_sub.add_parser("list", help="Liệt kê nguồn trong config/sources.yaml")
    q.add_argument("--type", choices=("broker", "aggregator"), default="")
    q.set_defaults(func=cmd_sources_list)
    q = src_sub.add_parser("doctor", help="Probe seed từng nguồn (1 GET/seed, không tải PDF)")
    q.add_argument("--source", default="", help="Ví dụ vietcap,ssi (trống = mọi nguồn)")
    q.add_argument("--timeout", type=float, default=15.0)
    q.add_argument("--delay", type=float, default=0.0, help="0 = dùng delay của từng nguồn")
    q.set_defaults(func=cmd_sources_doctor)

    def crawl_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("--category", default="",
                       help="company,industry,market,strategy,macro,technical")
        p.add_argument("--tickers", default="", help="Lọc theo mã, ví dụ DHC,BCM")
        p.add_argument("--sectors", default="", help="Lọc theo ngành, ví dụ ngan-hang,ban-le")
        p.add_argument("--keywords", default="", help="Từ khóa bổ sung, cách nhau dấu phẩy")
        p.add_argument("--max-reports", type=int, default=20)
        p.add_argument("--max-pages", type=int, default=10)
        p.add_argument("--dry-run", action="store_true", help="Chỉ liệt kê ứng viên, không tải")
        p.add_argument("--delay", type=float, default=0.0, help="0 = dùng delay của từng nguồn")
        p.add_argument("--timeout", type=float, default=30.0)
        p.add_argument("--no-discovery", action="store_true",
                       help="Bỏ qua sitemap.xml/wp-json, chỉ đi từ seed")

    p = sub.add_parser("crawl", help="Crawl báo cáo doanh nghiệp/ngành từ nguồn đã chọn")
    p.add_argument("--source", required=True, help="Ví dụ vietcap,ssi,mbs")
    crawl_args(p)
    p.set_defaults(func=cmd_crawl)

    p = sub.add_parser("crawl-all", help="Crawl mọi nguồn enabled, tuần tự từng môi trường")
    crawl_args(p)
    p.set_defaults(func=cmd_crawl_all)

    p = sub.add_parser("bundle", help="Tải theo discovery JSON (ID/URL đã phát hiện) + manifest mức truy cập")
    p.add_argument("--input", required=True, help="File discovery JSON: danh sách {source,kind,date,title,url,id,pdf_url}")
    p.add_argument("--ticker", default="")
    p.add_argument("--sector", default="")
    p.add_argument("--out", required=True)
    p.add_argument("--delay", type=float, default=1.5)
    p.set_defaults(func=cmd_bundle)

    p = sub.add_parser("envs", help="Môi trường crawl riêng từng nguồn (environments/<id>/)")
    env_sub = p.add_subparsers(dest="envs_command", required=True)
    q = env_sub.add_parser("init", help="Sinh/tái tạo environments/<id>/ từ registry")
    q.set_defaults(func=cmd_envs_init)
    q = env_sub.add_parser("list", help="Liệt kê môi trường và trạng thái state")
    q.set_defaults(func=cmd_envs_list)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
