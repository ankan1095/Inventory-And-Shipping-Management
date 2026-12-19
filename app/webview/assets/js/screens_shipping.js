(function (global) {
    "use strict";

    const STATUS_FILTERS = [
        "all",
        "Shipment Created",
        "Packed",
        "Shipped",
        "Out for Delivery",
        "Delivered",
        "Delivery Failed",
        "Returned",
    ];

    function mapEventsForTimeline(events, isCustomer) {
        return (events || []).map(function (ev) {
            const transitionText = ev.previous_status
                ? ev.previous_status + " → " + ev.status
                : ev.status;
            return {
                status: ev.status,
                note: (ev.previous_status ? "[" + transitionText + "] " : "") + (ev.note || ""),
                actor: isCustomer
                    ? (ev.updated_by_label || "Dispatch & Logistics Team")
                    : (ev.updated_by_name + " (" + ev.updated_by_role + ")"),
                time: ev.created_at,
            };
        });
    }

    function renderLiveAdminShipping(container, ctx) {
        const C = global.ISMSComponents;
        const canUpdate = ctx.hasPermission("shipping.update");
        const filters = { status_filter: "all", search: "" };

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading live shipments from SQLite...</div></div></section>';
            ctx.getShippingSummary(function (sumRes) {
                const summary = sumRes.success ? sumRes.data : {
                    total_shipments: 0,
                    pending_dispatch: 0,
                    in_transit: 0,
                    delivered: 0,
                    failed_or_returned: 0,
                };
                ctx.listShipments(filters, function (listRes) {
                    if (!listRes.success) {
                        container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(listRes.error || "Unable to load shipments.") + "</span></div>";
                        return;
                    }
                    draw(summary, listRes.data || []);
                });
            });
        }

        function draw(summary, shipments) {
            container.innerHTML =
                '<div class="kpi-grid">' +
                C.kpiCard({ label: "Total Shipments", value: summary.total_shipments, meta: "1 shipment per approved order", icon: "truck" }) +
                C.kpiCard({ label: "Pending Dispatch", value: summary.pending_dispatch, meta: "Created & Packed", icon: "box" }) +
                C.kpiCard({ label: "In Transit", value: summary.in_transit, meta: "Shipped & Out for Delivery", icon: "mapPin" }) +
                C.kpiCard({ label: "Delivered", value: summary.delivered, meta: summary.failed_or_returned + " failed / returned", icon: "check" }) +
                "</div>" +
                '<section class="glass-panel card">' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                STATUS_FILTERS.map(function (st) {
                    const cls = filters.status_filter === st ? "btn btn-primary btn-sm" : "btn btn-secondary btn-sm";
                    return '<button type="button" class="' + cls + '" data-ship-filter="' + C.esc(st) + '">' + C.esc(st === "all" ? "All Shipments" : st) + "</button>";
                }).join("") +
                "    </div>" +
                '    <div class="toolbar-group">' +
                '      <div class="search-box">' + global.ISMSIcons.get("search") + '<input class="form-control" id="ship-search" placeholder="Search tracking #, order #, recipient..." value="' + C.esc(filters.search) + '" /></div>' +
                '      <button type="button" class="btn btn-secondary btn-sm" id="ship-apply-search">Search</button>' +
                "    </div>" +
                "  </div>" +
                (shipments.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Tracking #</th><th>Order #</th><th>Recipient</th><th>Charge</th><th>Status</th><th>Last Updated</th><th>Actions</th></tr></thead><tbody>' +
                      shipments.map(function (s) {
                          const canStep = canUpdate && (s.allowed_next_statuses || []).length > 0;
                          return (
                              "<tr>" +
                              '<td class="mono"><strong>' + C.esc(s.tracking_number) + "</strong></td>" +
                              '<td class="mono">' + C.esc(s.order_number) + "</td>" +
                              "<td><strong>" + C.esc(s.recipient_name) + '</strong><div style="font-size:var(--text-xs);color:var(--text-muted);">' + C.esc(s.contact_number) + "</div></td>" +
                              "<td>" + C.formatCurrency(s.shipping_charge) + "</td>" +
                              "<td>" + C.statusBadge(s.shipment_status) + "</td>" +
                              "<td>" + C.esc(s.updated_at) + "</td>" +
                              '<td><div style="display:flex;gap:6px;">' +
                              '  <button type="button" class="btn btn-secondary btn-sm" data-ship-timeline="' + s.id + '">Timeline</button>' +
                              (canStep ? '<button type="button" class="btn btn-primary btn-sm" data-ship-update="' + s.id + '">Update Status</button>' : "") +
                              "</div></td></tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Shipments Found", "Shipments are automatically created when Admin approves an order.", "truck")) +
                '  <div class="table-footer"><span>Showing ' + shipments.length + ' shipment(s)</span><span class="badge badge-success"><span class="badge-dot"></span>Live SQLite</span></div>' +
                "</section>";

            container.querySelectorAll("[data-ship-filter]").forEach(function (b) {
                b.addEventListener("click", function () {
                    filters.status_filter = b.getAttribute("data-ship-filter");
                    load();
                });
            });

            const searchEl = container.querySelector("#ship-search");
            searchEl.addEventListener("keydown", function (e) {
                if (e.key === "Enter") { filters.search = searchEl.value.trim(); load(); }
            });
            container.querySelector("#ship-apply-search").addEventListener("click", function () {
                filters.search = searchEl.value.trim();
                load();
            });

            container.querySelectorAll("[data-ship-timeline]").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    const s = shipments.find(function (x) { return x.id === Number(btn.getAttribute("data-ship-timeline")); });
                    if (!s) return;
                    C.openModal({
                        title: "Shipment Details — " + s.tracking_number,
                        large: true,
                        bodyHtml:
                            '<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:14px;">' +
                            '  <div><strong>Order:</strong> <span class="mono">' + C.esc(s.order_number) + "</span> &nbsp;|&nbsp; <strong>Recipient:</strong> " + C.esc(s.recipient_name) + " (" + C.esc(s.contact_number) + ')<br/><span style="font-size:var(--text-xs);color:var(--text-muted);">' + C.esc(s.delivery_address) + "</span></div>" +
                            "  <div>" + C.statusBadge(s.shipment_status) + "</div>" +
                            "</div>" +
                            C.timelineHtml(mapEventsForTimeline(s.events, false)),
                    });
                });
            });

            if (canUpdate) {
                container.querySelectorAll("[data-ship-update]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const s = shipments.find(function (x) { return x.id === Number(btn.getAttribute("data-ship-update")); });
                        if (!s) return;
                        const nextOptions = s.allowed_next_statuses || [];
                        C.openModal({
                            title: "Update Shipment Status — " + s.tracking_number,
                            bodyHtml:
                                '<div class="notice-banner notice-error" id="sh-global-err" style="display:none;"><span></span></div>' +
                                '<div style="margin-bottom:12px;font-size:var(--text-sm);">Current Status: ' + C.statusBadge(s.shipment_status) + "</div>" +
                                '<div class="form-grid">' +
                                '  <div class="form-field full-span"><label class="form-label" for="sh-status">Next Valid Status <span class="required-mark">*</span></label><select class="form-control" id="sh-status">' +
                                nextOptions.map(function (st) {
                                    return '<option value="' + C.esc(st) + '">' + C.esc(st) + "</option>";
                                }).join("") +
                                "  </select></div>" +
                                '  <div class="form-field full-span"><label class="form-label" for="sh-note">Status Note <span class="required-mark">*</span></label><textarea class="form-control" id="sh-note" placeholder="Enter dispatch, hub, or delivery update note..."></textarea><span class="field-error" id="err-sh-note"></span></div>' +
                                "</div>",
                            footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-primary" id="sh-save">Update Status</button>',
                            onMount: function (bd, ft, close) {
                                const saveBtn = ft.querySelector("#sh-save");
                                saveBtn.addEventListener("click", function () {
                                    const nextStatus = bd.querySelector("#sh-status").value;
                                    const note = bd.querySelector("#sh-note").value.trim();
                                    bd.querySelector("#err-sh-note").textContent = note.length >= 3 ? "" : "Status note (min 3 chars) is required.";
                                    if (note.length < 3) return;

                                    saveBtn.disabled = true;
                                    const errEl = bd.querySelector("#sh-global-err");
                                    errEl.style.display = "none";

                                    ctx.updateShipmentStatus(s.id, nextStatus, note, function (res) {
                                        saveBtn.disabled = false;
                                        if (res.success) {
                                            close();
                                            C.showToast("Shipment Updated", s.tracking_number + " is now " + nextStatus + ".", "success");
                                            load();
                                        } else {
                                            errEl.querySelector("span").textContent = res.error || "Unable to update shipment status.";
                                            errEl.style.display = "flex";
                                        }
                                    });
                                });
                            },
                        });
                    });
                });
            }
        }

        load();
    }

    function renderLiveCustomerTrack(container, ctx) {
        const C = global.ISMSComponents;
        let search = "";
        let selectedId = null;

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading your shipment tracking history...</div></div></section>';
            ctx.listMyShipments(search, function (res) {
                if (!res.success) {
                    container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(res.error || "Unable to load shipments.") + "</span></div>";
                    return;
                }
                const shipments = res.data || [];
                if (shipments.length && (!selectedId || !shipments.some(function (x) { return x.id === selectedId; }))) {
                    selectedId = shipments[0].id;
                }
                draw(shipments);
            });
        }

        function draw(shipments) {
            const selected = shipments.find(function (x) { return x.id === selectedId; }) || shipments[0] || null;
            container.innerHTML =
                '<div class="toolbar">' +
                '  <div class="toolbar-group">' +
                '    <div class="search-box">' + global.ISMSIcons.get("search") + '<input class="form-control" id="track-search" placeholder="Search your tracking # or order #..." value="' + C.esc(search) + '" /></div>' +
                '    <button type="button" class="btn btn-secondary btn-sm" id="track-search-btn">Find</button>' +
                "  </div>" +
                '  <span class="badge badge-success"><span class="badge-dot"></span>Live Tracking</span>' +
                "</div>" +
                (shipments.length && selected
                    ? '<div class="two-col-grid">' +
                      '  <section class="glass-panel card">' +
                      '    <div class="card-header"><div><h2 class="card-title">My Shipments</h2><p class="card-subtitle">Manual dispatch updates for your approved orders</p></div></div>' +
                      '    <div style="display:flex;flex-direction:column;gap:10px;">' +
                      shipments.map(function (s) {
                          const activeStyle = selected.id === s.id ? "border-color:var(--accent-primary);background:var(--accent-primary-soft);" : "";
                          return (
                              '<button type="button" class="glass-panel" style="padding:14px;text-align:left;cursor:pointer;display:flex;justify-content:space-between;align-items:center;color:var(--text-main);font-family:inherit;' + activeStyle + '" data-pick-ship="' + s.id + '">' +
                              '  <div><div class="mono" style="font-weight:700;">' + C.esc(s.tracking_number) + '</div><div style="font-size:var(--text-xs);color:var(--text-muted);margin-top:2px;">Order ' + C.esc(s.order_number) + "</div></div>" +
                              C.statusBadge(s.shipment_status) +
                              "</button>"
                          );
                      }).join("") +
                      "    </div>" +
                      "  </section>" +
                      '  <section class="glass-panel card">' +
                      '    <div class="card-header"><div><h2 class="card-title">' + C.esc(selected.tracking_number) + '</h2><p class="card-subtitle">Recipient: ' + C.esc(selected.recipient_name) + " • " + C.esc(selected.delivery_address) + "</p></div>" + C.statusBadge(selected.shipment_status) + "</div>" +
                      '    <div style="font-size:var(--text-xs);color:var(--text-muted);margin-bottom:14px;">Order <span class="mono">' + C.esc(selected.order_number) + "</span> &nbsp;|&nbsp; Shipping Charge: " + C.formatCurrency(selected.shipping_charge) + " &nbsp;|&nbsp; Created: " + C.esc(selected.created_at) + "</div>" +
                      C.timelineHtml(mapEventsForTimeline(selected.events, true)) +
                      "  </section>" +
                      "</div>"
                    : C.emptyState("No Shipments Yet", "Shipments are created automatically once your Pending Approval order is approved by Admin.", "truck"));

            const searchEl = container.querySelector("#track-search");
            searchEl.addEventListener("keydown", function (e) {
                if (e.key === "Enter") { search = searchEl.value.trim(); load(); }
            });
            container.querySelector("#track-search-btn").addEventListener("click", function () {
                search = searchEl.value.trim();
                load();
            });
            container.querySelectorAll("[data-pick-ship]").forEach(function (b) {
                b.addEventListener("click", function () {
                    selectedId = Number(b.getAttribute("data-pick-ship"));
                    draw(shipments);
                });
            });
        }

        load();
    }

    global.ISMSScreensShipping = {
        renderAdminShipping: renderLiveAdminShipping,
        renderCustomerTrack: renderLiveCustomerTrack,
    };
})(window);
