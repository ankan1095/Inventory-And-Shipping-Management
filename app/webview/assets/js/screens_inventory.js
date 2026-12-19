(function (global) {
    "use strict";

    function renderLiveDashboard(container, ctx) {
        const C = global.ISMSComponents;
        const canSeeInventory = ctx.hasPermission("inventory.view");
        const canSeeProducts = ctx.hasPermission("products.view");
        const canSeeOrders = ctx.hasPermission("orders.view");
        const canSeeShipping = ctx.hasPermission("shipping.view");

        if (!canSeeInventory) {
            if (canSeeShipping || canSeeOrders) {
                container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading live shipping &amp; order metrics...</div></div></section>';
                const renderNonInv = function (ordData, shipData) {
                    const kpis = [];
                    if (ordData) {
                        kpis.push(C.kpiCard({ label: "Pending Orders", value: ordData.pending_orders, meta: "Awaiting Admin review", icon: "orders" }));
                        kpis.push(C.kpiCard({ label: "Approved Orders", value: ordData.approved_orders, meta: ordData.total_orders + " total order(s)", icon: "check" }));
                    }
                    if (shipData) {
                        kpis.push(C.kpiCard({ label: "Shipments In Progress", value: shipData.in_progress, meta: shipData.pending_dispatch + " pending dispatch", icon: "truck" }));
                        kpis.push(C.kpiCard({ label: "Delivered Shipments", value: shipData.delivered, meta: shipData.total_shipments + " total shipment(s)", icon: "mapPin" }));
                    }
                    container.innerHTML =
                        '<div class="kpi-grid">' + kpis.join("") + "</div>" +
                        (canSeeShipping
                            ? '<section class="glass-panel card"><div class="card-header"><div><h2 class="card-title">Shipping Operations</h2><p class="card-subtitle">Manage dispatch queue and status timelines</p></div><button type="button" class="btn btn-primary btn-sm" id="dash-open-ship">Open Shipping Queue</button></div></section>'
                            : "");
                    const shipBtn = container.querySelector("#dash-open-ship");
                    if (shipBtn) shipBtn.addEventListener("click", function () { ctx.navigate("shipping"); });
                };

                if (canSeeOrders && canSeeShipping) {
                    ctx.getOrderSummary(function (oRes) {
                        ctx.getShippingSummary(function (sRes) {
                            renderNonInv(oRes.success ? oRes.data : null, sRes.success ? sRes.data : null);
                        });
                    });
                } else if (canSeeOrders) {
                    ctx.getOrderSummary(function (oRes) {
                        renderNonInv(oRes.success ? oRes.data : null, null);
                    });
                } else {
                    ctx.getShippingSummary(function (sRes) {
                        renderNonInv(null, sRes.success ? sRes.data : null);
                    });
                }
                return;
            }
            container.innerHTML =
                '<div class="notice-banner notice-info"><span><strong>Authenticated Workspace:</strong> Showing modules permitted for ' +
                C.esc(ctx.profile.label) +
                ".</span></div>";
            return;
        }

        container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading live metrics from SQLite...</div></div></section>';

        ctx.getInventorySummary(function (res) {
            if (!res.success) {
                container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(res.error || "Unable to load dashboard summary.") + "</span></div>";
                return;
            }
            const s = res.data;
            function renderWithOrdersAndShipping(orderSummary, shipSummary) {
                const kpis = [
                    C.kpiCard({ label: "Active Products", value: s.active_products, meta: s.total_products + " total SKUs in database", icon: "box" }),
                    C.kpiCard({ label: "Low / Out of Stock", value: s.low_or_out_count, meta: s.out_of_stock_count + " out of stock • " + s.low_stock_only_count + " low", icon: "alert" }),
                    C.kpiCard({ label: "Total Units On Hand", value: s.total_units, meta: "Active inventory units", icon: "warehouse" }),
                    C.kpiCard({ label: "Selling Valuation", value: C.formatCurrency(s.total_selling_value), meta: "Cost value: " + C.formatCurrency(s.total_cost_value), icon: "chart" }),
                ];
                if (orderSummary) {
                    kpis.push(C.kpiCard({ label: "Pending Orders", value: orderSummary.pending_orders, meta: "Awaiting Admin review", icon: "orders" }));
                    kpis.push(C.kpiCard({ label: "Approved Orders", value: orderSummary.approved_orders, meta: orderSummary.total_orders + " total orders", icon: "check" }));
                }
                if (shipSummary) {
                    kpis.push(C.kpiCard({ label: "Shipments In Progress", value: shipSummary.in_progress, meta: shipSummary.pending_dispatch + " pending dispatch", icon: "truck" }));
                    kpis.push(C.kpiCard({ label: "Delivered Shipments", value: shipSummary.delivered, meta: shipSummary.total_shipments + " total shipments", icon: "mapPin" }));
                }

                const lowRows = s.low_stock_products || [];
                const bars = [
                    { label: "Healthy Stock SKUs", value: s.healthy_stock_count, color: "var(--success-text)" },
                    { label: "Low-Stock SKUs", value: s.low_stock_only_count, color: "var(--warning-text)" },
                    { label: "Out-of-Stock SKUs", value: s.out_of_stock_count, color: "var(--error-text)" },
                ];
                if (orderSummary) {
                    bars.push({ label: "Pending Approval Orders", value: orderSummary.pending_orders, color: "var(--warning-text)" });
                    bars.push({ label: "Approved Orders", value: orderSummary.approved_orders, color: "var(--accent-primary)" });
                }

                container.innerHTML =
                    '<div class="kpi-grid">' + kpis.join("") + "</div>" +
                    '<div class="split-grid">' +
                    '  <section class="glass-panel card">' +
                    '    <div class="card-header">' +
                    '      <div><h2 class="card-title">Low-Stock &amp; Out-of-Stock Alerts</h2><p class="card-subtitle">Live SQLite stock vs threshold check</p></div>' +
                    (canSeeProducts ? '<button type="button" class="btn btn-secondary btn-sm" id="dash-open-inv">Open Inventory</button>' : "") +
                    "    </div>" +
                    (lowRows.length
                        ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>SKU</th><th>Product</th><th>Stock</th><th>Threshold</th><th>Status</th></tr></thead><tbody>' +
                          lowRows.slice(0, 8).map(function (p) {
                              return "<tr><td class=\"mono\">" + C.esc(p.sku) + "</td><td><strong>" + C.esc(p.product_name) + "</strong></td><td>" + C.esc(p.stock_quantity) + "</td><td>" + C.esc(p.low_stock_threshold) + "</td><td>" + C.statusBadge(p.stock_status) + "</td></tr>";
                          }).join("") +
                          "</tbody></table></div>"
                        : C.emptyState("All Active Stock Healthy", "No active products are at or below their low-stock threshold.", "check")) +
                    "  </section>" +
                    '  <section class="glass-panel card">' +
                    '    <div class="card-header"><div><h2 class="card-title">Operational Breakdown</h2><p class="card-subtitle">Live SQLite proportions</p></div></div>' +
                    C.barChartSvg(bars) +
                    "  </section>" +
                    "</div>";

                const openInv = container.querySelector("#dash-open-inv");
                if (openInv) {
                    openInv.addEventListener("click", function () { ctx.navigate("inventory"); });
                }
            }

            if (canSeeOrders && canSeeShipping) {
                ctx.getOrderSummary(function (ordRes) {
                    ctx.getShippingSummary(function (shipRes) {
                        renderWithOrdersAndShipping(
                            ordRes.success ? ordRes.data : null,
                            shipRes.success ? shipRes.data : null
                        );
                    });
                });
            } else if (canSeeOrders) {
                ctx.getOrderSummary(function (ordRes) {
                    renderWithOrdersAndShipping(ordRes.success ? ordRes.data : null, null);
                });
            } else {
                renderWithOrdersAndShipping(null, null);
            }
        });
    }

    function renderLiveCategories(container, ctx) {
        const C = global.ISMSComponents;
        const canManage = ctx.hasPermission("categories.manage");
        let search = "";

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading categories...</div></div></section>';
            ctx.listCategories(true, search, function (res) {
                if (!res.success) {
                    container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(res.error || "Unable to load categories.") + "</span></div>";
                    return;
                }
                draw(res.data || []);
            });
        }

        function draw(rows) {
            container.innerHTML =
                '<section class="glass-panel card">' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                '      <div class="search-box">' + global.ISMSIcons.get("search") + '<input class="form-control" id="cat-search" placeholder="Search categories..." value="' + C.esc(search) + '" /></div>' +
                '      <button type="button" class="btn btn-secondary btn-sm" id="cat-search-btn">Search</button>' +
                "    </div>" +
                (canManage
                    ? '<button type="button" class="btn btn-primary" id="btn-add-cat">' + global.ISMSIcons.get("plus") + "<span>Add Category</span></button>"
                    : "") +
                "  </div>" +
                (rows.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Category Name</th><th>Description</th><th>Products</th><th>Status</th>' + (canManage ? "<th>Actions</th>" : "") + "</tr></thead><tbody>" +
                      rows.map(function (c) {
                          return (
                              "<tr>" +
                              "<td><strong>" + C.esc(c.category_name) + "</strong></td>" +
                              "<td>" + C.esc(c.description || "-") + "</td>" +
                              "<td>" + C.esc(c.product_count) + "</td>" +
                              "<td>" + C.statusBadge(c.is_active ? "Active" : "Inactive") + "</td>" +
                              (canManage
                                  ? '<td><div style="display:flex;gap:6px;">' +
                                    '  <button type="button" class="btn btn-secondary btn-sm" data-edit-cat="' + c.id + '">Edit</button>' +
                                    '  <button type="button" class="btn ' + (c.is_active ? "btn-danger-soft" : "btn-secondary") + ' btn-sm" data-toggle-cat="' + c.id + '" data-next="' + (!c.is_active) + '">' + (c.is_active ? "Deactivate" : "Activate") + "</button>" +
                                    "</div></td>"
                                  : "") +
                              "</tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Categories Found", "Create a product category to organize inventory.", "tag")) +
                '  <div class="table-footer"><span>Total: ' + rows.length + ' category record(s)</span><span class="badge badge-success"><span class="badge-dot"></span>Live SQLite</span></div>' +
                "</section>";

            const searchInput = container.querySelector("#cat-search");
            searchInput.addEventListener("keydown", function (e) {
                if (e.key === "Enter") { search = searchInput.value.trim(); load(); }
            });
            container.querySelector("#cat-search-btn").addEventListener("click", function () {
                search = searchInput.value.trim();
                load();
            });

            if (canManage) {
                container.querySelector("#btn-add-cat").addEventListener("click", function () { openCategoryModal(null); });
                container.querySelectorAll("[data-edit-cat]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const cat = rows.find(function (r) { return r.id === Number(btn.getAttribute("data-edit-cat")); });
                        if (cat) openCategoryModal(cat);
                    });
                });
                container.querySelectorAll("[data-toggle-cat]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const id = Number(btn.getAttribute("data-toggle-cat"));
                        const nextActive = btn.getAttribute("data-next") === "true";
                        const cat = rows.find(function (r) { return r.id === id; });
                        C.confirmDialog(
                            (nextActive ? "Activate" : "Deactivate") + " Category",
                            (nextActive ? "Activate" : "Deactivate") + " category '" + (cat ? cat.category_name : "") + "'?",
                            nextActive ? "Activate" : "Deactivate",
                            function () {
                                ctx.setCategoryActive(id, nextActive, function (res) {
                                    if (res.success) {
                                        C.showToast("Category Updated", "Category status saved.", "success");
                                        load();
                                    } else {
                                        C.showToast("Error", res.error || "Unable to update category.", "error");
                                    }
                                });
                            }
                        );
                    });
                });
            }
        }

        function openCategoryModal(cat) {
            C.openModal({
                title: cat ? "Edit Category" : "Add Category",
                bodyHtml:
                    '<div class="form-grid">' +
                    '  <div class="form-field full-span"><label class="form-label" for="cm-name">Category Name <span class="required-mark">*</span></label><input class="form-control" id="cm-name" value="' + C.esc(cat ? cat.category_name : "") + '" placeholder="e.g. Shipping Cartons" /><span class="field-error" id="err-cm-name"></span></div>' +
                    '  <div class="form-field full-span"><label class="form-label" for="cm-desc">Description</label><textarea class="form-control" id="cm-desc" placeholder="Optional category details...">' + C.esc(cat ? cat.description : "") + '</textarea><span class="field-error" id="err-cm-desc"></span></div>' +
                    "</div>",
                footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-primary" id="cm-save">Save Category</button>',
                onMount: function (b, f, close) {
                    const saveBtn = f.querySelector("#cm-save");
                    saveBtn.addEventListener("click", function () {
                        const name = b.querySelector("#cm-name").value.trim();
                        const desc = b.querySelector("#cm-desc").value.trim();
                        b.querySelector("#err-cm-name").textContent = name.length >= 2 ? "" : "Category name (min 2 chars) is required.";
                        if (name.length < 2) return;

                        saveBtn.disabled = true;
                        ctx.saveCategory(
                            {
                                id: cat ? cat.id : null,
                                category_name: name,
                                description: desc,
                                is_active: cat ? cat.is_active : true,
                            },
                            function (res) {
                                saveBtn.disabled = false;
                                if (res.success) {
                                    close();
                                    C.showToast("Category Saved", res.data.category_name + " persisted to SQLite.", "success");
                                    load();
                                } else {
                                    b.querySelector("#err-cm-name").textContent = res.error || "Unable to save category.";
                                }
                            }
                        );
                    });
                },
            });
        }

        load();
    }

    function renderLiveSuppliers(container, ctx) {
        const C = global.ISMSComponents;
        const canManage = ctx.hasPermission("suppliers.manage");
        let search = "";

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading suppliers...</div></div></section>';
            ctx.listSuppliers(true, search, function (res) {
                if (!res.success) {
                    container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(res.error || "Unable to load suppliers.") + "</span></div>";
                    return;
                }
                draw(res.data || []);
            });
        }

        function draw(rows) {
            container.innerHTML =
                '<section class="glass-panel card">' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                '      <div class="search-box">' + global.ISMSIcons.get("search") + '<input class="form-control" id="sup-search" placeholder="Search suppliers..." value="' + C.esc(search) + '" /></div>' +
                '      <button type="button" class="btn btn-secondary btn-sm" id="sup-search-btn">Search</button>' +
                "    </div>" +
                (canManage
                    ? '<button type="button" class="btn btn-primary" id="btn-add-sup">' + global.ISMSIcons.get("plus") + "<span>Add Supplier</span></button>"
                    : "") +
                "  </div>" +
                (rows.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Supplier Name</th><th>Contact Person</th><th>Phone</th><th>Email</th><th>Products</th><th>Status</th>' + (canManage ? "<th>Actions</th>" : "") + "</tr></thead><tbody>" +
                      rows.map(function (s) {
                          return (
                              "<tr>" +
                              "<td><strong>" + C.esc(s.supplier_name) + '</strong><div style="font-size:var(--text-xs);color:var(--text-muted);">' + C.esc(s.address || "") + "</div></td>" +
                              "<td>" + C.esc(s.contact_person || "-") + "</td>" +
                              "<td>" + C.esc(s.phone || "-") + "</td>" +
                              "<td>" + C.esc(s.email || "-") + "</td>" +
                              "<td>" + C.esc(s.product_count) + "</td>" +
                              "<td>" + C.statusBadge(s.is_active ? "Active" : "Inactive") + "</td>" +
                              (canManage
                                  ? '<td><div style="display:flex;gap:6px;">' +
                                    '  <button type="button" class="btn btn-secondary btn-sm" data-edit-sup="' + s.id + '">Edit</button>' +
                                    '  <button type="button" class="btn ' + (s.is_active ? "btn-danger-soft" : "btn-secondary") + ' btn-sm" data-toggle-sup="' + s.id + '" data-next="' + (!s.is_active) + '">' + (s.is_active ? "Deactivate" : "Activate") + "</button>" +
                                    "</div></td>"
                                  : "") +
                              "</tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Suppliers Found", "Add a supplier record to link vendors to products.", "supplier")) +
                '  <div class="table-footer"><span>Total: ' + rows.length + ' supplier(s)</span><span class="badge badge-success"><span class="badge-dot"></span>Live SQLite</span></div>' +
                "</section>";

            const searchInput = container.querySelector("#sup-search");
            searchInput.addEventListener("keydown", function (e) {
                if (e.key === "Enter") { search = searchInput.value.trim(); load(); }
            });
            container.querySelector("#sup-search-btn").addEventListener("click", function () {
                search = searchInput.value.trim();
                load();
            });

            if (canManage) {
                container.querySelector("#btn-add-sup").addEventListener("click", function () { openSupplierModal(null); });
                container.querySelectorAll("[data-edit-sup]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const sup = rows.find(function (r) { return r.id === Number(btn.getAttribute("data-edit-sup")); });
                        if (sup) openSupplierModal(sup);
                    });
                });
                container.querySelectorAll("[data-toggle-sup]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const id = Number(btn.getAttribute("data-toggle-sup"));
                        const nextActive = btn.getAttribute("data-next") === "true";
                        const sup = rows.find(function (r) { return r.id === id; });
                        C.confirmDialog(
                            (nextActive ? "Activate" : "Deactivate") + " Supplier",
                            (nextActive ? "Activate" : "Deactivate") + " supplier '" + (sup ? sup.supplier_name : "") + "'?",
                            nextActive ? "Activate" : "Deactivate",
                            function () {
                                ctx.setSupplierActive(id, nextActive, function (res) {
                                    if (res.success) {
                                        C.showToast("Supplier Updated", "Supplier status saved.", "success");
                                        load();
                                    } else {
                                        C.showToast("Error", res.error || "Unable to update supplier.", "error");
                                    }
                                });
                            }
                        );
                    });
                });
            }
        }

        function openSupplierModal(sup) {
            C.openModal({
                title: sup ? "Edit Supplier" : "Add Supplier",
                bodyHtml:
                    '<div class="form-grid">' +
                    '  <div class="form-field full-span"><label class="form-label" for="sm-name">Supplier Name <span class="required-mark">*</span></label><input class="form-control" id="sm-name" value="' + C.esc(sup ? sup.supplier_name : "") + '" placeholder="Bengal PackWorks Pvt Ltd" /><span class="field-error" id="err-sm-name"></span></div>' +
                    '  <div class="form-field"><label class="form-label" for="sm-contact">Contact Person</label><input class="form-control" id="sm-contact" value="' + C.esc(sup ? sup.contact_person : "") + '" placeholder="Contact name" /><span class="field-error"></span></div>' +
                    '  <div class="form-field"><label class="form-label" for="sm-phone">Phone</label><input class="form-control" id="sm-phone" value="' + C.esc(sup ? sup.phone : "") + '" placeholder="+91 98300 00000" /><span class="field-error" id="err-sm-phone"></span></div>' +
                    '  <div class="form-field full-span"><label class="form-label" for="sm-email">Email</label><input class="form-control" id="sm-email" type="email" value="' + C.esc(sup ? sup.email : "") + '" placeholder="vendor@example.com" /><span class="field-error" id="err-sm-email"></span></div>' +
                    '  <div class="form-field full-span"><label class="form-label" for="sm-addr">Address</label><textarea class="form-control" id="sm-addr">' + C.esc(sup ? sup.address : "") + "</textarea></div>" +
                    "</div>",
                footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-primary" id="sm-save">Save Supplier</button>',
                onMount: function (b, f, close) {
                    const saveBtn = f.querySelector("#sm-save");
                    saveBtn.addEventListener("click", function () {
                        const name = b.querySelector("#sm-name").value.trim();
                        const contact = b.querySelector("#sm-contact").value.trim();
                        const phone = b.querySelector("#sm-phone").value.trim();
                        const email = b.querySelector("#sm-email").value.trim();
                        const addr = b.querySelector("#sm-addr").value.trim();
                        b.querySelector("#err-sm-name").textContent = name.length >= 2 ? "" : "Supplier name is required.";
                        b.querySelector("#err-sm-phone").textContent = "";
                        b.querySelector("#err-sm-email").textContent = "";
                        if (name.length < 2) return;

                        saveBtn.disabled = true;
                        ctx.saveSupplier(
                            {
                                id: sup ? sup.id : null,
                                supplier_name: name,
                                contact_person: contact,
                                phone: phone,
                                email: email,
                                address: addr,
                                is_active: sup ? sup.is_active : true,
                            },
                            function (res) {
                                saveBtn.disabled = false;
                                if (res.success) {
                                    close();
                                    C.showToast("Supplier Saved", res.data.supplier_name + " persisted to SQLite.", "success");
                                    load();
                                } else {
                                    b.querySelector("#err-sm-name").textContent = res.error || "Unable to save supplier.";
                                }
                            }
                        );
                    });
                },
            });
        }

        load();
    }

    function renderLiveProducts(container, ctx) {
        const C = global.ISMSComponents;
        const canManage = ctx.hasPermission("products.manage");
        const filters = {
            search: "",
            category_id: "all",
            supplier_id: "all",
            stock_status: "all",
            active_filter: "all",
            sort_by: "name",
        };
        let categories = [];
        let suppliers = [];

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading products catalog from SQLite...</div></div></section>';
            ctx.listCategories(true, "", function (catRes) {
                categories = catRes.success ? (catRes.data || []) : [];
                ctx.listSuppliers(true, "", function (supRes) {
                    suppliers = supRes.success ? (supRes.data || []) : [];
                    ctx.listProducts(filters, function (prodRes) {
                        if (!prodRes.success) {
                            container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(prodRes.error || "Unable to load products.") + "</span></div>";
                            return;
                        }
                        draw(prodRes.data || []);
                    });
                });
            });
        }

        function draw(rows) {
            container.innerHTML =
                '<section class="glass-panel card">' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                '      <div class="search-box">' + global.ISMSIcons.get("search") + '<input class="form-control" id="prod-search" placeholder="Search SKU or product name..." value="' + C.esc(filters.search) + '" /></div>' +
                '      <select class="form-control" id="prod-cat" style="width:auto;">' +
                '        <option value="all">All Categories</option>' +
                categories.map(function (c) {
                    return '<option value="' + c.id + '"' + (String(filters.category_id) === String(c.id) ? " selected" : "") + ">" + C.esc(c.category_name) + "</option>";
                }).join("") +
                "      </select>" +
                '      <select class="form-control" id="prod-sup" style="width:auto;">' +
                '        <option value="all">All Suppliers</option>' +
                suppliers.map(function (s) {
                    return '<option value="' + s.id + '"' + (String(filters.supplier_id) === String(s.id) ? " selected" : "") + ">" + C.esc(s.supplier_name) + "</option>";
                }).join("") +
                "      </select>" +
                '      <select class="form-control" id="prod-stock-filter" style="width:auto;">' +
                '        <option value="all"' + (filters.stock_status === "all" ? " selected" : "") + ">All Stock Levels</option>" +
                '        <option value="in_stock"' + (filters.stock_status === "in_stock" ? " selected" : "") + ">In Stock</option>" +
                '        <option value="low_stock"' + (filters.stock_status === "low_stock" ? " selected" : "") + ">Low Stock</option>" +
                '        <option value="out_of_stock"' + (filters.stock_status === "out_of_stock" ? " selected" : "") + ">Out of Stock</option>" +
                "      </select>" +
                '      <select class="form-control" id="prod-active-filter" style="width:auto;">' +
                '        <option value="all"' + (filters.active_filter === "all" ? " selected" : "") + ">All Status</option>" +
                '        <option value="active"' + (filters.active_filter === "active" ? " selected" : "") + ">Active Only</option>" +
                '        <option value="inactive"' + (filters.active_filter === "inactive" ? " selected" : "") + ">Inactive Only</option>" +
                "      </select>" +
                '      <select class="form-control" id="prod-sort" style="width:auto;">' +
                '        <option value="name"' + (filters.sort_by === "name" ? " selected" : "") + ">Sort: Name</option>" +
                '        <option value="sku"' + (filters.sort_by === "sku" ? " selected" : "") + ">Sort: SKU</option>" +
                '        <option value="selling_price"' + (filters.sort_by === "selling_price" ? " selected" : "") + ">Sort: Selling Price</option>" +
                '        <option value="stock_quantity"' + (filters.sort_by === "stock_quantity" ? " selected" : "") + ">Sort: Stock Qty</option>" +
                "      </select>" +
                '      <button type="button" class="btn btn-secondary btn-sm" id="prod-apply-search">Apply</button>' +
                "    </div>" +
                (canManage
                    ? '<button type="button" class="btn btn-primary" id="btn-add-product">' + global.ISMSIcons.get("plus") + "<span>Add Product</span></button>"
                    : "") +
                "  </div>" +
                (rows.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>SKU</th><th>Product</th><th>Category</th><th>Supplier</th><th>Purchase</th><th>Selling</th><th>Stock</th><th>Status</th>' + (canManage ? "<th>Actions</th>" : "") + "</tr></thead><tbody>" +
                      rows.map(function (p) {
                          return (
                              "<tr>" +
                              '<td class="mono"><strong>' + C.esc(p.sku) + "</strong></td>" +
                              "<td><strong>" + C.esc(p.product_name) + '</strong><div style="font-size:var(--text-xs);color:var(--text-muted);">Threshold: ' + C.esc(p.low_stock_threshold) + "</div></td>" +
                              "<td>" + C.esc(p.category_name) + "</td>" +
                              "<td>" + C.esc(p.supplier_name || "-") + "</td>" +
                              "<td>" + C.formatCurrency(p.purchase_price) + "</td>" +
                              "<td><strong>" + C.formatCurrency(p.selling_price) + "</strong></td>" +
                              "<td><strong>" + C.esc(p.stock_quantity) + "</strong>&nbsp;" + C.statusBadge(p.stock_status) + "</td>" +
                              "<td>" + C.statusBadge(p.is_active ? "Active" : "Inactive") + "</td>" +
                              (canManage
                                  ? '<td><div style="display:flex;gap:6px;">' +
                                    '  <button type="button" class="btn btn-secondary btn-sm" data-edit-prod="' + p.id + '">Edit</button>' +
                                    '  <button type="button" class="btn ' + (p.is_active ? "btn-danger-soft" : "btn-secondary") + ' btn-sm" data-toggle-prod="' + p.id + '" data-next="' + (!p.is_active) + '">' + (p.is_active ? "Deactivate" : "Activate") + "</button>" +
                                    "</div></td>"
                                  : "") +
                              "</tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Products Match Filters", "Add a product or adjust your search and filter selections.", "box")) +
                '  <div class="table-footer"><span>Showing ' + rows.length + ' product(s)</span><span class="badge badge-success"><span class="badge-dot"></span>Live SQLite</span></div>' +
                "</section>";

            const searchEl = container.querySelector("#prod-search");
            searchEl.addEventListener("keydown", function (e) {
                if (e.key === "Enter") { filters.search = searchEl.value.trim(); load(); }
            });
            container.querySelector("#prod-apply-search").addEventListener("click", function () {
                filters.search = searchEl.value.trim();
                load();
            });
            container.querySelector("#prod-cat").addEventListener("change", function (e) { filters.category_id = e.target.value; load(); });
            container.querySelector("#prod-sup").addEventListener("change", function (e) { filters.supplier_id = e.target.value; load(); });
            container.querySelector("#prod-stock-filter").addEventListener("change", function (e) { filters.stock_status = e.target.value; load(); });
            container.querySelector("#prod-active-filter").addEventListener("change", function (e) { filters.active_filter = e.target.value; load(); });
            container.querySelector("#prod-sort").addEventListener("change", function (e) { filters.sort_by = e.target.value; load(); });

            if (canManage) {
                container.querySelector("#btn-add-product").addEventListener("click", function () { openProductModal(null); });
                container.querySelectorAll("[data-edit-prod]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const prod = rows.find(function (r) { return r.id === Number(btn.getAttribute("data-edit-prod")); });
                        if (prod) openProductModal(prod);
                    });
                });
                container.querySelectorAll("[data-toggle-prod]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const id = Number(btn.getAttribute("data-toggle-prod"));
                        const nextActive = btn.getAttribute("data-next") === "true";
                        const prod = rows.find(function (r) { return r.id === id; });
                        C.confirmDialog(
                            (nextActive ? "Activate" : "Deactivate") + " Product",
                            (nextActive ? "Reactivate " : "Deactivate ") + "'" + (prod ? prod.product_name : "") + "'? Deactivated products cannot be newly ordered.",
                            nextActive ? "Activate" : "Deactivate",
                            function () {
                                ctx.setProductActive(id, nextActive, function (res) {
                                    if (res.success) {
                                        C.showToast("Product Updated", "Product active status saved.", "success");
                                        load();
                                    } else {
                                        C.showToast("Error", res.error || "Unable to update product.", "error");
                                    }
                                });
                            }
                        );
                    });
                });
            }
        }

        function openProductModal(prod) {
            const activeCategories = categories.filter(function (c) { return c.is_active || (prod && prod.category_id === c.id); });
            const activeSuppliers = suppliers.filter(function (s) { return s.is_active || (prod && prod.supplier_id === s.id); });

            if (!activeCategories.length) {
                C.showToast("Category Required", "Create at least one active category before adding a product.", "warning");
                return;
            }

            C.openModal({
                title: prod ? "Edit Product — " + prod.sku : "Add New Product",
                large: true,
                bodyHtml:
                    '<div class="notice-banner notice-error" id="pm-global-err" style="display:none;"><span></span></div>' +
                    '<div class="form-grid">' +
                    '  <div class="form-field"><label class="form-label" for="pm-sku">SKU <span class="required-mark">*</span></label><input class="form-control" id="pm-sku" value="' + C.esc(prod ? prod.sku : "") + '" placeholder="BOX-COR-M12" /><span class="field-error" id="err-pm-sku"></span></div>' +
                    '  <div class="form-field"><label class="form-label" for="pm-name">Product Name <span class="required-mark">*</span></label><input class="form-control" id="pm-name" value="' + C.esc(prod ? prod.product_name : "") + '" placeholder="Heavy-Duty Carton" /><span class="field-error" id="err-pm-name"></span></div>' +
                    '  <div class="form-field"><label class="form-label" for="pm-cat">Category <span class="required-mark">*</span></label><select class="form-control" id="pm-cat">' +
                    activeCategories.map(function (c) {
                        return '<option value="' + c.id + '"' + (prod && prod.category_id === c.id ? " selected" : "") + ">" + C.esc(c.category_name) + "</option>";
                    }).join("") +
                    '  </select><span class="field-error" id="err-pm-cat"></span></div>' +
                    '  <div class="form-field"><label class="form-label" for="pm-sup">Supplier</label><select class="form-control" id="pm-sup"><option value="">No Supplier Linked</option>' +
                    activeSuppliers.map(function (s) {
                        return '<option value="' + s.id + '"' + (prod && prod.supplier_id === s.id ? " selected" : "") + ">" + C.esc(s.supplier_name) + "</option>";
                    }).join("") +
                    "  </select><span class=\"field-error\"></span></div>" +
                    '  <div class="form-field"><label class="form-label" for="pm-buy">Purchase Price (₹) <span class="required-mark">*</span></label><input class="form-control" id="pm-buy" type="number" min="0" step="0.01" value="' + (prod ? prod.purchase_price : "0.00") + '" /><span class="field-error" id="err-pm-buy"></span></div>' +
                    '  <div class="form-field"><label class="form-label" for="pm-sell">Selling Price (₹) <span class="required-mark">*</span></label><input class="form-control" id="pm-sell" type="number" min="0" step="0.01" value="' + (prod ? prod.selling_price : "") + '" /><span class="field-error" id="err-pm-sell"></span></div>' +
                    (prod
                        ? '  <div class="form-field"><label class="form-label">Current Stock (Use Inventory Movements to change)</label><input class="form-control" value="' + C.esc(prod.stock_quantity) + '" readonly /></div>'
                        : '  <div class="form-field"><label class="form-label" for="pm-stock">Opening Stock <span class="required-mark">*</span></label><input class="form-control" id="pm-stock" type="number" min="0" step="1" value="0" /><span class="field-error" id="err-pm-stock"></span></div>') +
                    '  <div class="form-field"><label class="form-label" for="pm-thresh">Low-Stock Threshold <span class="required-mark">*</span></label><input class="form-control" id="pm-thresh" type="number" min="0" step="1" value="' + (prod ? prod.low_stock_threshold : 10) + '" /><span class="field-error" id="err-pm-thresh"></span></div>' +
                    '  <div class="form-field full-span"><label class="form-label" for="pm-desc">Description</label><textarea class="form-control" id="pm-desc">' + C.esc(prod ? prod.description : "") + "</textarea></div>" +
                    "</div>",
                footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-primary" id="pm-save">Save Product</button>',
                onMount: function (b, f, close) {
                    const saveBtn = f.querySelector("#pm-save");
                    saveBtn.addEventListener("click", function () {
                        const sku = b.querySelector("#pm-sku").value.trim();
                        const name = b.querySelector("#pm-name").value.trim();
                        const catId = Number(b.querySelector("#pm-cat").value);
                        const supRaw = b.querySelector("#pm-sup").value;
                        const buy = b.querySelector("#pm-buy").value;
                        const sell = b.querySelector("#pm-sell").value;
                        const thresh = b.querySelector("#pm-thresh").value;
                        const desc = b.querySelector("#pm-desc").value.trim();
                        const stockEl = b.querySelector("#pm-stock");
                        const openingStock = stockEl ? Number(stockEl.value) : 0;

                        b.querySelector("#err-pm-sku").textContent = sku.length >= 2 ? "" : "Unique SKU is required.";
                        b.querySelector("#err-pm-name").textContent = name.length >= 2 ? "" : "Product name is required.";
                        b.querySelector("#err-pm-buy").textContent = buy !== "" && Number(buy) >= 0 ? "" : "Enter a valid non-negative price.";
                        b.querySelector("#err-pm-sell").textContent = sell !== "" && Number(sell) >= 0 ? "" : "Enter a valid non-negative price.";
                        b.querySelector("#err-pm-thresh").textContent = thresh !== "" && Number(thresh) >= 0 ? "" : "Threshold must be >= 0.";
                        if (stockEl) {
                            b.querySelector("#err-pm-stock").textContent = openingStock >= 0 ? "" : "Opening stock cannot be negative.";
                        }
                        if (sku.length < 2 || name.length < 2 || buy === "" || Number(buy) < 0 || sell === "" || Number(sell) < 0 || Number(thresh) < 0 || openingStock < 0) {
                            return;
                        }

                        saveBtn.disabled = true;
                        const globalErr = b.querySelector("#pm-global-err");
                        globalErr.style.display = "none";

                        ctx.saveProduct(
                            {
                                id: prod ? prod.id : null,
                                sku: sku,
                                product_name: name,
                                category_id: catId,
                                supplier_id: supRaw ? Number(supRaw) : null,
                                purchase_price: Number(buy),
                                selling_price: Number(sell),
                                opening_stock: openingStock,
                                low_stock_threshold: Number(thresh),
                                description: desc,
                                is_active: prod ? prod.is_active : true,
                            },
                            function (res) {
                                saveBtn.disabled = false;
                                if (res.success) {
                                    close();
                                    C.showToast("Product Saved", res.data.sku + " persisted to SQLite.", "success");
                                    load();
                                } else {
                                    globalErr.querySelector("span").textContent = res.error || "Unable to save product.";
                                    globalErr.style.display = "flex";
                                }
                            }
                        );
                    });
                },
            });
        }

        load();
    }

    function renderLiveInventory(container, ctx) {
        const C = global.ISMSComponents;
        const canAdjust = ctx.hasPermission("inventory.adjust");
        const movementFilters = { movement_type: "all", search: "" };

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading live stock and movement history...</div></div></section>';
            ctx.getInventorySummary(function (sumRes) {
                if (!sumRes.success) {
                    container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(sumRes.error || "Unable to load inventory summary.") + "</span></div>";
                    return;
                }
                ctx.listProducts({ active_filter: "all", sort_by: "stock_quantity" }, function (prodRes) {
                    const products = prodRes.success ? (prodRes.data || []) : [];
                    ctx.listStockMovements(movementFilters, function (movRes) {
                        const movements = movRes.success ? (movRes.data || []) : [];
                        draw(sumRes.data, products, movements);
                    });
                });
            });
        }

        function draw(summary, products, movements) {
            container.innerHTML =
                '<div class="kpi-grid">' +
                C.kpiCard({ label: "Total Units On Hand", value: summary.total_units, meta: summary.active_products + " active SKUs", icon: "warehouse" }) +
                C.kpiCard({ label: "Healthy SKUs", value: summary.healthy_stock_count, meta: "Above threshold", icon: "check" }) +
                C.kpiCard({ label: "Low-Stock SKUs", value: summary.low_stock_only_count, meta: "At or below threshold", icon: "alert" }) +
                C.kpiCard({ label: "Out-of-Stock SKUs", value: summary.out_of_stock_count, meta: "0 units available", icon: "box" }) +
                "</div>" +
                '<div style="display:flex;flex-direction:column;gap:20px;">' +
                '  <section class="glass-panel card">' +
                '    <div class="card-header">' +
                '      <div><h2 class="card-title">Current Stock Levels</h2><p class="card-subtitle">Atomic SQLite inventory quantities</p></div>' +
                (canAdjust && products.length ? '<button type="button" class="btn btn-primary btn-sm" id="btn-stock-adj">Record Movement</button>' : "") +
                "    </div>" +
                (products.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>SKU</th><th>Product</th><th>Qty</th><th>Threshold</th><th>Health</th>' + (canAdjust ? "<th>Action</th>" : "") + "</tr></thead><tbody>" +
                      products.map(function (p) {
                          return (
                              "<tr>" +
                              '<td class="mono">' + C.esc(p.sku) + "</td>" +
                              "<td><strong>" + C.esc(p.product_name) + "</strong>" + (!p.is_active ? ' <span class="badge badge-neutral">Inactive</span>' : "") + "</td>" +
                              "<td><strong>" + C.esc(p.stock_quantity) + "</strong></td>" +
                              "<td>" + C.esc(p.low_stock_threshold) + "</td>" +
                              "<td>" + C.statusBadge(p.stock_status) + "</td>" +
                              (canAdjust ? '<td><button type="button" class="btn btn-secondary btn-sm" data-adjust-prod="' + p.id + '">Adjust</button></td>' : "") +
                              "</tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Products In Inventory", "Create products first to track stock levels.", "warehouse")) +
                "  </section>" +
                '  <section class="glass-panel card">' +
                '    <div class="card-header">' +
                '      <div><h2 class="card-title">Stock Movement Audit Log</h2><p class="card-subtitle">Immutable IN, OUT, and ADJUSTMENT ledger</p></div>' +
                '      <select class="form-control" id="mv-filter-type" style="width:auto;">' +
                '        <option value="all"' + (movementFilters.movement_type === "all" ? " selected" : "") + ">All Types</option>" +
                '        <option value="IN"' + (movementFilters.movement_type === "IN" ? " selected" : "") + ">IN</option>" +
                '        <option value="OUT"' + (movementFilters.movement_type === "OUT" ? " selected" : "") + ">OUT</option>" +
                '        <option value="ADJUSTMENT"' + (movementFilters.movement_type === "ADJUSTMENT" ? " selected" : "") + ">ADJUSTMENT</option>" +
                "      </select>" +
                "    </div>" +
                (movements.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Type</th><th>SKU</th><th>Change</th><th>Prev → New</th><th>Reason</th><th>By / Time</th></tr></thead><tbody>' +
                      movements.map(function (m) {
                          const signLabel = m.movement_type === "IN" ? "+" + m.quantity : m.movement_type === "OUT" ? "-" + m.quantity : (m.quantity > 0 ? "+" + m.quantity : String(m.quantity));
                          return (
                              "<tr>" +
                              "<td>" + C.statusBadge(m.movement_type) + "</td>" +
                              '<td class="mono">' + C.esc(m.sku) + "</td>" +
                              "<td><strong>" + C.esc(signLabel) + "</strong></td>" +
                              "<td>" + C.esc(m.previous_quantity) + " → <strong>" + C.esc(m.new_quantity) + "</strong></td>" +
                              "<td>" + C.esc(m.reason) + '<div style="font-size:var(--text-xs);color:var(--text-muted);">' + C.esc(m.reference_type) + "</div></td>" +
                              '<td><div>' + C.esc(m.performed_by_name) + '</div><div style="font-size:var(--text-xs);color:var(--text-muted);">' + C.esc(m.created_at) + "</div></td>" +
                              "</tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Stock Movements Yet", "Every IN, OUT, or ADJUSTMENT transaction is logged here.", "orders")) +
                "  </section>" +
                "</div>";

            container.querySelector("#mv-filter-type").addEventListener("change", function (e) {
                movementFilters.movement_type = e.target.value;
                load();
            });

            if (canAdjust) {
                const topBtn = container.querySelector("#btn-stock-adj");
                if (topBtn) {
                    topBtn.addEventListener("click", function () { openMovementModal(products, products[0] ? products[0].id : null); });
                }
                container.querySelectorAll("[data-adjust-prod]").forEach(function (b) {
                    b.addEventListener("click", function () {
                        openMovementModal(products, Number(b.getAttribute("data-adjust-prod")));
                    });
                });
            }
        }

        function openMovementModal(products, preselectId) {
            C.openModal({
                title: "Record Stock Movement",
                bodyHtml:
                    '<div class="notice-banner notice-error" id="mv-global-err" style="display:none;"><span></span></div>' +
                    '<div class="form-grid">' +
                    '  <div class="form-field full-span"><label class="form-label" for="mv-prod">Product <span class="required-mark">*</span></label><select class="form-control" id="mv-prod">' +
                    products.map(function (p) {
                        return '<option value="' + p.id + '"' + (p.id === preselectId ? " selected" : "") + ">" + C.esc(p.sku + " — " + p.product_name + " (Stock: " + p.stock_quantity + ")") + "</option>";
                    }).join("") +
                    "  </select></div>" +
                    '  <div class="form-field"><label class="form-label" for="mv-type">Movement Type <span class="required-mark">*</span></label><select class="form-control" id="mv-type"><option value="IN">IN (Add Stock)</option><option value="OUT">OUT (Deduct Stock)</option><option value="ADJUSTMENT">ADJUSTMENT</option></select></div>' +
                    '  <div class="form-field" id="mv-dir-wrap" style="display:none;"><label class="form-label" for="mv-dir">Adjustment Direction</label><select class="form-control" id="mv-dir"><option value="1">Increase (+)</option><option value="-1">Decrease (-)</option></select></div>' +
                    '  <div class="form-field"><label class="form-label" for="mv-qty">Quantity <span class="required-mark">*</span></label><input class="form-control" id="mv-qty" type="number" min="1" step="1" value="1" /><span class="field-error" id="err-mv-qty"></span></div>' +
                    '  <div class="form-field"><label class="form-label" for="mv-ref">Reference Type</label><select class="form-control" id="mv-ref"><option value="MANUAL">MANUAL</option><option value="SUPPLIER_PO">SUPPLIER_PO</option><option value="AUDIT">AUDIT</option><option value="DAMAGE">DAMAGE</option></select></div>' +
                    '  <div class="form-field full-span"><label class="form-label" for="mv-reason">Reason <span class="required-mark">*</span></label><input class="form-control" id="mv-reason" placeholder="Supplier receipt, audit count, damaged goods..." /><span class="field-error" id="err-mv-reason"></span></div>' +
                    "</div>",
                footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-primary" id="mv-save">Apply Stock Movement</button>',
                onMount: function (b, f, close) {
                    const typeSel = b.querySelector("#mv-type");
                    const dirWrap = b.querySelector("#mv-dir-wrap");
                    typeSel.addEventListener("change", function () {
                        dirWrap.style.display = typeSel.value === "ADJUSTMENT" ? "flex" : "none";
                    });

                    const saveBtn = f.querySelector("#mv-save");
                    saveBtn.addEventListener("click", function () {
                        const productId = Number(b.querySelector("#mv-prod").value);
                        const mType = typeSel.value;
                        const rawQty = Number(b.querySelector("#mv-qty").value);
                        const dir = Number(b.querySelector("#mv-dir").value || 1);
                        const refType = b.querySelector("#mv-ref").value;
                        const reason = b.querySelector("#mv-reason").value.trim();

                        b.querySelector("#err-mv-qty").textContent = Number.isInteger(rawQty) && rawQty > 0 ? "" : "Quantity must be a positive whole number.";
                        b.querySelector("#err-mv-reason").textContent = reason.length >= 3 ? "" : "Reason (min 3 chars) is required.";
                        if (!Number.isInteger(rawQty) || rawQty <= 0 || reason.length < 3) return;

                        const signedQty = mType === "ADJUSTMENT" ? rawQty * dir : rawQty;
                        saveBtn.disabled = true;
                        const globalErr = b.querySelector("#mv-global-err");
                        globalErr.style.display = "none";

                        ctx.recordStockMovement(
                            {
                                product_id: productId,
                                movement_type: mType,
                                quantity: signedQty,
                                reason: reason,
                                reference_type: refType,
                            },
                            function (res) {
                                saveBtn.disabled = false;
                                if (res.success) {
                                    close();
                                    C.showToast(
                                        "Stock Updated",
                                        res.data.product.sku + " stock is now " + res.data.product.stock_quantity + ".",
                                        "success"
                                    );
                                    load();
                                } else {
                                    globalErr.querySelector("span").textContent = res.error || "Unable to update stock.";
                                    globalErr.style.display = "flex";
                                }
                            }
                        );
                    });
                },
            });
        }

        load();
    }

    global.ISMSScreensInventory = {
        renderDashboard: renderLiveDashboard,
        renderCategories: renderLiveCategories,
        renderSuppliers: renderLiveSuppliers,
        renderProducts: renderLiveProducts,
        renderInventory: renderLiveInventory,
    };
})(window);
