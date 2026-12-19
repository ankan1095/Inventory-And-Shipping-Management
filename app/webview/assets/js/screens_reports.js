(function (global) {
    "use strict";

    function renderLiveReports(container, ctx) {
        const C = global.ISMSComponents;
        const canExport = ctx.hasPermission("reports.export");
        const canAudit = ctx.hasPermission("audit.view");

        let activeTab = "inventory";
        const invFilters = { stock_status: "all", active_filter: "all" };
        const ordFilters = { date_from: "", date_to: "", status_filter: "all" };
        const shpFilters = { date_from: "", date_to: "", status_filter: "all" };
        const audFilters = { action: "all", actor: "", date_from: "", date_to: "" };

        function renderShell(bodyHtml) {
            container.innerHTML =
                '<div class="tab-strip" style="max-width:680px;">' +
                '  <button type="button" class="tab-btn ' + (activeTab === "inventory" ? "is-active" : "") + '" data-rep-tab="inventory">Inventory Report</button>' +
                '  <button type="button" class="tab-btn ' + (activeTab === "orders" ? "is-active" : "") + '" data-rep-tab="orders">Orders Report</button>' +
                '  <button type="button" class="tab-btn ' + (activeTab === "shipping" ? "is-active" : "") + '" data-rep-tab="shipping">Shipping Report</button>' +
                (canAudit ? '  <button type="button" class="tab-btn ' + (activeTab === "audit" ? "is-active" : "") + '" data-rep-tab="audit">Audit Logs</button>' : "") +
                "</div>" +
                bodyHtml;

            container.querySelectorAll("[data-rep-tab]").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    activeTab = btn.getAttribute("data-rep-tab");
                    loadActiveTab();
                });
            });
        }

        function loadActiveTab() {
            renderShell('<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading live SQLite data...</div></div></section>');
            if (activeTab === "inventory") {
                ctx.getInventoryReport(invFilters, function (res) {
                    if (!res.success) return renderError(res.error);
                    drawInventoryReport(res.data);
                });
            } else if (activeTab === "orders") {
                ctx.getOrdersReport(ordFilters, function (res) {
                    if (!res.success) return renderError(res.error);
                    drawOrdersReport(res.data);
                });
            } else if (activeTab === "shipping") {
                ctx.getShippingReport(shpFilters, function (res) {
                    if (!res.success) return renderError(res.error);
                    drawShippingReport(res.data);
                });
            } else if (activeTab === "audit") {
                ctx.listAuditLogs(audFilters, function (res) {
                    if (!res.success) return renderError(res.error);
                    drawAuditLogs(res.data);
                });
            }
        }

        function renderError(msg) {
            renderShell('<div class="notice-banner notice-error"><span>' + C.esc(msg || "Unable to load report.") + "</span></div>");
        }

        function exportButton(reportType, filters) {
            if (!canExport) return "";
            return '<button type="button" class="btn btn-primary btn-sm" id="btn-export-pdf">' + global.ISMSIcons.get("orders") + "<span>Export PDF</span></button>";
        }

        function bindExport(reportType, filters) {
            const btn = container.querySelector("#btn-export-pdf");
            if (!btn) return;
            btn.addEventListener("click", function () {
                btn.disabled = true;
                ctx.exportReportPdf(reportType, filters, true, function (res) {
                    btn.disabled = false;
                    if (res.success) {
                        C.showToast("PDF Exported", "Saved to " + res.data.file_path, "success");
                    } else if (!res.data || !res.data.cancelled) {
                        C.showToast("Export Failed", res.error || "Unable to export PDF.", "error");
                    }
                });
            });
        }

        function drawInventoryReport(data) {
            const s = data.summary || {};
            const rows = data.rows || [];
            const showCost = Boolean(s.include_cost_data);

            renderShell(
                '<div class="kpi-grid">' +
                C.kpiCard({ label: "Total SKUs", value: s.total_skus, meta: s.total_units + " units total", icon: "box" }) +
                C.kpiCard({ label: "Low / Out of Stock", value: (s.low_stock_count || 0) + (s.out_of_stock_count || 0), meta: s.out_of_stock_count + " out of stock", icon: "alert" }) +
                C.kpiCard({ label: "Selling Valuation", value: C.formatCurrency(s.total_selling_valuation), meta: "Python-calculated total", icon: "chart" }) +
                (showCost ? C.kpiCard({ label: "Cost Valuation", value: C.formatCurrency(s.total_cost_valuation), meta: "Purchase value on hand", icon: "warehouse" }) : "") +
                "</div>" +
                '<section class="glass-panel card">' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                '      <select class="form-control" id="rep-inv-stock" style="width:auto;">' +
                '        <option value="all"' + (invFilters.stock_status === "all" ? " selected" : "") + ">All Stock Levels</option>" +
                '        <option value="in_stock"' + (invFilters.stock_status === "in_stock" ? " selected" : "") + ">In Stock</option>" +
                '        <option value="low_stock"' + (invFilters.stock_status === "low_stock" ? " selected" : "") + ">Low Stock</option>" +
                '        <option value="out_of_stock"' + (invFilters.stock_status === "out_of_stock" ? " selected" : "") + ">Out of Stock</option>" +
                "      </select>" +
                '      <select class="form-control" id="rep-inv-active" style="width:auto;">' +
                '        <option value="all"' + (invFilters.active_filter === "all" ? " selected" : "") + ">All Status</option>" +
                '        <option value="active"' + (invFilters.active_filter === "active" ? " selected" : "") + ">Active Only</option>" +
                '        <option value="inactive"' + (invFilters.active_filter === "inactive" ? " selected" : "") + ">Inactive Only</option>" +
                "      </select>" +
                "    </div>" +
                exportButton("inventory", invFilters) +
                "  </div>" +
                (rows.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>SKU</th><th>Product</th><th>Category</th><th>Supplier</th>' + (showCost ? "<th>Purchase</th>" : "") + "<th>Selling</th><th>Stock</th><th>Status</th>" + (showCost ? "<th>Cost Val.</th>" : "") + "<th>Selling Val.</th></tr></thead><tbody>" +
                      rows.map(function (r) {
                          return (
                              "<tr>" +
                              '<td class="mono">' + C.esc(r.sku) + "</td>" +
                              "<td><strong>" + C.esc(r.product_name) + "</strong></td>" +
                              "<td>" + C.esc(r.category_name) + "</td>" +
                              "<td>" + C.esc(r.supplier_name) + "</td>" +
                              (showCost ? "<td>" + C.formatCurrency(r.purchase_price) + "</td>" : "") +
                              "<td>" + C.formatCurrency(r.selling_price) + "</td>" +
                              "<td><strong>" + C.esc(r.stock_quantity) + "</strong></td>" +
                              "<td>" + C.statusBadge(r.stock_status) + "</td>" +
                              (showCost ? "<td>" + C.formatCurrency(r.cost_valuation) + "</td>" : "") +
                              "<td><strong>" + C.formatCurrency(r.selling_valuation) + "</strong></td>" +
                              "</tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Matching Products", "Adjust inventory report filters.", "box")) +
                "</section>"
            );

            container.querySelector("#rep-inv-stock").addEventListener("change", function (e) { invFilters.stock_status = e.target.value; loadActiveTab(); });
            container.querySelector("#rep-inv-active").addEventListener("change", function (e) { invFilters.active_filter = e.target.value; loadActiveTab(); });
            bindExport("inventory", invFilters);
        }

        function drawOrdersReport(data) {
            const s = data.summary || {};
            const rows = data.rows || [];
            renderShell(
                '<div class="kpi-grid">' +
                C.kpiCard({ label: "Total Orders", value: s.total_orders, meta: s.total_items_quantity + " item unit(s)", icon: "orders" }) +
                C.kpiCard({ label: "Pending Approval", value: s.pending_count, meta: "Awaiting Admin review", icon: "alert" }) +
                C.kpiCard({ label: "Approved / Completed", value: s.approved_or_completed_count, meta: s.rejected_or_cancelled_count + " rejected/cancelled", icon: "check" }) +
                C.kpiCard({ label: "Confirmed Revenue", value: C.formatCurrency(s.confirmed_revenue), meta: "Gross ordered: " + C.formatCurrency(s.gross_ordered_total), icon: "chart" }) +
                "</div>" +
                '<section class="glass-panel card">' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                '      <input type="date" class="form-control" id="rep-ord-from" value="' + C.esc(ordFilters.date_from) + '" style="width:auto;" aria-label="From date" />' +
                '      <input type="date" class="form-control" id="rep-ord-to" value="' + C.esc(ordFilters.date_to) + '" style="width:auto;" aria-label="To date" />' +
                '      <select class="form-control" id="rep-ord-status" style="width:auto;">' +
                ["all", "Pending Approval", "Approved", "Completed", "Rejected", "Cancelled"].map(function (st) {
                    return '<option value="' + C.esc(st) + '"' + (ordFilters.status_filter === st ? " selected" : "") + ">" + C.esc(st === "all" ? "All Statuses" : st) + "</option>";
                }).join("") +
                "      </select>" +
                '      <button type="button" class="btn btn-secondary btn-sm" id="rep-ord-apply">Apply</button>' +
                "    </div>" +
                exportButton("orders", ordFilters) +
                "  </div>" +
                (rows.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Order #</th><th>Customer</th><th>Date</th><th>Products</th><th>Qty</th><th>Subtotal</th><th>Shipping</th><th>Grand Total</th><th>Status</th></tr></thead><tbody>' +
                      rows.map(function (r) {
                          return (
                              "<tr>" +
                              '<td class="mono"><strong>' + C.esc(r.order_number) + "</strong></td>" +
                              "<td>" + C.esc(r.customer_name) + "</td>" +
                              "<td>" + C.esc(r.created_at.slice(0, 10)) + "</td>" +
                              '<td class="mono" style="font-size:0.76rem;">' + C.esc(r.products_summary) + "</td>" +
                              "<td>" + C.esc(r.total_quantity) + "</td>" +
                              "<td>" + C.formatCurrency(r.subtotal) + "</td>" +
                              "<td>" + C.formatCurrency(r.shipping_charge) + "</td>" +
                              "<td><strong>" + C.formatCurrency(r.grand_total) + "</strong></td>" +
                              "<td>" + C.statusBadge(r.order_status) + "</td>" +
                              "</tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Matching Orders", "Adjust date range or order status filters.", "orders")) +
                "</section>"
            );

            container.querySelector("#rep-ord-apply").addEventListener("click", function () {
                ordFilters.date_from = container.querySelector("#rep-ord-from").value;
                ordFilters.date_to = container.querySelector("#rep-ord-to").value;
                ordFilters.status_filter = container.querySelector("#rep-ord-status").value;
                loadActiveTab();
            });
            bindExport("orders", ordFilters);
        }

        function drawShippingReport(data) {
            const s = data.summary || {};
            const rows = data.rows || [];
            renderShell(
                '<div class="kpi-grid">' +
                C.kpiCard({ label: "Total Shipments", value: s.total_shipments, meta: "Created from approved orders", icon: "truck" }) +
                C.kpiCard({ label: "In Progress", value: s.in_progress_count, meta: "Active delivery pipeline", icon: "mapPin" }) +
                C.kpiCard({ label: "Delivered", value: s.delivered_count, meta: s.failed_or_returned_count + " failed / returned", icon: "check" }) +
                C.kpiCard({ label: "Shipping Charges", value: C.formatCurrency(s.total_shipping_charges), meta: "Total billed shipping", icon: "chart" }) +
                "</div>" +
                '<section class="glass-panel card">' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                '      <input type="date" class="form-control" id="rep-shp-from" value="' + C.esc(shpFilters.date_from) + '" style="width:auto;" aria-label="From date" />' +
                '      <input type="date" class="form-control" id="rep-shp-to" value="' + C.esc(shpFilters.date_to) + '" style="width:auto;" aria-label="To date" />' +
                '      <select class="form-control" id="rep-shp-status" style="width:auto;">' +
                ["all", "Shipment Created", "Packed", "Shipped", "Out for Delivery", "Delivered", "Delivery Failed", "Returned"].map(function (st) {
                    return '<option value="' + C.esc(st) + '"' + (shpFilters.status_filter === st ? " selected" : "") + ">" + C.esc(st === "all" ? "All Statuses" : st) + "</option>";
                }).join("") +
                "      </select>" +
                '      <button type="button" class="btn btn-secondary btn-sm" id="rep-shp-apply">Apply</button>' +
                "    </div>" +
                exportButton("shipping", shpFilters) +
                "  </div>" +
                (rows.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Tracking #</th><th>Order #</th><th>Customer</th><th>Status</th><th>Charge</th><th>Created</th><th>Delivered</th></tr></thead><tbody>' +
                      rows.map(function (r) {
                          return (
                              "<tr>" +
                              '<td class="mono"><strong>' + C.esc(r.tracking_number) + "</strong></td>" +
                              '<td class="mono">' + C.esc(r.order_number) + "</td>" +
                              "<td>" + C.esc(r.customer_name) + "</td>" +
                              "<td>" + C.statusBadge(r.shipment_status) + "</td>" +
                              "<td>" + C.formatCurrency(r.shipping_charge) + "</td>" +
                              "<td>" + C.esc(r.created_at.slice(0, 10)) + "</td>" +
                              "<td>" + C.esc(r.delivered_at ? r.delivered_at.slice(0, 10) : "-") + "</td>" +
                              "</tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Matching Shipments", "Adjust date range or shipment status filters.", "truck")) +
                "</section>"
            );

            container.querySelector("#rep-shp-apply").addEventListener("click", function () {
                shpFilters.date_from = container.querySelector("#rep-shp-from").value;
                shpFilters.date_to = container.querySelector("#rep-shp-to").value;
                shpFilters.status_filter = container.querySelector("#rep-shp-status").value;
                loadActiveTab();
            });
            bindExport("shipping", shpFilters);
        }

        function drawAuditLogs(data) {
            const logs = data.logs || [];
            const actions = data.actions || [];
            renderShell(
                '<section class="glass-panel card">' +
                '  <div class="card-header"><div><h2 class="card-title">System Audit Log Viewer</h2><p class="card-subtitle">Immutable security and operational trail</p></div><span class="badge badge-success"><span class="badge-dot"></span>Immutable Ledger</span></div>' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                '      <div class="search-box">' + global.ISMSIcons.get("search") + '<input class="form-control" id="aud-actor" placeholder="Search actor or details..." value="' + C.esc(audFilters.actor) + '" /></div>' +
                '      <select class="form-control" id="aud-action" style="width:auto;">' +
                '        <option value="all">All Actions</option>' +
                actions.map(function (a) {
                    return '<option value="' + C.esc(a) + '"' + (audFilters.action === a ? " selected" : "") + ">" + C.esc(a) + "</option>";
                }).join("") +
                "      </select>" +
                '      <input type="date" class="form-control" id="aud-from" value="' + C.esc(audFilters.date_from) + '" style="width:auto;" aria-label="From date" />' +
                '      <input type="date" class="form-control" id="aud-to" value="' + C.esc(audFilters.date_to) + '" style="width:auto;" aria-label="To date" />' +
                '      <button type="button" class="btn btn-secondary btn-sm" id="aud-apply">Filter</button>' +
                "    </div>" +
                "  </div>" +
                (logs.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Timestamp</th><th>Actor</th><th>Action</th><th>Entity</th><th>Details</th></tr></thead><tbody>' +
                      logs.map(function (l) {
                          return (
                              "<tr>" +
                              '<td class="mono" style="font-size:0.75rem;">' + C.esc(l.created_at) + "</td>" +
                              "<td><strong>" + C.esc(l.actor_name) + '</strong><div class="mono" style="font-size:0.73rem;color:var(--text-muted);">@' + C.esc(l.actor_username) + "</div></td>" +
                              '<td><span class="badge badge-info">' + C.esc(l.action) + "</span></td>" +
                              '<td class="mono">' + C.esc(l.entity_type + (l.entity_id ? " #" + l.entity_id : "")) + "</td>" +
                              "<td>" + C.esc(l.details) + "</td>" +
                              "</tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Audit Entries Match", "Try clearing your audit log filters.", "shield")) +
                "</section>"
            );

            container.querySelector("#aud-apply").addEventListener("click", function () {
                audFilters.actor = container.querySelector("#aud-actor").value.trim();
                audFilters.action = container.querySelector("#aud-action").value;
                audFilters.date_from = container.querySelector("#aud-from").value;
                audFilters.date_to = container.querySelector("#aud-to").value;
                loadActiveTab();
            });
        }

        loadActiveTab();
    }

    function renderLiveSettingsAndBackup(container, ctx) {
        const C = global.ISMSComponents;
        const canManage = ctx.hasPermission("settings.manage");

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading settings and backups...</div></div></section>';
            ctx.getShippingChargeSetting(function (shipRes) {
                const shipVal = shipRes.success ? shipRes.data : 0.0;
                if (!canManage) {
                    draw(shipVal, []);
                    return;
                }
                ctx.listBackups(function (bkRes) {
                    draw(shipVal, bkRes.success ? (bkRes.data || []) : []);
                });
            });
        }

        function draw(shippingChargeVal, backups) {
            container.innerHTML =
                '<div class="two-col-grid">' +
                '  <section class="glass-panel card">' +
                '    <div class="card-header"><div><h2 class="card-title">Appearance &amp; Theme</h2><p class="card-subtitle">Persisted locally across restarts</p></div></div>' +
                '    <div style="display:flex;gap:10px;flex-wrap:wrap;">' +
                '      <button type="button" class="btn ' + (ctx.theme === "light" ? "btn-primary" : "btn-secondary") + '" data-set-theme="light">' + global.ISMSIcons.get("sun") + "<span>Light Theme</span></button>" +
                '      <button type="button" class="btn ' + (ctx.theme === "dark" ? "btn-primary" : "btn-secondary") + '" data-set-theme="dark">' + global.ISMSIcons.get("moon") + "<span>Dark Theme</span></button>" +
                "    </div>" +
                "  </section>" +
                '  <section class="glass-panel card">' +
                '    <div class="card-header"><div><h2 class="card-title">Order Defaults</h2><p class="card-subtitle">Configurable flat shipping charge (₹)</p></div></div>' +
                '    <div class="form-grid">' +
                '      <div class="form-field full-span"><label class="form-label" for="set-ship">Default Flat Shipping Charge (₹)</label><input class="form-control" id="set-ship" type="number" step="0.01" min="0" value="' + Number(shippingChargeVal).toFixed(2) + '" /></div>' +
                "    </div>" +
                '    <div style="margin-top:14px;"><button type="button" class="btn btn-primary" id="btn-save-settings">Save Shipping Charge</button></div>' +
                "  </section>" +
                "</div>" +
                (canManage
                    ? '<section class="glass-panel card">' +
                      '  <div class="card-header">' +
                      '    <div><h2 class="card-title">Database Backup &amp; Restore</h2><p class="card-subtitle">Verified SQLite backups stored outside temporary bundle paths</p></div>' +
                      '    <div style="display:flex;gap:8px;flex-wrap:wrap;">' +
                      '      <button type="button" class="btn btn-secondary btn-sm" id="btn-restore-file">Restore from File...</button>' +
                      '      <button type="button" class="btn btn-primary btn-sm" id="btn-create-backup">Create Backup Now</button>' +
                      "    </div>" +
                      "  </div>" +
                      (backups.length
                          ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Backup File</th><th>Size</th><th>Created / Modified</th><th>Action</th></tr></thead><tbody>' +
                            backups.map(function (b) {
                                return (
                                    "<tr>" +
                                    '<td class="mono"><strong>' + C.esc(b.filename) + "</strong></td>" +
                                    "<td>" + C.esc((b.size_bytes / 1024).toFixed(1)) + " KB</td>" +
                                    "<td>" + C.esc(b.modified_at) + "</td>" +
                                    '<td><button type="button" class="btn btn-danger-soft btn-sm" data-restore-path="' + C.esc(b.file_path) + '" data-restore-name="' + C.esc(b.filename) + '">Restore</button></td>' +
                                    "</tr>"
                                );
                            }).join("") +
                            "</tbody></table></div>"
                          : C.emptyState("No Backups Created Yet", "Click 'Create Backup Now' to save a verified SQLite backup.", "warehouse")) +
                      "</section>"
                    : "");

            container.querySelectorAll("[data-set-theme]").forEach(function (b) {
                b.addEventListener("click", function () { ctx.setTheme(b.getAttribute("data-set-theme")); });
            });

            container.querySelector("#btn-save-settings").addEventListener("click", function () {
                const val = Number(container.querySelector("#set-ship").value);
                if (Number.isNaN(val) || val < 0) {
                    C.showToast("Invalid Amount", "Shipping charge cannot be negative.", "error");
                    return;
                }
                ctx.updateShippingChargeSetting(val, function (res) {
                    if (res.success) {
                        C.showToast("Settings Saved", "Default shipping charge set to " + C.formatCurrency(res.data) + ".", "success");
                    } else {
                        C.showToast("Save Failed", res.error || "Unable to update setting.", "error");
                    }
                });
            });

            if (canManage) {
                container.querySelector("#btn-create-backup").addEventListener("click", function () {
                    const btn = container.querySelector("#btn-create-backup");
                    btn.disabled = true;
                    ctx.createBackup(function (res) {
                        btn.disabled = false;
                        if (res.success) {
                            C.showToast("Backup Verified", res.data.filename + " saved safely.", "success");
                            load();
                        } else {
                            C.showToast("Backup Failed", res.error || "Unable to create backup.", "error");
                        }
                    });
                });

                container.querySelector("#btn-restore-file").addEventListener("click", function () {
                    ctx.restoreBackupDialog(function (res) {
                        if (res.success) {
                            C.showToast("Database Restored", "Pre-restore backup saved automatically.", "success");
                            load();
                        } else if (!res.data || !res.data.cancelled) {
                            C.showToast("Restore Blocked", res.error || "Invalid backup file.", "error");
                        }
                    });
                });

                container.querySelectorAll("[data-restore-path]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const path = btn.getAttribute("data-restore-path");
                        const name = btn.getAttribute("data-restore-name");
                        C.confirmDialog(
                            "Restore Database from " + name,
                            "An automatic pre-restore backup of your current database will be created first, and the selected backup will be validated before replacing.",
                            "Validate & Restore",
                            function () {
                                ctx.restoreBackup(path, function (res) {
                                    if (res.success) {
                                        C.showToast("Database Restored", "Restored from " + name + ".", "success");
                                        load();
                                    } else {
                                        C.showToast("Restore Blocked", res.error || "Unable to restore backup.", "error");
                                    }
                                });
                            }
                        );
                    });
                });
            }
        }

        load();
    }

    global.ISMSScreensReports = {
        renderReports: renderLiveReports,
        renderSettings: renderLiveSettingsAndBackup,
    };
})(window);
