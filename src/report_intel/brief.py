# -*- coding: utf-8 -*-
"""Brief theo mã: gom thông tin đã trích xuất thành đầu vào sẵn sàng phân tích.

Brief là tài liệu nội bộ. Giá mục tiêu/khuyến nghị trong brief là tham chiếu
bên ngoài để đối soát, không phải quan điểm nhà và không đưa tên nguồn lên
báo cáo xuất bản.
"""
from __future__ import annotations

from collections import Counter
from datetime import date
from typing import Dict, List

from .extract import consensus_summary

THEME_KEYWORDS = {
    "bàn giao / backlog": ["bàn giao", "backlog", "đơn hàng"],
    "công suất / mở rộng": ["công suất", "mở rộng", "nhà máy", "dự án mới"],
    "biên lợi nhuận": ["biên", "margin", "giá bán", "chi phí đầu vào"],
    "thị phần / cạnh tranh": ["thị phần", "cạnh tranh"],
    "cổ tức / dòng tiền": ["cổ tức", "dòng tiền", "tiền mặt"],
    "nợ vay / đòn bẩy": ["nợ vay", "đòn bẩy", "lãi vay"],
    "định giá rẻ / chiết khấu": ["chiết khấu", "định giá", "p/e", "p/b"],
    "chính sách / vĩ mô": ["chính sách", "lãi suất", "tỷ giá", "đầu tư công"],
}


def _money(value: object) -> str:
    if value is None:
        return "—"
    return f"{float(value):,.0f} đồng/cp".replace(",", ".")


def render_brief(ticker: str, reports: List[Dict[str, object]], watch: Dict[str, object] | None = None) -> str:
    watch = watch or {}
    reports = sorted(reports, key=lambda r: str(r.get("report_date") or ""), reverse=True)
    cons = consensus_summary(reports)

    stale_note = ""
    if cons["latest_report_date"]:
        try:
            latest = date.fromisoformat(str(cons["latest_report_date"]))
            age = (date.today() - latest).days
            if age > 90:
                stale_note = f"\n> Cảnh báo độ mới: báo cáo mới nhất đã {age} ngày tuổi, cần cập nhật trước khi kết luận."
        except ValueError:
            pass

    lines: List[str] = [
        f"# Brief phân tích {ticker}",
        "",
        f"- Câu hỏi đầu tư: {watch.get('question') or '(chưa ghi trong watchlist)'}",
        f"- Ưu tiên: {watch.get('priority') or '—'}",
        f"- Số báo cáo đã trích xuất: {cons['report_count']} "
        f"({cons['oldest_report_date'] or '—'} → {cons['latest_report_date'] or '—'})",
        stale_note,
        "",
        "## Tham chiếu bên ngoài (đối soát, không phải quan điểm nhà)",
        "",
        f"- Khoảng giá mục tiêu tham chiếu: {_money(cons['target_min_vnd'])} – "
        f"{_money(cons['target_max_vnd'])}, trung vị {_money(cons['target_median_vnd'])} "
        f"(trên {cons['target_count']} báo cáo đọc được giá mục tiêu).",
        f"- Khuyến nghị ghi nhận: {cons['ratings'] or 'chưa đọc được'}.",
        "- Không sao chép trung vị/khoảng này thành giá mục tiêu nhà; định giá nhà phải tự dựng từ mô hình.",
        "",
        "## Báo cáo gần nhất",
        "",
        "| Ngày | Khuyến nghị | Giá mục tiêu | Upside ghi nhận | Tiêu đề |",
        "|---|---|---|---|---|",
    ]
    for r in reports[:10]:
        upside = r.get("upside_stated_pct")
        lines.append(
            f"| {r.get('report_date') or '—'} | {r.get('rating') or '—'} | "
            f"{_money(r.get('target_price_vnd'))} | "
            f"{f'{upside}%' if upside is not None else '—'} | {str(r.get('title') or '')[:110]} |"
        )
    if not reports:
        lines.append("| — | — | — | — | Chưa có báo cáo nào được trích xuất cho mã này |")

    # Chủ đề động lực/rủi ro lặp lại nhiều nhất
    signal_blob = " ".join(
        " ".join(str(s) for s in (r.get("driver_signals") or []) + (r.get("risk_signals") or []))
        for r in reports
    ).lower()
    theme_counts = Counter({
        theme: sum(signal_blob.count(k) for k in kws)
        for theme, kws in THEME_KEYWORDS.items()
    })
    lines += ["", "## Chủ đề lặp lại trong các báo cáo", ""]
    for theme, count in theme_counts.most_common():
        if count:
            lines.append(f"- {theme}: {count} lần nhắc trong tín hiệu động lực/rủi ro.")
    if not any(theme_counts.values()):
        lines.append("- Chưa đủ tín hiệu để xếp chủ đề.")

    lines += ["", "## Dòng dự phóng bắt được (đối soát theo năm, giữ nguyên dòng gốc)", ""]
    shown = 0
    for r in reports:
        for metric, rows in (r.get("forecast_lines") or {}).items():  # type: ignore[union-attr]
            for row in rows[:2]:
                lines.append(f"- [{r.get('report_date') or '—'}] {metric}: {row.get('line')}")
                shown += 1
                if shown >= 25:
                    break
            if shown >= 25:
                break
        if shown >= 25:
            break
    if not shown:
        lines.append("- Chưa bắt được dòng dự phóng nào; kiểm tra PDF scan hoặc bảng dạng ảnh.")

    gaps = sorted({g for r in reports for g in (r.get("data_gaps") or [])})  # type: ignore[union-attr]
    lines += ["", "## Thiếu dữ kiện cần bổ sung trước khi kết luận", ""]
    lines += [f"- {g}" for g in gaps] or ["- Không ghi nhận thiếu hụt tự động; vẫn cần kiểm tra thủ công."]
    lines += [
        "- Đối chiếu số dự phóng với báo cáo tài chính gốc và kế hoạch đại hội cổ đông.",
        "- Kiểm tra sự kiện sau ngày báo cáo mới nhất: kết quả quý, cổ tức, phát hành, giao dịch nội bộ.",
        "",
        "## Bàn giao sang bước viết báo cáo",
        "",
        "1. Đọc `VOICE_PROFILE.md` cùng thư mục để viết đúng giọng, kết luận trước, số liệu sau.",
        "2. Áp chuẩn trình bày theo mã trong repo PHANTICH_COPHIEU_OK (`docs/CHUAN_CHUNG.md` + `docs/ma-co-phieu/<MÃ>.md` nếu đã có).",
        "3. Tự dựng luận điểm và định giá; khoảng tham chiếu ở trên chỉ để kiểm tra độ lệch và giải thích vì sao khác.",
        "4. Mọi con số đưa lên slide phải truy được về nguồn gốc: báo cáo tài chính, công bố thông tin hoặc mô hình nhà.",
        "",
    ]
    return "\n".join(lines)
