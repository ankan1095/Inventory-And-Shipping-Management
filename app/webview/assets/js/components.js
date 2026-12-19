(function (global) {
    "use strict";

    function esc(value) {
        return String(value ?? "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function formatCurrency(amount) {
        const num = Number(amount || 0);
        return "₹" + num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    const STATUS_STYLE = {
        "Pending Approval": "badge-warning",
        "Approved": "badge-info",
        "Rejected": "badge-error",
        "Cancelled": "badge-neutral",
        "Completed": "badge-success",
        "Shipment Created": "badge-neutral",
        "Packed": "badge-purple",
        "Shipped": "badge-info",
        "Out for Delivery": "badge-warning",
        "Delivered": "badge-success",
        "Delivery Failed": "badge-error",
        "Returned": "badge-error",
        "In Stock": "badge-success",
        "Low Stock": "badge-warning",
        "Out of Stock": "badge-error",
        "Active": "badge-success",
        "Inactive": "badge-neutral",
        "IN": "badge-success",
        "OUT": "badge-warning",
        "ADJUSTMENT": "badge-info",
    };

    function statusBadge(label) {
        const cls = STATUS_STYLE[label] || "badge-neutral";
        return '<span class="badge ' + cls + '"><span class="badge-dot" aria-hidden="true"></span>' + esc(label) + "</span>";
    }

    function kpiCard(opts) {
        return (
            '<article class="glass-panel kpi-card">' +
            '  <div class="kpi-top">' +
            '    <span class="kpi-label">' + esc(opts.label) + "</span>" +
            '    <span class="kpi-icon" aria-hidden="true">' + global.ISMSIcons.get(opts.icon || "box") + "</span>" +
            "  </div>" +
            '  <div class="kpi-value">' + esc(opts.value) + "</div>" +
            '  <div class="kpi-meta">' + esc(opts.meta || "") + "</div>" +
            "</article>"
        );
    }

    function emptyState(title, message, iconName) {
        return (
            '<div class="state-box">' +
            '  <div class="state-icon" aria-hidden="true">' + global.ISMSIcons.get(iconName || "box") + "</div>" +
            '  <div><strong>' + esc(title) + '</strong><p class="card-subtitle" style="margin-top:4px;">' + esc(message) + "</p></div>" +
            "</div>"
        );
    }

    function previewNotice(text) {
        return (
            '<div class="notice-banner notice-info" role="status">' +
            "  <span><strong>Phase 2 UI Preview:</strong> " + esc(text) + "</span>" +
            '  <span class="badge badge-info"><span class="badge-dot" aria-hidden="true"></span>Sample Data</span>' +
            "</div>"
        );
    }

    function timelineHtml(events) {
        if (!events || !events.length) {
            return emptyState("No Shipment Events", "Tracking history will appear here once created.", "truck");
        }
        return (
            '<div class="timeline">' +
            events
                .map(function (ev) {
                    return (
                        '<div class="timeline-item">' +
                        '  <span class="timeline-dot" aria-hidden="true"></span>' +
                        '  <div class="timeline-head">' +
                        statusBadge(ev.status) +
                        '    <span class="timeline-time">' + esc(ev.time) + "</span>" +
                        "  </div>" +
                        '  <p class="timeline-note">' + esc(ev.note) + "</p>" +
                        '  <div class="timeline-actor">Updated by ' + esc(ev.actor) + "</div>" +
                        "</div>"
                    );
                })
                .join("") +
            "</div>"
        );
    }

    function barChartSvg(bars) {
        const maxVal = Math.max.apply(
            null,
            bars.map(function (b) { return b.value; }).concat([1])
        );
        return (
            '<div style="display:flex;flex-direction:column;gap:12px;">' +
            bars
                .map(function (b) {
                    const pct = Math.max(6, Math.round((b.value / maxVal) * 100));
                    return (
                        '<div>' +
                        '  <div style="display:flex;justify-content:space-between;font-size:var(--text-xs);margin-bottom:5px;">' +
                        '    <span style="color:var(--text-secondary);font-weight:600;">' + esc(b.label) + "</span>" +
                        '    <span style="color:var(--text-main);font-weight:700;">' + esc(b.value) + "</span>" +
                        "  </div>" +
                        '  <div style="height:8px;border-radius:999px;background:var(--secondary-bg);overflow:hidden;">' +
                        '    <div style="height:100%;width:' + pct + '%;border-radius:999px;background:' + (b.color || "var(--accent-primary)") + ';transition:width 240ms ease;"></div>' +
                        "  </div>" +
                        "</div>"
                    );
                })
                .join("") +
            "</div>"
        );
    }

    function showToast(title, message, tone) {
        const container = document.getElementById("toast-container");
        if (!container) return;

        const toast = document.createElement("div");
        toast.className = "toast";
        toast.setAttribute("role", "status");
        const badgeTone = tone === "error" ? "error" : tone === "warning" ? "warning" : "success";
        toast.innerHTML =
            '<span class="badge badge-' + badgeTone + '" style="padding:4px 8px;"><span class="badge-dot"></span></span>' +
            '<div style="flex:1;min-width:0;">' +
            '  <div class="toast-title">' + esc(title) + "</div>" +
            (message ? '<div class="toast-msg">' + esc(message) + "</div>" : "") +
            "</div>" +
            '<button type="button" class="btn btn-subtle btn-icon" style="width:26px;height:26px;" aria-label="Dismiss notification">' +
            global.ISMSIcons.get("close") +
            "</button>";

        const closeBtn = toast.querySelector("button");
        const removeToast = function () {
            if (toast.parentNode) toast.parentNode.removeChild(toast);
        };
        closeBtn.addEventListener("click", removeToast);
        container.appendChild(toast);
        setTimeout(removeToast, 3600);
    }

    function openModal(options) {
        const backdrop = document.getElementById("modal-backdrop");
        const card = document.getElementById("modal-card");
        const titleEl = document.getElementById("modal-title");
        const bodyEl = document.getElementById("modal-body");
        const footerEl = document.getElementById("modal-footer");
        if (!backdrop || !card) return;

        card.className = "glass-panel-strong modal-card" + (options.large ? " modal-lg" : "");
        titleEl.textContent = options.title || "Dialog";
        bodyEl.innerHTML = options.bodyHtml || "";
        footerEl.innerHTML = options.footerHtml || '<button type="button" class="btn btn-secondary" data-modal-close>Close</button>';

        backdrop.hidden = false;
        const closeButtons = backdrop.querySelectorAll("[data-modal-close]");
        closeButtons.forEach(function (btn) {
            btn.addEventListener("click", closeModal);
        });

        if (typeof options.onMount === "function") {
            options.onMount(bodyEl, footerEl, closeModal);
        }
    }

    function closeModal() {
        const backdrop = document.getElementById("modal-backdrop");
        if (backdrop) backdrop.hidden = true;
    }

    function confirmDialog(title, message, confirmLabel, onConfirm) {
        openModal({
            title: title,
            bodyHtml: '<p style="margin:0;line-height:1.55;color:var(--text-secondary);">' + esc(message) + "</p>",
            footerHtml:
                '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button>' +
                '<button type="button" class="btn btn-danger" id="confirm-modal-action">' + esc(confirmLabel || "Confirm") + "</button>",
            onMount: function (_body, footer, close) {
                const actionBtn = footer.querySelector("#confirm-modal-action");
                if (actionBtn) {
                    actionBtn.addEventListener("click", function () {
                        close();
                        if (typeof onConfirm === "function") onConfirm();
                    });
                }
            },
        });
    }

    global.ISMSComponents = {
        esc: esc,
        formatCurrency: formatCurrency,
        statusBadge: statusBadge,
        kpiCard: kpiCard,
        emptyState: emptyState,
        previewNotice: previewNotice,
        timelineHtml: timelineHtml,
        barChartSvg: barChartSvg,
        showToast: showToast,
        openModal: openModal,
        closeModal: closeModal,
        confirmDialog: confirmDialog,
    };
})(window);
