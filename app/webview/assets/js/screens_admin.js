(function (global) {
    "use strict";

    function renderAdminOrStaffScreen(container, route, ctx) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        const profile = ctx.profile;
        const isAdmin = profile.key === "admin";

        if (ctx.isAuthenticated && global.ISMSScreensInventory) {
            if (route === "dashboard") {
                global.ISMSScreensInventory.renderDashboard(container, ctx);
                return;
            }
            if (route === "products") {
                global.ISMSScreensInventory.renderProducts(container, ctx);
                return;
            }
            if (route === "categories") {
                global.ISMSScreensInventory.renderCategories(container, ctx);
                return;
            }
            if (route === "inventory") {
                global.ISMSScreensInventory.renderInventory(container, ctx);
                return;
            }
            if (route === "suppliers") {
                global.ISMSScreensInventory.renderSuppliers(container, ctx);
                return;
            }
        }
        if (ctx.isAuthenticated && global.ISMSScreensOrders && route === "orders") {
            global.ISMSScreensOrders.renderAdminOrders(container, ctx);
            return;
        }
        if (ctx.isAuthenticated && global.ISMSScreensShipping && route === "shipping") {
            global.ISMSScreensShipping.renderAdminShipping(container, ctx);
            return;
        }
        if (ctx.isAuthenticated && global.ISMSScreensReports) {
            if (route === "reports") {
                global.ISMSScreensReports.renderReports(container, ctx);
                return;
            }
            if (route === "settings") {
                global.ISMSScreensReports.renderSettings(container, ctx);
                return;
            }
        }

        if (route === "dashboard") {
            renderDashboard(container, ctx, isAdmin);
        } else if (route === "products") {
            renderProducts(container, ctx);
        } else if (route === "categories") {
            renderCategories(container);
        } else if (route === "inventory") {
            renderInventory(container);
        } else if (route === "suppliers") {
            renderSuppliers(container);
        } else if (route === "orders") {
            renderOrders(container, isAdmin);
        } else if (route === "shipping") {
            renderShipping(container);
        } else if (route === "customers") {
            renderCustomers(container, ctx);
        } else if (route === "staff") {
            renderStaff(container, ctx);
        } else if (route === "reports") {
            renderReports(container);
        } else if (route === "settings") {
            renderSettings(container, ctx);
        } else {
            container.innerHTML = C.emptyState("Module Unavailable", "This module is not assigned to the current role.", "shield");
        }
    }

    function renderDashboard(container, ctx, isAdmin) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        const activeProducts = D.products.filter(function (p) { return p.active; });
        const lowStock = activeProducts.filter(function (p) { return p.stock <= p.threshold; });
        const pendingOrders = D.orders.filter(function (o) { return o.status === "Pending Approval"; });
        const approvedOrders = D.orders.filter(function (o) { return o.status === "Approved"; });
        const inProgressShipments = D.shipments.filter(function (s) { return s.status !== "Delivered" && s.status !== "Returned"; });
        const deliveredShipments = D.shipments.filter(function (s) { return s.status === "Delivered"; });

        const canSeeInventory = isAdmin || ctx.profile.permissions.indexOf("inventory") >= 0;
        const canSeeOrders = isAdmin || ctx.profile.permissions.indexOf("orders") >= 0;
        const canSeeShipping = isAdmin || ctx.profile.permissions.indexOf("shipping") >= 0;

        const kpis = [];
        if (canSeeInventory) {
            kpis.push(C.kpiCard({ label: "Active Products", value: activeProducts.length, meta: "9 total SKUs in catalog", icon: "box" }));
            kpis.push(C.kpiCard({ label: "Low / Out of Stock", value: lowStock.length, meta: "Requires restock review", icon: "alert" }));
        }
        if (canSeeOrders) {
            kpis.push(C.kpiCard({ label: "Pending Orders", value: pendingOrders.length, meta: "Awaiting Admin decision", icon: "orders" }));
            kpis.push(C.kpiCard({ label: "Approved Orders", value: approvedOrders.length, meta: "Stock deducted once", icon: "check" }));
        }
        if (canSeeShipping) {
            kpis.push(C.kpiCard({ label: "Shipments In Progress", value: inProgressShipments.length, meta: "Manual dispatch timeline", icon: "truck" }));
            kpis.push(C.kpiCard({ label: "Delivered Shipments", value: deliveredShipments.length, meta: "Completed deliveries", icon: "mapPin" }));
        }

        const workloadBars = [];
        if (canSeeOrders) {
            workloadBars.push({ label: "Pending Approval Orders", value: pendingOrders.length, color: "var(--warning-text)" });
            workloadBars.push({ label: "Approved Orders", value: approvedOrders.length, color: "var(--accent-primary)" });
        }
        if (canSeeInventory) {
            const healthyStock = activeProducts.filter(function (p) { return p.stock > p.threshold; }).length;
            const outOfStock = activeProducts.filter(function (p) { return p.stock === 0; }).length;
            workloadBars.push({ label: "Healthy Stock SKUs", value: healthyStock, color: "var(--success-text)" });
            workloadBars.push({ label: "Low-Stock SKUs", value: lowStock.length, color: "var(--warning-text)" });
            if (!canSeeOrders) {
                workloadBars.push({ label: "Out-of-Stock SKUs", value: outOfStock, color: "var(--error-text)" });
            }
        }
        if (canSeeShipping) {
            workloadBars.push({ label: "Shipments In Progress", value: inProgressShipments.length, color: "var(--info-text)" });
            workloadBars.push({ label: "Delivered Shipments", value: deliveredShipments.length, color: "var(--success-text)" });
        }

        container.innerHTML =
            C.previewNotice(
                isAdmin
                    ? "Admin Dashboard showing sample KPIs, pending order approvals, and low-stock alerts."
                    : "Staff Dashboard showing only modules permitted for " + ctx.profile.label + "."
            ) +
            '<div class="kpi-grid">' + kpis.join("") + "</div>" +
            '<div class="split-grid">' +
            '  <section class="glass-panel card">' +
            '    <div class="card-header">' +
            '      <div><h2 class="card-title">' + (canSeeOrders ? "Recent Orders Queue" : "Low-Stock Inventory Watch") + '</h2><p class="card-subtitle">Quick operational overview from sample data</p></div>' +
            '      <button type="button" class="btn btn-secondary btn-sm" id="dash-open-primary">' + (canSeeOrders ? "Open Orders" : "Open Inventory") + "</button>" +
            "    </div>" +
            (canSeeOrders
                ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Order #</th><th>Customer</th><th>Total</th><th>Status</th></tr></thead><tbody>' +
                  D.orders.slice(0, 4).map(function (o) {
                      return "<tr><td class=\"mono\">" + C.esc(o.orderNumber) + "</td><td>" + C.esc(o.customerName) + "</td><td>" + C.formatCurrency(o.grandTotal) + "</td><td>" + C.statusBadge(o.status) + "</td></tr>";
                  }).join("") +
                  "</tbody></table></div>"
                : '<div class="table-wrap"><table class="data-table"><thead><tr><th>SKU</th><th>Product</th><th>Stock</th><th>Threshold</th></tr></thead><tbody>' +
                  lowStock.map(function (p) {
                      return "<tr><td class=\"mono\">" + C.esc(p.sku) + "</td><td>" + C.esc(p.name) + "</td><td>" + C.esc(p.stock) + "</td><td>" + C.esc(p.threshold) + "</td></tr>";
                  }).join("") +
                  "</tbody></table></div>") +
            "  </section>" +
            '  <section class="glass-panel card">' +
            '    <div class="card-header"><div><h2 class="card-title">Workload Breakdown</h2><p class="card-subtitle">Permitted module metrics</p></div></div>' +
            C.barChartSvg(workloadBars) +
            "  </section>" +
            "</div>";

        const btn = container.querySelector("#dash-open-primary");
        if (btn) {
            btn.addEventListener("click", function () {
                ctx.navigate(canSeeOrders ? "orders" : "inventory");
            });
        }
    }

    function renderProducts(container, ctx) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        let query = "";
        let catFilter = "all";
        let sortBy = "name";

        function draw() {
            const rows = D.products
                .filter(function (p) {
                    const matchQ = !query || p.name.toLowerCase().indexOf(query) >= 0 || p.sku.toLowerCase().indexOf(query) >= 0;
                    const matchC = catFilter === "all" || p.category === catFilter;
                    return matchQ && matchC;
                })
                .sort(function (a, b) {
                    if (sortBy === "price") return a.price - b.price;
                    if (sortBy === "stock") return a.stock - b.stock;
                    return a.name.localeCompare(b.name);
                });

            container.innerHTML =
                C.previewNotice("Product Management UI preview. Saving/deactivating persists to SQLite in Phase 4.") +
                '<section class="glass-panel card">' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                '      <div class="search-box">' + global.ISMSIcons.get("search") + '<input class="form-control" id="prod-search" placeholder="Search SKU or name..." value="' + C.esc(query) + '" /></div>' +
                '      <select class="form-control" id="prod-cat" style="width:auto;">' +
                '        <option value="all">All Categories</option>' +
                D.categories.map(function (c) {
                    return '<option value="' + C.esc(c.name) + '"' + (catFilter === c.name ? " selected" : "") + ">" + C.esc(c.name) + "</option>";
                }).join("") +
                "      </select>" +
                '      <select class="form-control" id="prod-sort" style="width:auto;">' +
                '        <option value="name"' + (sortBy === "name" ? " selected" : "") + ">Sort: Name</option>" +
                '        <option value="price"' + (sortBy === "price" ? " selected" : "") + ">Sort: Price</option>" +
                '        <option value="stock"' + (sortBy === "stock" ? " selected" : "") + ">Sort: Stock</option>" +
                "      </select>" +
                "    </div>" +
                '    <button type="button" class="btn btn-primary" id="btn-add-product">' + global.ISMSIcons.get("plus") + "<span>Add Product</span></button>" +
                "  </div>" +
                (rows.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>SKU</th><th>Product Name</th><th>Category</th><th>Unit Price</th><th>Stock</th><th>Status</th><th>Actions</th></tr></thead><tbody>' +
                      rows.map(function (p) {
                          const stockState = p.stock === 0 ? "Out of Stock" : p.stock <= p.threshold ? "Low Stock" : "In Stock";
                          return (
                              "<tr>" +
                              '<td class="mono">' + C.esc(p.sku) + "</td>" +
                              "<td><strong>" + C.esc(p.name) + "</strong></td>" +
                              "<td>" + C.esc(p.category) + "</td>" +
                              "<td>" + C.formatCurrency(p.price) + "</td>" +
                              "<td>" + C.esc(p.stock) + " " + C.statusBadge(stockState) + "</td>" +
                              "<td>" + C.statusBadge(p.active ? "Active" : "Inactive") + "</td>" +
                              '<td><div style="display:flex;gap:6px;">' +
                              '  <button type="button" class="btn btn-secondary btn-sm" data-edit-prod="' + p.id + '">Edit</button>' +
                              (p.active ? '<button type="button" class="btn btn-danger-soft btn-sm" data-deact-prod="' + p.id + '">Deactivate</button>' : "") +
                              "</div></td></tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Matching Products", "Try clearing your search or category filter.", "box")) +
                '  <div class="table-footer"><span>Showing ' + rows.length + " of " + D.products.length + " sample products</span><span>SKU uniqueness enforced in Python (Phase 4)</span></div>" +
                "</section>";

            container.querySelector("#prod-search").addEventListener("input", function (e) {
                query = e.target.value.trim().toLowerCase();
                draw();
                const el = container.querySelector("#prod-search");
                el.focus();
                el.setSelectionRange(el.value.length, el.value.length);
            });
            container.querySelector("#prod-cat").addEventListener("change", function (e) { catFilter = e.target.value; draw(); });
            container.querySelector("#prod-sort").addEventListener("change", function (e) { sortBy = e.target.value; draw(); });
            container.querySelector("#btn-add-product").addEventListener("click", function () { openProductModal(null); });
            container.querySelectorAll("[data-edit-prod]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const id = Number(b.getAttribute("data-edit-prod"));
                    const prod = D.products.find(function (x) { return x.id === id; });
                    openProductModal(prod);
                });
            });
            container.querySelectorAll("[data-deact-prod]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const id = Number(b.getAttribute("data-deact-prod"));
                    const prod = D.products.find(function (x) { return x.id === id; });
                    C.confirmDialog(
                        "Deactivate Product",
                        "Deactivate '" + (prod ? prod.name : "") + "'? Deactivated products cannot be newly ordered, while past order snapshots remain intact.",
                        "Confirm Deactivate",
                        function () { C.showToast("Preview Confirmation", "Product deactivation persists in Phase 4.", "info"); }
                    );
                });
            });
        }

        function openProductModal(prod) {
            C.openModal({
                title: prod ? "Edit Product (" + prod.sku + ")" : "Add New Product",
                bodyHtml:
                    '<form id="prod-modal-form" class="form-grid" novalidate>' +
                    '  <div class="form-field"><label class="form-label" for="pm-sku">SKU <span class="required-mark">*</span></label><input class="form-control" id="pm-sku" value="' + C.esc(prod ? prod.sku : "") + '" placeholder="BOX-NEW-01" /><span class="field-error" id="err-pm-sku"></span></div>' +
                    '  <div class="form-field"><label class="form-label" for="pm-name">Product Name <span class="required-mark">*</span></label><input class="form-control" id="pm-name" value="' + C.esc(prod ? prod.name : "") + '" placeholder="Product title" /><span class="field-error" id="err-pm-name"></span></div>' +
                    '  <div class="form-field"><label class="form-label" for="pm-price">Unit Price (₹) <span class="required-mark">*</span></label><input class="form-control" id="pm-price" type="number" min="0" step="0.01" value="' + (prod ? prod.price : "") + '" /><span class="field-error" id="err-pm-price"></span></div>' +
                    '  <div class="form-field"><label class="form-label" for="pm-thresh">Low-Stock Threshold</label><input class="form-control" id="pm-thresh" type="number" min="0" value="' + (prod ? prod.threshold : 10) + '" /><span class="field-error"></span></div>' +
                    '  <div class="form-field full-span"><label class="form-label" for="pm-desc">Description</label><textarea class="form-control" id="pm-desc">' + C.esc(prod ? prod.description : "") + "</textarea></div>" +
                    "</form>",
                footerHtml:
                    '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button>' +
                    '<button type="button" class="btn btn-primary" id="pm-save">Validate Preview</button>',
                onMount: function (body, footer, close) {
                    footer.querySelector("#pm-save").addEventListener("click", function () {
                        const sku = body.querySelector("#pm-sku").value.trim();
                        const name = body.querySelector("#pm-name").value.trim();
                        const price = Number(body.querySelector("#pm-price").value);
                        body.querySelector("#err-pm-sku").textContent = sku ? "" : "Unique SKU is required.";
                        body.querySelector("#err-pm-name").textContent = name ? "" : "Product name is required.";
                        body.querySelector("#err-pm-price").textContent = price > 0 ? "" : "Enter a positive price.";
                        if (sku && name && price > 0) {
                            close();
                            C.showToast("Product Form Validated", "Database persistence connects in Phase 4.", "info");
                        }
                    });
                },
            });
        }

        draw();
    }

    function renderCategories(container) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        container.innerHTML =
            C.previewNotice("Categories UI preview.") +
            '<section class="glass-panel card">' +
            '  <div class="card-header"><div><h2 class="card-title">Product Categories</h2><p class="card-subtitle">Organise products and catalogue filters</p></div><button type="button" class="btn btn-primary" id="btn-add-cat">' + global.ISMSIcons.get("plus") + "<span>Add Category</span></button></div>" +
            '  <div class="table-wrap"><table class="data-table"><thead><tr><th>Category Name</th><th>Description</th><th>Products</th><th>Status</th></tr></thead><tbody>' +
            D.categories.map(function (c) {
                return "<tr><td><strong>" + C.esc(c.name) + "</strong></td><td>" + C.esc(c.description) + "</td><td>" + C.esc(c.productCount) + "</td><td>" + C.statusBadge(c.active ? "Active" : "Inactive") + "</td></tr>";
            }).join("") +
            "</tbody></table></div></section>";

        container.querySelector("#btn-add-cat").addEventListener("click", function () {
            C.openModal({
                title: "Add Category (Preview)",
                bodyHtml: '<div class="form-field"><label class="form-label" for="cat-name">Category Name <span class="required-mark">*</span></label><input class="form-control" id="cat-name" placeholder="e.g. Protective Mailers" /><span class="field-error" id="err-cat"></span></div>',
                footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-primary" id="cat-save">Validate</button>',
                onMount: function (b, f, close) {
                    f.querySelector("#cat-save").addEventListener("click", function () {
                        const v = b.querySelector("#cat-name").value.trim();
                        b.querySelector("#err-cat").textContent = v ? "" : "Category name is required.";
                        if (v) { close(); C.showToast("Category Validated", "Phase 4 persists categories to SQLite.", "info"); }
                    });
                },
            });
        });
    }

    function renderInventory(container) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        container.innerHTML =
            C.previewNotice("Inventory & Stock Movement preview. Negative stock is blocked in Python services (Phase 4).") +
            '<div class="two-col-grid">' +
            '  <section class="glass-panel card">' +
            '    <div class="card-header"><div><h2 class="card-title">Current Stock Levels</h2><p class="card-subtitle">Includes low-stock threshold alerts</p></div><button type="button" class="btn btn-primary btn-sm" id="btn-stock-adj">Record Stock Movement</button></div>' +
            '    <div class="table-wrap"><table class="data-table"><thead><tr><th>SKU</th><th>Product</th><th>Qty</th><th>Threshold</th><th>Health</th></tr></thead><tbody>' +
            D.products.filter(function (p) { return p.active; }).map(function (p) {
                const st = p.stock === 0 ? "Out of Stock" : p.stock <= p.threshold ? "Low Stock" : "In Stock";
                return "<tr><td class=\"mono\">" + C.esc(p.sku) + "</td><td>" + C.esc(p.name) + "</td><td><strong>" + C.esc(p.stock) + "</strong></td><td>" + C.esc(p.threshold) + "</td><td>" + C.statusBadge(st) + "</td></tr>";
            }).join("") +
            "    </tbody></table></div>" +
            "  </section>" +
            '  <section class="glass-panel card">' +
            '    <div class="card-header"><div><h2 class="card-title">Stock Movement History</h2><p class="card-subtitle">Audit trail of IN, OUT, and ADJUSTMENT events</p></div></div>' +
            '    <div class="table-wrap"><table class="data-table"><thead><tr><th>Type</th><th>SKU</th><th>Delta</th><th>New Qty</th><th>Reason</th></tr></thead><tbody>' +
            D.stockMovements.map(function (m) {
                return "<tr><td>" + C.statusBadge(m.type) + '</td><td class="mono">' + C.esc(m.sku) + "</td><td>" + C.esc(m.qty) + "</td><td>" + C.esc(m.next) + "</td><td>" + C.esc(m.reason) + "</td></tr>";
            }).join("") +
            "    </tbody></table></div>" +
            "  </section>" +
            "</div>";

        container.querySelector("#btn-stock-adj").addEventListener("click", function () {
            C.openModal({
                title: "Record Stock Movement (Preview)",
                bodyHtml:
                    '<div class="form-grid">' +
                    '  <div class="form-field"><label class="form-label" for="mv-type">Movement Type</label><select class="form-control" id="mv-type"><option value="IN">Stock IN</option><option value="OUT">Stock OUT</option><option value="ADJUSTMENT">ADJUSTMENT</option></select></div>' +
                    '  <div class="form-field"><label class="form-label" for="mv-qty">Quantity <span class="required-mark">*</span></label><input class="form-control" id="mv-qty" type="number" min="1" value="10" /><span class="field-error" id="err-mv-qty"></span></div>' +
                    '  <div class="form-field full-span"><label class="form-label" for="mv-reason">Reason <span class="required-mark">*</span></label><input class="form-control" id="mv-reason" placeholder="Supplier receipt or manual count adjustment" /><span class="field-error" id="err-mv-reason"></span></div>' +
                    "</div>",
                footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-primary" id="mv-save">Validate Movement</button>',
                onMount: function (b, f, close) {
                    f.querySelector("#mv-save").addEventListener("click", function () {
                        const qty = Number(b.querySelector("#mv-qty").value);
                        const reason = b.querySelector("#mv-reason").value.trim();
                        b.querySelector("#err-mv-qty").textContent = qty > 0 ? "" : "Quantity must be positive.";
                        b.querySelector("#err-mv-reason").textContent = reason ? "" : "Reason is required.";
                        if (qty > 0 && reason) { close(); C.showToast("Movement Validated", "Transactional stock updates connect in Phase 4.", "info"); }
                    });
                },
            });
        });
    }

    function renderSuppliers(container) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        container.innerHTML =
            C.previewNotice("Supplier Management UI preview.") +
            '<section class="glass-panel card">' +
            '  <div class="card-header"><div><h2 class="card-title">Suppliers</h2><p class="card-subtitle">Vendors linked to inventory SKUs</p></div></div>' +
            '  <div class="table-wrap"><table class="data-table"><thead><tr><th>Supplier</th><th>Contact Person</th><th>Phone</th><th>Email</th><th>Address</th><th>Status</th></tr></thead><tbody>' +
            D.suppliers.map(function (s) {
                return "<tr><td><strong>" + C.esc(s.name) + "</strong></td><td>" + C.esc(s.contact) + "</td><td>" + C.esc(s.phone) + "</td><td>" + C.esc(s.email) + "</td><td>" + C.esc(s.address) + "</td><td>" + C.statusBadge(s.active ? "Active" : "Inactive") + "</td></tr>";
            }).join("") +
            "  </tbody></table></div></section>";
    }

    function renderOrders(container, isAdmin) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        let statusFilter = "all";

        function draw() {
            const list = D.orders.filter(function (o) {
                return statusFilter === "all" || o.status === statusFilter;
            });

            container.innerHTML =
                C.previewNotice("Order Review & Approval UI preview. Atomic stock deduction and shipment creation connect in Phases 5-6.") +
                '<section class="glass-panel card">' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                ["all", "Pending Approval", "Approved", "Rejected", "Completed"].map(function (st) {
                    const cls = statusFilter === st ? "btn btn-primary btn-sm" : "btn btn-secondary btn-sm";
                    return '<button type="button" class="' + cls + '" data-ord-filter="' + C.esc(st) + '">' + C.esc(st === "all" ? "All Orders" : st) + "</button>";
                }).join("") +
                "    </div>" +
                "  </div>" +
                '  <div class="table-wrap"><table class="data-table"><thead><tr><th>Order #</th><th>Customer</th><th>Date</th><th>Total</th><th>Status</th><th>Actions</th></tr></thead><tbody>' +
                list.map(function (o) {
                    return (
                        "<tr>" +
                        '<td class="mono">' + C.esc(o.orderNumber) + "</td>" +
                        "<td>" + C.esc(o.customerName) + "</td>" +
                        "<td>" + C.esc(o.createdAt) + "</td>" +
                        "<td><strong>" + C.formatCurrency(o.grandTotal) + "</strong></td>" +
                        "<td>" + C.statusBadge(o.status) + "</td>" +
                        '<td><div style="display:flex;gap:6px;">' +
                        '  <button type="button" class="btn btn-secondary btn-sm" data-view-order="' + o.id + '">Details</button>' +
                        (isAdmin && o.status === "Pending Approval"
                            ? '<button type="button" class="btn btn-primary btn-sm" data-approve-order="' + o.id + '">Approve</button><button type="button" class="btn btn-danger-soft btn-sm" data-reject-order="' + o.id + '">Reject</button>'
                            : "") +
                        "</div></td></tr>"
                    );
                }).join("") +
                "  </tbody></table></div></section>";

            container.querySelectorAll("[data-ord-filter]").forEach(function (b) {
                b.addEventListener("click", function () { statusFilter = b.getAttribute("data-ord-filter"); draw(); });
            });
            container.querySelectorAll("[data-view-order]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const ord = D.orders.find(function (x) { return x.id === Number(b.getAttribute("data-view-order")); });
                    if (!ord) return;
                    C.openModal({
                        title: "Order Details — " + ord.orderNumber,
                        large: true,
                        bodyHtml:
                            '<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:16px;">' +
                            "  <div><strong>Customer:</strong> " + C.esc(ord.customerName) + "<br/><span style=\"font-size:var(--text-xs);color:var(--text-muted);\">" + C.esc(ord.address) + " • " + C.esc(ord.phone) + "</span></div>" +
                            "  <div>" + C.statusBadge(ord.status) + "</div>" +
                            "</div>" +
                            (ord.rejectionReason ? '<div class="notice-banner notice-error"><span><strong>Rejection Reason:</strong> ' + C.esc(ord.rejectionReason) + "</span></div>" : "") +
                            '<div class="table-wrap"><table class="data-table"><thead><tr><th>SKU Snapshot</th><th>Product Snapshot</th><th>Unit Price</th><th>Qty</th><th>Line Total</th></tr></thead><tbody>' +
                            ord.items.map(function (it) {
                                return '<tr><td class="mono">' + C.esc(it.sku) + "</td><td>" + C.esc(it.name) + "</td><td>" + C.formatCurrency(it.price) + "</td><td>" + C.esc(it.qty) + "</td><td><strong>" + C.formatCurrency(it.total) + "</strong></td></tr>";
                            }).join("") +
                            "</tbody></table></div>" +
                            '<div style="margin-top:14px;text-align:right;font-size:var(--text-sm);">Subtotal: <strong>' + C.formatCurrency(ord.subtotal) + "</strong> &nbsp;|&nbsp; Shipping: <strong>" + C.formatCurrency(ord.shippingCharge) + "</strong> &nbsp;|&nbsp; Grand Total: <strong>" + C.formatCurrency(ord.grandTotal) + "</strong></div>",
                    });
                });
            });
            container.querySelectorAll("[data-approve-order]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const ord = D.orders.find(function (x) { return x.id === Number(b.getAttribute("data-approve-order")); });
                    C.confirmDialog(
                        "Approve Order " + (ord ? ord.orderNumber : ""),
                        "Approving rechecks stock in one transaction, deducts stock once, and auto-creates a shipment with a unique tracking number (implemented in Phase 5-6).",
                        "Confirm Approve Preview",
                        function () { C.showToast("Approval Flow Previewed", "Transactional approval runs in Phase 5.", "info"); }
                    );
                });
            });
            container.querySelectorAll("[data-reject-order]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const ord = D.orders.find(function (x) { return x.id === Number(b.getAttribute("data-reject-order")); });
                    C.openModal({
                        title: "Reject Order " + (ord ? ord.orderNumber : ""),
                        bodyHtml: '<div class="form-field"><label class="form-label" for="rej-reason">Rejection Reason <span class="required-mark">*</span></label><textarea class="form-control" id="rej-reason" placeholder="Explain why this order cannot be fulfilled..."></textarea><span class="field-error" id="err-rej"></span></div>',
                        footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-danger" id="rej-submit">Confirm Reject Preview</button>',
                        onMount: function (bd, ft, close) {
                            ft.querySelector("#rej-submit").addEventListener("click", function () {
                                const r = bd.querySelector("#rej-reason").value.trim();
                                bd.querySelector("#err-rej").textContent = r ? "" : "Rejection reason is required.";
                                if (r) { close(); C.showToast("Rejection Validated", "Order rejection persists in Phase 5.", "info"); }
                            });
                        },
                    });
                });
            });
        }

        draw();
    }

    function renderShipping(container) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        container.innerHTML =
            C.previewNotice("Manual Shipping & Tracking Timeline UI preview. Transition validation runs in Python (Phase 6).") +
            '<section class="glass-panel card">' +
            '  <div class="card-header"><div><h2 class="card-title">Shipments</h2><p class="card-subtitle">Manual shipment dispatch and status timeline</p></div></div>' +
            '  <div class="table-wrap"><table class="data-table"><thead><tr><th>Tracking #</th><th>Order #</th><th>Recipient</th><th>Charge</th><th>Status</th><th>Last Updated</th><th>Actions</th></tr></thead><tbody>' +
            D.shipments.map(function (s) {
                return (
                    "<tr>" +
                    '<td class="mono"><strong>' + C.esc(s.trackingNumber) + "</strong></td>" +
                    '<td class="mono">' + C.esc(s.orderNumber) + "</td>" +
                    "<td>" + C.esc(s.recipient) + "</td>" +
                    "<td>" + C.formatCurrency(s.shippingCharge) + "</td>" +
                    "<td>" + C.statusBadge(s.status) + "</td>" +
                    "<td>" + C.esc(s.updatedAt) + "</td>" +
                    '<td><div style="display:flex;gap:6px;">' +
                    '  <button type="button" class="btn btn-secondary btn-sm" data-ship-timeline="' + s.id + '">Timeline</button>' +
                    '  <button type="button" class="btn btn-primary btn-sm" data-ship-update="' + s.id + '">Update Status</button>' +
                    "</div></td></tr>"
                );
            }).join("") +
            "  </tbody></table></div></section>";

        container.querySelectorAll("[data-ship-timeline]").forEach(function (b) {
            b.addEventListener("click", function () {
                const s = D.shipments.find(function (x) { return x.id === Number(b.getAttribute("data-ship-timeline")); });
                if (!s) return;
                C.openModal({
                    title: "Shipment Timeline — " + s.trackingNumber,
                    large: true,
                    bodyHtml:
                        '<div style="margin-bottom:14px;"><strong>Order:</strong> <span class="mono">' + C.esc(s.orderNumber) + "</span> &nbsp;|&nbsp; <strong>Address:</strong> " + C.esc(s.address) + "</div>" +
                        C.timelineHtml(s.events),
                });
            });
        });

        container.querySelectorAll("[data-ship-update]").forEach(function (b) {
            b.addEventListener("click", function () {
                const s = D.shipments.find(function (x) { return x.id === Number(b.getAttribute("data-ship-update")); });
                if (!s) return;
                C.openModal({
                    title: "Update Shipment Status — " + s.trackingNumber,
                    bodyHtml:
                        '<div class="form-grid">' +
                        '  <div class="form-field full-span"><label class="form-label" for="sh-status">Next Status</label><select class="form-control" id="sh-status">' +
                        ["Shipment Created", "Packed", "Shipped", "Out for Delivery", "Delivered", "Delivery Failed", "Returned"].map(function (st) {
                            return '<option value="' + st + '"' + (st === s.status ? " selected" : "") + ">" + st + "</option>";
                        }).join("") +
                        "  </select></div>" +
                        '  <div class="form-field full-span"><label class="form-label" for="sh-note">Status Note <span class="required-mark">*</span></label><textarea class="form-control" id="sh-note" placeholder="Add manual dispatch or delivery note..."></textarea><span class="field-error" id="err-sh-note"></span></div>' +
                        "</div>",
                    footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-primary" id="sh-save">Validate Status Update</button>',
                    onMount: function (bd, ft, close) {
                        ft.querySelector("#sh-save").addEventListener("click", function () {
                            const note = bd.querySelector("#sh-note").value.trim();
                            bd.querySelector("#err-sh-note").textContent = note ? "" : "Status note is required.";
                            if (note) { close(); C.showToast("Status Update Validated", "Shipment transition persists in Phase 6.", "info"); }
                        });
                    },
                });
            });
        });
    }

    function renderCustomers(container, ctx) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;

        if (!ctx || !ctx.isAuthenticated) {
            container.innerHTML =
                C.previewNotice("Customer Directory UI preview.") +
                '<section class="glass-panel card"><div class="card-header"><div><h2 class="card-title">Registered Customers</h2><p class="card-subtitle">Customer accounts created via self-registration or Admin</p></div></div>' +
                '<div class="table-wrap"><table class="data-table"><thead><tr><th>Name</th><th>Username</th><th>Phone</th><th>Email</th><th>Orders</th><th>Status</th></tr></thead><tbody>' +
                D.customers.map(function (c) {
                    return "<tr><td><strong>" + C.esc(c.name) + '</strong></td><td class="mono">' + C.esc(c.username) + "</td><td>" + C.esc(c.phone) + "</td><td>" + C.esc(c.email) + "</td><td>" + C.esc(c.ordersCount) + "</td><td>" + C.statusBadge(c.status) + "</td></tr>";
                }).join("") +
                "</tbody></table></div></section>";
            return;
        }

        container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading registered customers from SQLite...</div></div></section>';
        ctx.listCustomers(function (res) {
            if (!res.success) {
                container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(res.error || "Unable to load customers.") + "</span></div>";
                return;
            }
            const rows = res.data || [];
            container.innerHTML =
                '<section class="glass-panel card">' +
                '  <div class="card-header"><div><h2 class="card-title">Registered Customers</h2><p class="card-subtitle">Live customer accounts stored in SQLite</p></div><span class="badge badge-success"><span class="badge-dot"></span>Live SQLite</span></div>' +
                (rows.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Name</th><th>Username</th><th>Phone</th><th>Email</th><th>Address</th><th>Status</th></tr></thead><tbody>' +
                      rows.map(function (c) {
                          return "<tr><td><strong>" + C.esc(c.full_name) + '</strong></td><td class="mono">' + C.esc(c.username) + "</td><td>" + C.esc(c.phone) + "</td><td>" + C.esc(c.email || "-") + "</td><td>" + C.esc(c.address) + "</td><td>" + C.statusBadge(c.is_active ? "Active" : "Inactive") + "</td></tr>";
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Registered Customers Yet", "Customers can self-register from the Sign Up tab on the login screen.", "users")) +
                "</section>";
        });
    }

    function renderStaff(container, ctx) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;

        if (!ctx || !ctx.isAuthenticated) {
            container.innerHTML =
                C.previewNotice("Staff & Role Management UI preview. Only Admin can create Staff accounts or assign permissions.") +
                '<section class="glass-panel card"><div class="card-header"><div><h2 class="card-title">Staff &amp; Roles</h2><p class="card-subtitle">Role-based permission assignments enforced in Python</p></div><button type="button" class="btn btn-primary" id="btn-add-staff">' + global.ISMSIcons.get("plus") + "<span>Create Staff Account</span></button></div>" +
                '<div class="table-wrap"><table class="data-table"><thead><tr><th>Name</th><th>Username</th><th>Role</th><th>Assigned Permissions</th><th>Status</th></tr></thead><tbody>' +
                D.staffMembers.map(function (m) {
                    return "<tr><td><strong>" + C.esc(m.name) + '</strong></td><td class="mono">' + C.esc(m.username) + "</td><td>" + C.esc(m.role) + "</td><td>" + m.permissions.map(function (p) { return '<span class="badge badge-info" style="margin:2px;">' + C.esc(p) + "</span>"; }).join("") + "</td><td>" + C.statusBadge(m.status) + "</td></tr>";
                }).join("") +
                "</tbody></table></div></section>";
            return;
        }

        function loadAndRender() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading staff accounts and role permissions...</div></div></section>';
            ctx.listStaffManagementData(function (res) {
                if (!res.success) {
                    container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(res.error || "Unable to load staff data.") + "</span></div>";
                    return;
                }
                const payload = res.data;
                const users = payload.users || [];
                const roles = (payload.roles || []).filter(function (r) {
                    return r.role_name !== "Admin" && r.role_name !== "Customer";
                });
                const allPerms = payload.permissions || [];
                const roleOptions = payload.staff_role_options || ["Inventory Staff", "Shipping Staff"];

                container.innerHTML =
                    '<div style="display:flex;flex-direction:column;gap:20px;">' +
                    '<section class="glass-panel card">' +
                    '  <div class="card-header">' +
                    '    <div><h2 class="card-title">Admin &amp; Staff Accounts</h2><p class="card-subtitle">Only Admin can create Staff accounts and activate/deactivate users</p></div>' +
                    '    <button type="button" class="btn btn-primary" id="btn-add-staff">' + global.ISMSIcons.get("plus") + "<span>Create Staff Account</span></button>" +
                    "  </div>" +
                    '  <div class="table-wrap"><table class="data-table"><thead><tr><th>Name</th><th>Username</th><th>Role</th><th>Status</th><th>Actions</th></tr></thead><tbody>' +
                    users.map(function (u) {
                        const isSelf = ctx.authenticatedUser && u.id === ctx.authenticatedUser.user_id;
                        const canToggle = u.role_name !== "Admin" && !isSelf;
                        return (
                            "<tr>" +
                            "<td><strong>" + C.esc(u.full_name) + "</strong>" + (isSelf ? ' <span class="badge badge-info">You</span>' : "") + "</td>" +
                            '<td class="mono">' + C.esc(u.username) + "</td>" +
                            "<td>" + C.esc(u.role_name) + "</td>" +
                            "<td>" + C.statusBadge(u.is_active ? "Active" : "Inactive") + "</td>" +
                            "<td>" +
                            (canToggle
                                ? '<button type="button" class="btn btn-secondary btn-sm" data-toggle-user="' + u.id + '" data-next-active="' + (!u.is_active) + '">' + (u.is_active ? "Deactivate" : "Activate") + "</button>"
                                : '<span style="font-size:var(--text-xs);color:var(--text-muted);">Protected</span>') +
                            "</td></tr>"
                        );
                    }).join("") +
                    "  </tbody></table></div>" +
                    "</section>" +
                    '<section class="glass-panel card">' +
                    '  <div class="card-header"><div><h2 class="card-title">Staff Role Permissions</h2><p class="card-subtitle">Permissions are enforced in Python services on every call</p></div></div>' +
                    '  <div class="two-col-grid">' +
                    roles.map(function (role) {
                        return (
                            '<div class="glass-panel" style="padding:16px;" data-role-card="' + role.id + '">' +
                            '  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">' +
                            '    <strong style="font-size:var(--text-base);">' + C.esc(role.role_name) + "</strong>" +
                            '    <button type="button" class="btn btn-primary btn-sm" data-save-role-perms="' + role.id + '">Save Permissions</button>' +
                            "  </div>" +
                            '  <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 12px;">' +
                            allPerms.filter(function (p) { return p.permission_key !== "staff.manage"; }).map(function (p) {
                                const checked = role.permissions.indexOf(p.permission_key) >= 0 ? " checked" : "";
                                return (
                                    '<label style="display:flex;align-items:center;gap:6px;font-size:var(--text-xs);color:var(--text-secondary);cursor:pointer;">' +
                                    '  <input type="checkbox" data-role-perm="' + role.id + '" value="' + C.esc(p.permission_key) + '"' + checked + " />" +
                                    '  <span class="mono">' + C.esc(p.permission_key) + "</span>" +
                                    "</label>"
                                );
                            }).join("") +
                            "  </div>" +
                            "</div>"
                        );
                    }).join("") +
                    "  </div>" +
                    "</section>" +
                    "</div>";

                container.querySelector("#btn-add-staff").addEventListener("click", function () {
                    C.openModal({
                        title: "Create Staff Account",
                        bodyHtml:
                            '<div class="form-grid">' +
                            '  <div class="form-field"><label class="form-label" for="st-name">Full Name <span class="required-mark">*</span></label><input class="form-control" id="st-name" placeholder="Riya Das" /><span class="field-error" id="err-st-name"></span></div>' +
                            '  <div class="form-field"><label class="form-label" for="st-user">Username <span class="required-mark">*</span></label><input class="form-control" id="st-user" placeholder="riya.inv" /><span class="field-error" id="err-st-user"></span></div>' +
                            '  <div class="form-field"><label class="form-label" for="st-role">Staff Role <span class="required-mark">*</span></label><select class="form-control" id="st-role">' +
                            roleOptions.map(function (r) { return '<option value="' + C.esc(r) + '">' + C.esc(r) + "</option>"; }).join("") +
                            "  </select><span class=\"field-error\"></span></div>" +
                            '  <div class="form-field"><label class="form-label" for="st-pass">Password <span class="required-mark">*</span></label><input class="form-control" id="st-pass" type="password" placeholder="Min 8 characters" /><span class="field-error" id="err-st-pass"></span></div>' +
                            "</div>",
                        footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-primary" id="st-save">Create Staff Account</button>',
                        onMount: function (b, f, close) {
                            f.querySelector("#st-save").addEventListener("click", function () {
                                const fullName = b.querySelector("#st-name").value.trim();
                                const username = b.querySelector("#st-user").value.trim();
                                const roleName = b.querySelector("#st-role").value;
                                const password = b.querySelector("#st-pass").value;

                                b.querySelector("#err-st-name").textContent = fullName ? "" : "Full name is required.";
                                b.querySelector("#err-st-user").textContent = username ? "" : "Username is required.";
                                b.querySelector("#err-st-pass").textContent = password.length >= 8 ? "" : "Use at least 8 characters.";
                                if (!(fullName && username && password.length >= 8)) return;

                                ctx.createStaffUser(
                                    { full_name: fullName, username: username, role_name: roleName, password: password },
                                    function (createRes) {
                                        if (createRes.success) {
                                            close();
                                            C.showToast("Staff Created", username + " (" + roleName + ") saved to SQLite.", "success");
                                            loadAndRender();
                                        } else {
                                            b.querySelector("#err-st-user").textContent = createRes.error || "Unable to create staff.";
                                        }
                                    }
                                );
                            });
                        },
                    });
                });

                container.querySelectorAll("[data-toggle-user]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const uid = Number(btn.getAttribute("data-toggle-user"));
                        const nextActive = btn.getAttribute("data-next-active") === "true";
                        ctx.setUserActive(uid, nextActive, function (toggleRes) {
                            if (toggleRes.success) {
                                C.showToast("Account Updated", "User active status saved.", "success");
                                loadAndRender();
                            } else {
                                C.showToast("Action Blocked", toggleRes.error || "Unable to update user.", "error");
                            }
                        });
                    });
                });

                container.querySelectorAll("[data-save-role-perms]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const rid = Number(btn.getAttribute("data-save-role-perms"));
                        const keys = [];
                        container.querySelectorAll('[data-role-perm="' + rid + '"]:checked').forEach(function (cb) {
                            keys.push(cb.value);
                        });
                        ctx.updateRolePermissions(rid, keys, function (permRes) {
                            if (permRes.success) {
                                C.showToast("Permissions Saved", "Updated permissions for " + permRes.data.role_name + ".", "success");
                            } else {
                                C.showToast("Save Failed", permRes.error || "Unable to save permissions.", "error");
                            }
                        });
                    });
                });
            });
        }

        loadAndRender();
    }

    function renderReports(container) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        const totalStockUnits = D.products.reduce(function (s, p) { return s + p.stock; }, 0);
        const totalValue = D.products.reduce(function (s, p) { return s + p.stock * p.price; }, 0);
        container.innerHTML =
            C.previewNotice("Reports & PDF Export UI preview. ReportLab PDF export and Audit Log queries connect in Phase 7.") +
            '<div class="kpi-grid">' +
            C.kpiCard({ label: "Total Units On Hand", value: totalStockUnits, meta: "Across 9 sample SKUs", icon: "warehouse" }) +
            C.kpiCard({ label: "Inventory Value", value: C.formatCurrency(totalValue), meta: "Sample catalog valuation", icon: "chart" }) +
            C.kpiCard({ label: "Sample Orders", value: D.orders.length, meta: "Pending, Approved, Rejected, Completed", icon: "orders" }) +
            "</div>" +
            '<section class="glass-panel card"><div class="card-header"><div><h2 class="card-title">Supported Report Exports</h2><p class="card-subtitle">Offline ReportLab PDF generation (Phase 7)</p></div><button type="button" class="btn btn-primary" id="btn-pdf-preview">Preview PDF Export Notice</button></div>' +
            '<p style="margin:0;color:var(--text-secondary);">Available report scopes: Inventory Valuation &amp; Low-Stock Report, Order Approval Summary, and Shipment Status History.</p></section>';
        container.querySelector("#btn-pdf-preview").addEventListener("click", function () {
            C.showToast("Phase 7 Feature", "ReportLab PDF generation will be wired in Phase 7.", "info");
        });
    }

    function renderSettings(container, ctx) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;

        function draw(shippingChargeVal) {
            container.innerHTML =
                (ctx.isAuthenticated ? "" : C.previewNotice("Theme selection persists immediately across restarts via Python. Shipping charge, threshold, and backup actions wire in Phases 5-7.")) +
                '<div class="two-col-grid">' +
                '  <section class="glass-panel card">' +
                '    <div class="card-header"><div><h2 class="card-title">Appearance &amp; Theme</h2><p class="card-subtitle">Persisted locally in Python preferences</p></div></div>' +
                '    <div style="display:flex;gap:10px;flex-wrap:wrap;">' +
                '      <button type="button" class="btn ' + (ctx.theme === "light" ? "btn-primary" : "btn-secondary") + '" data-set-theme="light">' + global.ISMSIcons.get("sun") + "<span>Light Theme</span></button>" +
                '      <button type="button" class="btn ' + (ctx.theme === "dark" ? "btn-primary" : "btn-secondary") + '" data-set-theme="dark">' + global.ISMSIcons.get("moon") + "<span>Dark Theme</span></button>" +
                "    </div>" +
                "  </section>" +
                '  <section class="glass-panel card">' +
                '    <div class="card-header"><div><h2 class="card-title">Order &amp; Stock Defaults</h2><p class="card-subtitle">Configurable flat shipping charge (persists in SQLite)</p></div></div>' +
                '    <div class="form-grid">' +
                '      <div class="form-field"><label class="form-label" for="set-ship">Default Flat Shipping Charge (₹)</label><input class="form-control" id="set-ship" type="number" step="0.01" min="0" value="' + Number(shippingChargeVal).toFixed(2) + '" /></div>' +
                '      <div class="form-field"><label class="form-label" for="set-thresh">Default Low-Stock Threshold</label><input class="form-control" id="set-thresh" type="number" min="0" value="' + D.defaultLowStockThreshold + '" readonly /></div>' +
                "    </div>" +
                '    <div style="margin-top:14px;"><button type="button" class="btn btn-primary" id="btn-save-settings">' + (ctx.isAuthenticated ? "Save Shipping Charge" : "Validate Settings Preview") + "</button></div>" +
                "  </section>" +
                "</div>";

            container.querySelectorAll("[data-set-theme]").forEach(function (b) {
                b.addEventListener("click", function () {
                    ctx.setTheme(b.getAttribute("data-set-theme"));
                });
            });
            container.querySelector("#btn-save-settings").addEventListener("click", function () {
                if (!ctx.isAuthenticated) {
                    C.showToast("Settings Validated", "App settings persist in SQLite app_settings when authenticated.", "info");
                    return;
                }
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
        }

        if (ctx.isAuthenticated && ctx.getShippingChargeSetting) {
            ctx.getShippingChargeSetting(function (res) {
                draw(res.success ? res.data : 0.0);
            });
        } else {
            draw(D.defaultShippingCharge);
        }
    }

    global.ISMSScreensAdmin = { render: renderAdminOrStaffScreen };
})(window);
