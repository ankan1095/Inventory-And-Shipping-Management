(function (global) {
    "use strict";

    function renderLiveCatalogue(container, ctx) {
        const C = global.ISMSComponents;
        const filters = { search: "", category_id: "all", sort_by: "name" };

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading active product catalogue...</div></div></section>';
            ctx.listCatalogue(filters, function (res) {
                if (!res.success) {
                    container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(res.error || "Unable to load catalogue.") + "</span></div>";
                    return;
                }
                const data = res.data || {};
                draw(data.products || [], data.categories || []);
            });
        }

        function draw(products, categories) {
            container.innerHTML =
                '<div class="toolbar">' +
                '  <div class="toolbar-group">' +
                '    <div class="search-box">' + global.ISMSIcons.get("search") + '<input class="form-control" id="cust-search" placeholder="Search active products..." value="' + C.esc(filters.search) + '" /></div>' +
                '    <select class="form-control" id="cust-cat" style="width:auto;">' +
                '      <option value="all">All Categories</option>' +
                categories.map(function (c) {
                    return '<option value="' + c.id + '"' + (String(filters.category_id) === String(c.id) ? " selected" : "") + ">" + C.esc(c.category_name) + "</option>";
                }).join("") +
                "    </select>" +
                '    <select class="form-control" id="cust-sort" style="width:auto;">' +
                '      <option value="name"' + (filters.sort_by === "name" ? " selected" : "") + ">Sort: Name</option>" +
                '      <option value="price_asc"' + (filters.sort_by === "price_asc" ? " selected" : "") + ">Price: Low to High</option>" +
                '      <option value="price_desc"' + (filters.sort_by === "price_desc" ? " selected" : "") + ">Price: High to Low</option>" +
                '      <option value="stock"' + (filters.sort_by === "stock" ? " selected" : "") + ">Availability</option>" +
                "    </select>" +
                '    <button type="button" class="btn btn-secondary btn-sm" id="cust-apply-search">Search</button>' +
                "  </div>" +
                '  <button type="button" class="btn btn-secondary" id="cust-go-cart">' + global.ISMSIcons.get("cart") + "<span>View Cart (" + ctx.getCartCount() + ")</span></button>" +
                "</div>" +
                (products.length
                    ? '<div class="product-grid">' +
                      products.map(function (p) {
                          return (
                              '<article class="glass-panel product-card">' +
                              '  <div class="product-thumb">' + global.ISMSIcons.get("box") + '<span class="mono" style="font-size:0.74rem;">' + C.esc(p.sku) + "</span></div>" +
                              '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">' +
                              '    <span style="font-size:var(--text-xs);color:var(--text-muted);font-weight:600;">' + C.esc(p.category_name) + "</span>" +
                              C.statusBadge(p.stock_status) +
                              "  </div>" +
                              '  <h3 style="margin:0;font-size:var(--text-base);line-height:1.35;">' + C.esc(p.product_name) + "</h3>" +
                              '  <div style="font-size:var(--text-xs);color:var(--text-secondary);">Available: <strong>' + C.esc(p.stock_quantity) + "</strong> unit(s)</div>" +
                              '  <div style="margin-top:auto;display:flex;align-items:center;justify-content:space-between;gap:8px;padding-top:6px;">' +
                              '    <span class="product-price">' + C.formatCurrency(p.selling_price) + "</span>" +
                              '    <div style="display:flex;gap:6px;">' +
                              '      <button type="button" class="btn btn-secondary btn-sm" data-prod-detail="' + p.id + '">Details</button>' +
                              '      <button type="button" class="btn btn-primary btn-sm" data-add-cart="' + p.id + '"' + (p.stock_quantity <= 0 ? " disabled" : "") + ">Add</button>" +
                              "    </div>" +
                              "  </div>" +
                              "</article>"
                          );
                      }).join("") +
                      "</div>"
                    : C.emptyState("No Active Products Available", "No matching active products are available right now.", "box"));

            const searchEl = container.querySelector("#cust-search");
            searchEl.addEventListener("keydown", function (e) {
                if (e.key === "Enter") { filters.search = searchEl.value.trim(); load(); }
            });
            container.querySelector("#cust-apply-search").addEventListener("click", function () {
                filters.search = searchEl.value.trim();
                load();
            });
            container.querySelector("#cust-cat").addEventListener("change", function (e) { filters.category_id = e.target.value; load(); });
            container.querySelector("#cust-sort").addEventListener("change", function (e) { filters.sort_by = e.target.value; load(); });
            container.querySelector("#cust-go-cart").addEventListener("click", function () { ctx.navigate("customer_cart"); });

            container.querySelectorAll("[data-add-cart]").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    const pid = Number(btn.getAttribute("data-add-cart"));
                    btn.disabled = true;
                    ctx.addToCart(pid, 1, function (res) {
                        btn.disabled = false;
                        if (res.success) {
                            const cartBtn = container.querySelector("#cust-go-cart span");
                            if (cartBtn) cartBtn.textContent = "View Cart (" + ctx.getCartCount() + ")";
                        }
                    });
                });
            });

            container.querySelectorAll("[data-prod-detail]").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    const p = products.find(function (x) { return x.id === Number(btn.getAttribute("data-prod-detail")); });
                    if (!p) return;
                    C.openModal({
                        title: p.product_name,
                        bodyHtml:
                            '<div style="display:flex;flex-direction:column;gap:12px;">' +
                            '  <div style="display:flex;justify-content:space-between;align-items:center;"><span class="mono">' + C.esc(p.sku) + "</span>" + C.statusBadge(p.stock_status) + "</div>" +
                            '  <p style="margin:0;color:var(--text-secondary);line-height:1.55;">' + C.esc(p.description || "No description provided.") + "</p>" +
                            '  <div style="display:flex;justify-content:space-between;padding:8px 0;border-top:1px solid var(--divider);"><span>Category</span><strong>' + C.esc(p.category_name) + "</strong></div>" +
                            '  <div style="display:flex;justify-content:space-between;padding:8px 0;border-top:1px solid var(--divider);"><span>Available Stock</span><strong>' + C.esc(p.stock_quantity) + " unit(s)</strong></div>" +
                            '  <div style="display:flex;justify-content:space-between;padding:8px 0;border-top:1px solid var(--divider);"><span>Selling Price</span><strong>' + C.formatCurrency(p.selling_price) + "</strong></div>" +
                            (p.stock_quantity > 0
                                ? '<div class="form-field"><label class="form-label" for="det-qty">Quantity</label><input class="form-control" id="det-qty" type="number" min="1" max="' + p.stock_quantity + '" value="1" /></div>'
                                : "") +
                            "</div>",
                        footerHtml:
                            '<button type="button" class="btn btn-secondary" data-modal-close>Close</button>' +
                            '<button type="button" class="btn btn-primary" id="modal-add-cart"' + (p.stock_quantity <= 0 ? " disabled" : "") + ">Add to Cart</button>",
                        onMount: function (bd, ft, close) {
                            const addBtn = ft.querySelector("#modal-add-cart");
                            if (addBtn) {
                                addBtn.addEventListener("click", function () {
                                    const qtyInput = bd.querySelector("#det-qty");
                                    const qty = qtyInput ? Math.max(1, parseInt(qtyInput.value, 10) || 1) : 1;
                                    addBtn.disabled = true;
                                    ctx.addToCart(p.id, qty, function (res) {
                                        addBtn.disabled = false;
                                        if (res.success) {
                                            close();
                                            const cartBtn = container.querySelector("#cust-go-cart span");
                                            if (cartBtn) cartBtn.textContent = "View Cart (" + ctx.getCartCount() + ")";
                                        }
                                    });
                                });
                            }
                        },
                    });
                });
            });
        }

        load();
    }

    function renderLiveCart(container, ctx) {
        const C = global.ISMSComponents;

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading persisted cart...</div></div></section>';
            ctx.refreshCart(function (res) {
                if (!res.success) {
                    container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(res.error || "Unable to load cart.") + "</span></div>";
                    return;
                }
                draw(res.data);
            });
        }

        function draw(cartData) {
            const items = cartData.items || [];
            container.innerHTML =
                '<div class="split-grid">' +
                '  <section class="glass-panel card">' +
                '    <div class="card-header"><div><h2 class="card-title">Your Shopping Cart</h2><p class="card-subtitle">Saved in SQLite • Totals calculated in Python</p></div><span class="badge badge-success"><span class="badge-dot"></span>Persistent Cart</span></div>' +
                (items.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Product</th><th>Price</th><th>Qty</th><th>Line Total</th><th></th></tr></thead><tbody>' +
                      items.map(function (it) {
                          return (
                              "<tr>" +
                              "<td><strong>" + C.esc(it.product_name) + '</strong><div class="mono" style="color:var(--text-muted);font-size:0.75rem;">' + C.esc(it.sku) + " • Avail: " + C.esc(it.available_stock) + "</div></td>" +
                              "<td>" + C.formatCurrency(it.selling_price) + "</td>" +
                              '<td><div style="display:inline-flex;align-items:center;gap:6px;">' +
                              '  <button type="button" class="btn btn-secondary btn-sm" data-cart-dec="' + it.product_id + '" data-qty="' + it.quantity + '">-</button>' +
                              "  <strong>" + C.esc(it.quantity) + "</strong>" +
                              '  <button type="button" class="btn btn-secondary btn-sm" data-cart-inc="' + it.product_id + '" data-qty="' + it.quantity + '"' + (it.quantity >= it.available_stock ? " disabled" : "") + ">+</button>" +
                              "</div></td>" +
                              "<td><strong>" + C.formatCurrency(it.line_total) + "</strong></td>" +
                              '<td><button type="button" class="btn btn-danger-soft btn-sm" data-cart-del="' + it.product_id + '">Remove</button></td>' +
                              "</tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("Your Cart Is Empty", "Browse active products to add items to your cart.", "cart")) +
                "  </section>" +
                '  <section class="glass-panel card">' +
                '    <div class="card-header"><div><h2 class="card-title">Delivery &amp; Order Placement</h2><p class="card-subtitle">Orders save as Pending Approval without deducting stock</p></div></div>' +
                '    <div class="notice-banner notice-error" id="chk-global-err" style="display:none;"><span></span></div>' +
                '    <form id="checkout-form" novalidate style="display:flex;flex-direction:column;gap:12px;">' +
                '      <div class="form-field"><label class="form-label" for="chk-name">Recipient Name <span class="required-mark">*</span></label><input class="form-control" id="chk-name" value="' + C.esc(ctx.profile.displayName) + '" /><span class="field-error" id="err-chk-name"></span></div>' +
                '      <div class="form-field"><label class="form-label" for="chk-phone">Contact Phone <span class="required-mark">*</span></label><input class="form-control" id="chk-phone" value="' + C.esc(ctx.profile.phone || "") + '" /><span class="field-error" id="err-chk-phone"></span></div>' +
                '      <div class="form-field"><label class="form-label" for="chk-addr">Delivery Address <span class="required-mark">*</span></label><textarea class="form-control" id="chk-addr">' + C.esc(ctx.profile.address || "") + '</textarea><span class="field-error" id="err-chk-addr"></span></div>' +
                '      <div style="border-top:1px solid var(--divider);padding-top:12px;display:flex;flex-direction:column;gap:6px;font-size:var(--text-sm);">' +
                '        <div style="display:flex;justify-content:space-between;"><span>Subtotal</span><strong id="chk-subtotal">' + C.formatCurrency(cartData.subtotal) + "</strong></div>" +
                '        <div style="display:flex;justify-content:space-between;"><span>Flat Shipping Charge</span><strong id="chk-shipping">' + C.formatCurrency(cartData.shipping_charge) + "</strong></div>" +
                '        <div style="display:flex;justify-content:space-between;font-size:var(--text-lg);"><span>Grand Total</span><strong id="chk-grand">' + C.formatCurrency(cartData.grand_total) + "</strong></div>" +
                "      </div>" +
                '      <button type="submit" id="btn-place-order" class="btn btn-primary" style="width:100%;"' + (!items.length ? " disabled" : "") + ">Place Order</button>" +
                "    </form>" +
                "  </section>" +
                "</div>";

            container.querySelectorAll("[data-cart-dec]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const pid = Number(b.getAttribute("data-cart-dec"));
                    const cur = Number(b.getAttribute("data-qty"));
                    ctx.updateCartItem(pid, cur - 1, function (res) { if (res.success) draw(res.data); });
                });
            });
            container.querySelectorAll("[data-cart-inc]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const pid = Number(b.getAttribute("data-cart-inc"));
                    const cur = Number(b.getAttribute("data-qty"));
                    ctx.updateCartItem(pid, cur + 1, function (res) { if (res.success) draw(res.data); });
                });
            });
            container.querySelectorAll("[data-cart-del]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const pid = Number(b.getAttribute("data-cart-del"));
                    ctx.removeCartItem(pid, function (res) { if (res.success) draw(res.data); });
                });
            });

            container.querySelector("#checkout-form").addEventListener("submit", function (e) {
                e.preventDefault();
                const name = container.querySelector("#chk-name").value.trim();
                const phone = container.querySelector("#chk-phone").value.trim();
                const addr = container.querySelector("#chk-addr").value.trim();

                container.querySelector("#err-chk-name").textContent = name.length >= 2 ? "" : "Recipient name is required.";
                container.querySelector("#err-chk-phone").textContent = phone.length >= 7 ? "" : "Contact phone is required.";
                container.querySelector("#err-chk-addr").textContent = addr.length >= 5 ? "" : "Delivery address is required.";
                if (!(name.length >= 2 && phone.length >= 7 && addr.length >= 5) || !items.length) return;

                const submitBtn = container.querySelector("#btn-place-order");
                const errBanner = container.querySelector("#chk-global-err");
                errBanner.style.display = "none";
                submitBtn.disabled = true;

                ctx.placeOrder(
                    { recipient_name: name, contact_number: phone, delivery_address: addr },
                    function (res) {
                        submitBtn.disabled = false;
                        if (res.success) {
                            C.showToast("Order Placed", res.data.order_number + " saved as Pending Approval.", "success");
                            ctx.navigate("customer_orders");
                        } else {
                            errBanner.querySelector("span").textContent = res.error || "Unable to place order.";
                            errBanner.style.display = "flex";
                        }
                    }
                );
            });
        }

        load();
    }

    function renderLiveMyOrders(container, ctx) {
        const C = global.ISMSComponents;

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading your orders...</div></div></section>';
            ctx.listMyOrders(function (res) {
                if (!res.success) {
                    container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(res.error || "Unable to load your orders.") + "</span></div>";
                    return;
                }
                draw(res.data || []);
            });
        }

        function draw(orders) {
            container.innerHTML =
                '<section class="glass-panel card">' +
                '  <div class="card-header"><div><h2 class="card-title">My Order History</h2><p class="card-subtitle">Orders scoped strictly to your account • Cancel allowed only while Pending Approval</p></div><span class="badge badge-success"><span class="badge-dot"></span>Live SQLite</span></div>' +
                (orders.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Order #</th><th>Placed On</th><th>Subtotal</th><th>Shipping</th><th>Grand Total</th><th>Status</th><th>Actions</th></tr></thead><tbody>' +
                      orders.map(function (o) {
                          return (
                              "<tr>" +
                              '<td class="mono"><strong>' + C.esc(o.order_number) + "</strong></td>" +
                              "<td>" + C.esc(o.created_at) + "</td>" +
                              "<td>" + C.formatCurrency(o.subtotal) + "</td>" +
                              "<td>" + C.formatCurrency(o.shipping_charge) + "</td>" +
                              "<td><strong>" + C.formatCurrency(o.grand_total) + "</strong></td>" +
                              "<td>" + C.statusBadge(o.order_status) + "</td>" +
                              '<td><div style="display:flex;gap:6px;">' +
                              '  <button type="button" class="btn btn-secondary btn-sm" data-my-ord="' + o.id + '">Details</button>' +
                              (o.order_status === "Pending Approval"
                                  ? '<button type="button" class="btn btn-danger-soft btn-sm" data-cancel-ord="' + o.id + '">Cancel</button>'
                                  : "") +
                              "</div></td></tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Orders Placed Yet", "Browse active products and place your first order.", "orders")) +
                "</section>";

            container.querySelectorAll("[data-my-ord]").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    const ord = orders.find(function (x) { return x.id === Number(btn.getAttribute("data-my-ord")); });
                    if (!ord) return;
                    C.openModal({
                        title: "Order Details — " + ord.order_number,
                        large: true,
                        bodyHtml:
                            '<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:14px;">' +
                            "  <div><strong>Recipient:</strong> " + C.esc(ord.recipient_name) + "<br/><span style=\"font-size:var(--text-xs);color:var(--text-muted);\">" + C.esc(ord.delivery_address) + " • " + C.esc(ord.contact_number) + "</span></div>" +
                            "  <div>" + C.statusBadge(ord.order_status) + "</div>" +
                            "</div>" +
                            (ord.rejection_reason ? '<div class="notice-banner notice-error"><span><strong>Rejection Reason:</strong> ' + C.esc(ord.rejection_reason) + "</span></div>" : "") +
                            '<div class="table-wrap"><table class="data-table"><thead><tr><th>SKU Snapshot</th><th>Product Snapshot</th><th>Unit Price</th><th>Qty</th><th>Line Total</th></tr></thead><tbody>' +
                            (ord.items || []).map(function (it) {
                                return '<tr><td class="mono">' + C.esc(it.sku_snapshot) + "</td><td>" + C.esc(it.product_name_snapshot) + "</td><td>" + C.formatCurrency(it.unit_price_snapshot) + "</td><td>" + C.esc(it.quantity) + "</td><td><strong>" + C.formatCurrency(it.line_total) + "</strong></td></tr>";
                            }).join("") +
                            "</tbody></table></div>" +
                            '<div style="margin-top:14px;text-align:right;font-size:var(--text-sm);">Subtotal: <strong>' + C.formatCurrency(ord.subtotal) + "</strong> &nbsp;|&nbsp; Shipping: <strong>" + C.formatCurrency(ord.shipping_charge) + "</strong> &nbsp;|&nbsp; Grand Total: <strong>" + C.formatCurrency(ord.grand_total) + "</strong></div>",
                    });
                });
            });

            container.querySelectorAll("[data-cancel-ord]").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    const ord = orders.find(function (x) { return x.id === Number(btn.getAttribute("data-cancel-ord")); });
                    if (!ord) return;
                    C.confirmDialog(
                        "Cancel Order " + ord.order_number,
                        "Cancel this Pending Approval order? No stock was deducted.",
                        "Confirm Cancel",
                        function () {
                            ctx.cancelMyOrder(ord.id, function (res) {
                                if (res.success) {
                                    C.showToast("Order Cancelled", ord.order_number + " cancelled.", "info");
                                    load();
                                } else {
                                    C.showToast("Cancellation Blocked", res.error || "Unable to cancel order.", "error");
                                }
                            });
                        }
                    );
                });
            });
        }

        load();
    }

    function renderLiveAdminOrders(container, ctx) {
        const C = global.ISMSComponents;
        const canReview = ctx.hasPermission("orders.review");
        const filters = { status_filter: "all", search: "" };

        function load() {
            container.innerHTML = '<section class="glass-panel card"><div class="state-box"><div class="btn-spinner"></div><div>Loading orders from SQLite...</div></div></section>';
            ctx.listOrders(filters, function (res) {
                if (!res.success) {
                    container.innerHTML = '<div class="notice-banner notice-error"><span>' + C.esc(res.error || "Unable to load orders.") + "</span></div>";
                    return;
                }
                draw(res.data || []);
            });
        }

        function draw(orders) {
            container.innerHTML =
                '<section class="glass-panel card">' +
                '  <div class="toolbar">' +
                '    <div class="toolbar-group">' +
                ["all", "Pending Approval", "Approved", "Rejected", "Cancelled"].map(function (st) {
                    const cls = filters.status_filter === st ? "btn btn-primary btn-sm" : "btn btn-secondary btn-sm";
                    return '<button type="button" class="' + cls + '" data-ord-filter="' + C.esc(st) + '">' + C.esc(st === "all" ? "All Orders" : st) + "</button>";
                }).join("") +
                "    </div>" +
                '    <div class="toolbar-group">' +
                '      <div class="search-box">' + global.ISMSIcons.get("search") + '<input class="form-control" id="ord-search" placeholder="Search order # or customer..." value="' + C.esc(filters.search) + '" /></div>' +
                '      <button type="button" class="btn btn-secondary btn-sm" id="ord-apply-search">Search</button>' +
                "    </div>" +
                "  </div>" +
                (orders.length
                    ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Order #</th><th>Customer</th><th>Placed On</th><th>Items</th><th>Grand Total</th><th>Status</th><th>Actions</th></tr></thead><tbody>' +
                      orders.map(function (o) {
                          return (
                              "<tr>" +
                              '<td class="mono"><strong>' + C.esc(o.order_number) + "</strong></td>" +
                              "<td><strong>" + C.esc(o.customer_name) + '</strong><div class="mono" style="font-size:0.74rem;color:var(--text-muted);">@' + C.esc(o.customer_username) + "</div></td>" +
                              "<td>" + C.esc(o.created_at) + "</td>" +
                              "<td>" + C.esc((o.items || []).length) + " line(s)</td>" +
                              "<td><strong>" + C.formatCurrency(o.grand_total) + "</strong></td>" +
                              "<td>" + C.statusBadge(o.order_status) + "</td>" +
                              '<td><div style="display:flex;gap:6px;">' +
                              '  <button type="button" class="btn btn-secondary btn-sm" data-view-order="' + o.id + '">Details</button>' +
                              (canReview && o.order_status === "Pending Approval"
                                  ? '<button type="button" class="btn btn-primary btn-sm" data-approve-order="' + o.id + '">Approve</button><button type="button" class="btn btn-danger-soft btn-sm" data-reject-order="' + o.id + '">Reject</button>'
                                  : "") +
                              "</div></td></tr>"
                          );
                      }).join("") +
                      "</tbody></table></div>"
                    : C.emptyState("No Orders Found", "No customer orders match the selected filter.", "orders")) +
                '  <div class="table-footer"><span>Showing ' + orders.length + ' order(s)</span><span class="badge badge-success"><span class="badge-dot"></span>Live SQLite</span></div>' +
                "</section>";

            container.querySelectorAll("[data-ord-filter]").forEach(function (b) {
                b.addEventListener("click", function () {
                    filters.status_filter = b.getAttribute("data-ord-filter");
                    load();
                });
            });

            const searchEl = container.querySelector("#ord-search");
            searchEl.addEventListener("keydown", function (e) {
                if (e.key === "Enter") { filters.search = searchEl.value.trim(); load(); }
            });
            container.querySelector("#ord-apply-search").addEventListener("click", function () {
                filters.search = searchEl.value.trim();
                load();
            });

            container.querySelectorAll("[data-view-order]").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    const ord = orders.find(function (x) { return x.id === Number(btn.getAttribute("data-view-order")); });
                    if (!ord) return;
                    C.openModal({
                        title: "Order Details — " + ord.order_number,
                        large: true,
                        bodyHtml:
                            '<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:14px;">' +
                            "  <div><strong>Customer:</strong> " + C.esc(ord.customer_name) + " (@" + C.esc(ord.customer_username) + ")<br/><strong>Recipient:</strong> " + C.esc(ord.recipient_name) + " • " + C.esc(ord.contact_number) + '<br/><span style="font-size:var(--text-xs);color:var(--text-muted);">' + C.esc(ord.delivery_address) + "</span></div>" +
                            "  <div>" + C.statusBadge(ord.order_status) + (ord.reviewed_by_name ? '<div style="font-size:var(--text-xs);color:var(--text-muted);margin-top:4px;">Reviewed by ' + C.esc(ord.reviewed_by_name) + "</div>" : "") + "</div>" +
                            "</div>" +
                            (ord.rejection_reason ? '<div class="notice-banner notice-error"><span><strong>Rejection Reason:</strong> ' + C.esc(ord.rejection_reason) + "</span></div>" : "") +
                            '<div class="table-wrap"><table class="data-table"><thead><tr><th>SKU Snapshot</th><th>Product Snapshot</th><th>Unit Price</th><th>Qty</th><th>Line Total</th></tr></thead><tbody>' +
                            (ord.items || []).map(function (it) {
                                return '<tr><td class="mono">' + C.esc(it.sku_snapshot) + "</td><td>" + C.esc(it.product_name_snapshot) + "</td><td>" + C.formatCurrency(it.unit_price_snapshot) + "</td><td>" + C.esc(it.quantity) + "</td><td><strong>" + C.formatCurrency(it.line_total) + "</strong></td></tr>";
                            }).join("") +
                            "</tbody></table></div>" +
                            '<div style="margin-top:14px;text-align:right;font-size:var(--text-sm);">Subtotal: <strong>' + C.formatCurrency(ord.subtotal) + "</strong> &nbsp;|&nbsp; Shipping: <strong>" + C.formatCurrency(ord.shipping_charge) + "</strong> &nbsp;|&nbsp; Grand Total: <strong>" + C.formatCurrency(ord.grand_total) + "</strong></div>",
                    });
                });
            });

            if (canReview) {
                container.querySelectorAll("[data-approve-order]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const ord = orders.find(function (x) { return x.id === Number(btn.getAttribute("data-approve-order")); });
                        if (!ord) return;
                        C.confirmDialog(
                            "Approve Order " + ord.order_number,
                            "Approving atomically verifies stock for all items and deducts inventory exactly once.",
                            "Approve Order",
                            function () {
                                ctx.reviewOrder(ord.id, "approve", "", function (res) {
                                    if (res.success) {
                                        const trk = res.data.shipment ? (" Shipment " + res.data.shipment.tracking_number + " created.") : "";
                                        C.showToast("Order Approved", ord.order_number + " approved and stock deducted." + trk, "success");
                                        load();
                                    } else {
                                        C.showToast("Approval Blocked", res.error || "Insufficient stock or invalid state.", "error");
                                    }
                                });
                            }
                        );
                    });
                });

                container.querySelectorAll("[data-reject-order]").forEach(function (btn) {
                    btn.addEventListener("click", function () {
                        const ord = orders.find(function (x) { return x.id === Number(btn.getAttribute("data-reject-order")); });
                        if (!ord) return;
                        C.openModal({
                            title: "Reject Order — " + ord.order_number,
                            bodyHtml:
                                '<div class="notice-banner notice-error" id="rej-global-err" style="display:none;"><span></span></div>' +
                                '<div class="form-field"><label class="form-label" for="rej-reason">Rejection Reason <span class="required-mark">*</span></label><textarea class="form-control" id="rej-reason" placeholder="Explain why this order is rejected..."></textarea><span class="field-error" id="err-rej"></span></div>',
                            footerHtml: '<button type="button" class="btn btn-secondary" data-modal-close>Cancel</button><button type="button" class="btn btn-danger" id="rej-submit">Reject Order</button>',
                            onMount: function (bd, ft, close) {
                                const submitBtn = ft.querySelector("#rej-submit");
                                submitBtn.addEventListener("click", function () {
                                    const reason = bd.querySelector("#rej-reason").value.trim();
                                    bd.querySelector("#err-rej").textContent = reason.length >= 3 ? "" : "Rejection reason (min 3 chars) is required.";
                                    if (reason.length < 3) return;
                                    submitBtn.disabled = true;
                                    ctx.reviewOrder(ord.id, "reject", reason, function (res) {
                                        submitBtn.disabled = false;
                                        if (res.success) {
                                            close();
                                            C.showToast("Order Rejected", ord.order_number + " rejected without modifying stock.", "info");
                                            load();
                                        } else {
                                            const errEl = bd.querySelector("#rej-global-err");
                                            errEl.querySelector("span").textContent = res.error || "Unable to reject order.";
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

    global.ISMSScreensOrders = {
        renderCatalogue: renderLiveCatalogue,
        renderCart: renderLiveCart,
        renderMyOrders: renderLiveMyOrders,
        renderAdminOrders: renderLiveAdminOrders,
    };
})(window);
