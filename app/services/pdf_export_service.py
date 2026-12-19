"""Professional multi-page PDF export using ReportLab."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import APP_NAME, REPORTS_DIR, ensure_runtime_directories
from app.core.security import utc_now_iso
from app.core.validators import ValidationError
from app.services.auth_service import AuthService
from app.services.report_service import ReportService

logger = logging.getLogger("isms.pdf")


def _fmt_inr(value: float) -> str:
    return f"INR {float(value):,.2f}"


class _NumberedCanvas(canvas.Canvas):
    """Canvas that stamps 'Page X of Y' and footer branding on every page."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_footer(self, total_pages: int) -> None:
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748b"))
        page_w = self._pagesize[0]
        self.drawString(16 * mm, 10 * mm, f"{APP_NAME} — Local Desktop Report")
        self.drawRightString(
            page_w - 16 * mm,
            10 * mm,
            f"Page {self._pageNumber} of {total_pages}",
        )
        self.restoreState()


class PdfExportService:
    """Exports Inventory, Orders, and Shipping reports to multi-page PDFs."""

    def __init__(
        self,
        auth_service: AuthService,
        report_service: ReportService,
    ) -> None:
        self._auth = auth_service
        self._reports = report_service

    @staticmethod
    def _resolve_output_path(report_type: str, output_path: Path | None) -> Path:
        ensure_runtime_directories()
        if output_path is not None:
            resolved = Path(output_path)
            if resolved.suffix.lower() != ".pdf":
                resolved = resolved.with_suffix(".pdf")
            resolved.parent.mkdir(parents=True, exist_ok=True)
            return resolved

        stamp = utc_now_iso()[:19].replace(":", "").replace("-", "").replace("T", "_")
        return REPORTS_DIR / f"isms_{report_type}_report_{stamp}.pdf"

    def export_report_pdf(
        self,
        *,
        report_type: str,
        filters: dict[str, Any] | None = None,
        output_path: Path | None = None,
    ) -> dict[str, Any]:
        actor = self._auth.require_permission("reports.export")
        filters = filters or {}
        clean_type = str(report_type or "").strip().lower()

        if clean_type == "inventory":
            cat_raw = filters.get("category_id")
            cat_id = int(cat_raw) if cat_raw not in (None, "", "all") else None
            report = self._reports.get_inventory_report(
                category_id=cat_id,
                stock_status=str(filters.get("stock_status", "all")),
                active_filter=str(filters.get("active_filter", "all")),
            )
            title = "Inventory Valuation & Stock Report"
        elif clean_type == "orders":
            report = self._reports.get_orders_report(
                date_from=str(filters.get("date_from", "")),
                date_to=str(filters.get("date_to", "")),
                status_filter=str(filters.get("status_filter", "all")),
            )
            title = "Sales & Customer Orders Report"
        elif clean_type == "shipping":
            report = self._reports.get_shipping_report(
                date_from=str(filters.get("date_from", "")),
                date_to=str(filters.get("date_to", "")),
                status_filter=str(filters.get("status_filter", "all")),
            )
            title = "Shipping & Delivery Status Report"
        else:
            raise ValidationError("Report type must be 'inventory', 'orders', or 'shipping'.")

        dest_path = self._resolve_output_path(clean_type, output_path)
        self._render_pdf(
            dest_path=dest_path,
            title=title,
            generated_by=f"{actor.full_name} (@{actor.username})",
            report=report,
        )
        logger.info("Exported %s PDF report to %s", clean_type, dest_path)
        return {
            "file_path": str(dest_path),
            "report_type": clean_type,
            "row_count": len(report["rows"]),
        }

    def _render_pdf(
        self,
        *,
        dest_path: Path,
        title: str,
        generated_by: str,
        report: dict[str, Any],
    ) -> None:
        styles = getSampleStyleSheet()
        brand_style = ParagraphStyle(
            "Brand",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            textColor=colors.HexColor("#2563eb"),
            spaceAfter=2,
        )
        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=16,
            textColor=colors.HexColor("#0f172a"),
            spaceAfter=4,
        )
        meta_style = ParagraphStyle(
            "Meta",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            textColor=colors.HexColor("#475569"),
            spaceAfter=8,
        )
        cell_style = ParagraphStyle(
            "Cell",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#0f172a"),
        )
        head_style = ParagraphStyle(
            "Head",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=colors.white,
        )

        doc = SimpleDocTemplate(
            str(dest_path),
            pagesize=landscape(A4),
            leftMargin=14 * mm,
            rightMargin=14 * mm,
            topMargin=14 * mm,
            bottomMargin=18 * mm,
            title=title,
            author=APP_NAME,
        )

        story: list[Any] = [
            Paragraph(APP_NAME.upper(), brand_style),
            Paragraph(title, title_style),
        ]

        filters_str = ", ".join(
            f"{k}={v}" for k, v in report["filters"].items() if v not in (None, "", "all")
        ) or "None (All Records)"
        story.append(
            Paragraph(
                f"Generated: {utc_now_iso()} &nbsp;|&nbsp; Generated By: {generated_by} &nbsp;|&nbsp; Filters: {filters_str}",
                meta_style,
            )
        )

        summary = report["summary"]
        summary_pairs = [
            f"<b>{k.replace('_', ' ').title()}:</b> {_fmt_inr(v) if 'valuation' in k or 'revenue' in k or 'total' in k and isinstance(v, float) or 'charges' in k else v}"
            for k, v in summary.items()
            if k != "include_cost_data"
        ]
        story.append(Paragraph(" &nbsp;&bull;&nbsp; ".join(summary_pairs), meta_style))
        story.append(Spacer(1, 4 * mm))

        rows = report["rows"]
        if not rows:
            story.append(
                Paragraph(
                    "No matching records found for the selected filters.",
                    styles["Normal"],
                )
            )
            doc.build(story, canvasmaker=_NumberedCanvas)
            return

        rtype = report["report_type"]
        if rtype == "inventory":
            include_cost = bool(summary.get("include_cost_data"))
            headers = ["SKU", "Product", "Category", "Supplier"]
            if include_cost:
                headers.append("Purchase")
            headers.extend(["Selling", "Stock", "Status"])
            if include_cost:
                headers.append("Cost Val.")
            headers.append("Selling Val.")

            table_data = [[Paragraph(h, head_style) for h in headers]]
            for r in rows:
                row_cells = [
                    Paragraph(str(r["sku"]), cell_style),
                    Paragraph(str(r["product_name"]), cell_style),
                    Paragraph(str(r["category_name"]), cell_style),
                    Paragraph(str(r["supplier_name"]), cell_style),
                ]
                if include_cost:
                    row_cells.append(Paragraph(_fmt_inr(r["purchase_price"]), cell_style))
                row_cells.extend(
                    [
                        Paragraph(_fmt_inr(r["selling_price"]), cell_style),
                        Paragraph(str(r["stock_quantity"]), cell_style),
                        Paragraph(str(r["stock_status"]), cell_style),
                    ]
                )
                if include_cost:
                    row_cells.append(Paragraph(_fmt_inr(r["cost_valuation"]), cell_style))
                row_cells.append(Paragraph(_fmt_inr(r["selling_valuation"]), cell_style))
                table_data.append(row_cells)
        elif rtype == "orders":
            headers = [
                "Order #",
                "Customer",
                "Order Date",
                "Products & Qty",
                "Qty",
                "Subtotal",
                "Shipping",
                "Grand Total",
                "Status",
            ]
            table_data = [[Paragraph(h, head_style) for h in headers]]
            for r in rows:
                table_data.append(
                    [
                        Paragraph(str(r["order_number"]), cell_style),
                        Paragraph(str(r["customer_name"]), cell_style),
                        Paragraph(str(r["created_at"])[:10], cell_style),
                        Paragraph(str(r["products_summary"]), cell_style),
                        Paragraph(str(r["total_quantity"]), cell_style),
                        Paragraph(_fmt_inr(r["subtotal"]), cell_style),
                        Paragraph(_fmt_inr(r["shipping_charge"]), cell_style),
                        Paragraph(_fmt_inr(r["grand_total"]), cell_style),
                        Paragraph(str(r["order_status"]), cell_style),
                    ]
                )
        else:
            headers = [
                "Tracking #",
                "Order #",
                "Customer",
                "Status",
                "Charge",
                "Created Date",
                "Delivered Date",
            ]
            table_data = [[Paragraph(h, head_style) for h in headers]]
            for r in rows:
                table_data.append(
                    [
                        Paragraph(str(r["tracking_number"]), cell_style),
                        Paragraph(str(r["order_number"]), cell_style),
                        Paragraph(str(r["customer_name"]), cell_style),
                        Paragraph(str(r["shipment_status"]), cell_style),
                        Paragraph(_fmt_inr(r["shipping_charge"]), cell_style),
                        Paragraph(str(r["created_at"])[:10], cell_style),
                        Paragraph(
                            str(r["delivered_at"])[:10] if r["delivered_at"] else "-",
                            cell_style,
                        ),
                    ]
                )

        avail_width = landscape(A4)[0] - 28 * mm
        col_count = len(headers)
        col_widths = [avail_width / col_count] * col_count
        if rtype == "orders":
            col_widths = [
                28 * mm,
                32 * mm,
                22 * mm,
                68 * mm,
                14 * mm,
                26 * mm,
                24 * mm,
                28 * mm,
                27 * mm,
            ]

        table = Table(table_data, colWidths=col_widths, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(table)
        doc.build(story, canvasmaker=_NumberedCanvas)
