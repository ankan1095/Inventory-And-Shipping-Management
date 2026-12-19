(function (global) {
    "use strict";

    function renderCustomerScreen(container, route, ctx) {
        if (ctx.isAuthenticated && global.ISMSScreensOrders) {
            if (route === "customer_home") {
                global.ISMSScreensOrders.renderCatalogue(container, ctx);
                return;
            }
            if (route === "customer_cart") {
                global.ISMSScreensOrders.renderCart(container, ctx);
                return;
            }
            if (route === "customer_orders") {
                global.ISMSScreensOrders.renderMyOrders(container, ctx);
                return;
            }
        }
        if (ctx.isAuthenticated && global.ISMSScreensShipping && route === "customer_track") {
            global.ISMSScreensShipping.renderCustomerTrack(container, ctx);
            return;
        }

        if (route === "customer_home") {
            renderCatalogue(container, ctx);
        } else if (route === "customer_cart") {
            renderCart(container, ctx);
        } else if (route === "customer_orders") {
            renderMyOrders(container, ctx);
        } else if (route === "customer_track") {
            renderTrackOrder(container);
        } else if (route === "customer_profile") {
            renderProfile(container, ctx);
        }
    }

    function renderCatalogue(container, ctx) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        let query = "";
        let category = "all";

        function draw() {
            const activeProducts = D.products.filter(function (p) {
                if (!p.active) return false;
                const matchQ = !query || p.name.toLowerCase().indexOf(query) >= 0 || p.sku.toLowerCase().indexOf(query) >= 0;
                const matchC = category === "all" || p.category === category;
                return matchQ && matchC;
            });

            container.innerHTML =
                C.previewNotice("Customer Product Catalogue (only active products are displayed). Cart updates live in Phase 2 preview memory.") +
                '<div class="toolbar">' +
                '  <div class="toolbar-group">' +
                '    <div class="search-box">' + global.ISMSIcons.get("search") + '<input class="form-control" id="cust-search" placeholder="Search active products..." value="' + C.esc(query) + '" /></div>' +
                '    <select class="form-control" id="cust-cat" style="width:auto;">' +
                '      <option value="all">All Categories</option>' +
                D.categories.map(function (c) {
                    return '<option value="' + C.esc(c.name) + '"' + (category === c.name ? " selected" : "") + ">" + C.esc(c.name) + "</option>";
                }).join("") +
                "    </select>" +
                "  </div>" +
                '  <button type="button" class="btn btn-secondary" id="cust-go-cart">' + global.ISMSIcons.get("cart") + "<span>View Cart (" + ctx.getCartCount() + ")</span></button>" +
                "</div>" +
                (activeProducts.length
                    ? '<div class="product-grid">' +
                      activeProducts.map(function (p) {
                          const stockBadge = p.stock === 0 ? "Out of Stock" : p.stock <= p.threshold ? "Low Stock" : "In Stock";
                          return (
                              '<article class="glass-panel product-card">' +
                              '  <div class="product-thumb">' + global.ISMSIcons.get("box") + '<span class="mono" style="font-size:0.74rem;">' + C.esc(p.sku) + "</span></div>" +
                              '  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">' +
                              '    <span style="font-size:var(--text-xs);color:var(--text-muted);font-weight:600;">' + C.esc(p.category) + "</span>" +
                              C.statusBadge(stockBadge) +
                              "  </div>" +
                              '  <h3 style="margin:0;font-size:var(--text-base);line-height:1.35;">' + C.esc(p.name) + "</h3>" +
                              '  <div style="font-size:var(--text-xs);color:var(--text-secondary);">Available stock: <strong>' + C.esc(p.stock) + "</strong></div>" +
                              '  <div style="margin-top:auto;display:flex;align-items:center;justify-content:space-between;gap:8px;padding-top:6px;">' +
                              '    <span class="product-price">' + C.formatCurrency(p.price) + "</span>" +
                              '    <div style="display:flex;gap:6px;">' +
                              '      <button type="button" class="btn btn-secondary btn-sm" data-prod-detail="' + p.id + '">Details</button>' +
                              '      <button type="button" class="btn btn-primary btn-sm" data-add-cart="' + p.id + '"' + (p.stock === 0 ? " disabled" : "") + ">Add</button>" +
                              "    </div>" +
                              "  </div>" +
                              "</article>"
                          );
                      }).join("") +
                      "</div>"
                    : C.emptyState("No Products Found", "Try another search keyword or category.", "box"));

            container.querySelector("#cust-search").addEventListener("input", function (e) {
                query = e.target.value.trim().toLowerCase();
                draw();
                const el = container.querySelector("#cust-search");
                el.focus();
                el.setSelectionRange(el.value.length, el.value.length);
            });
            container.querySelector("#cust-cat").addEventListener("change", function (e) { category = e.target.value; draw(); });
            container.querySelector("#cust-go-cart").addEventListener("click", function () { ctx.navigate("customer_cart"); });

            container.querySelectorAll("[data-prod-detail]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const p = D.products.find(function (x) { return x.id === Number(b.getAttribute("data-prod-detail")); });
                    if (!p) return;
                    C.openModal({
                        title: p.name,
                        bodyHtml:
                            '<div style="display:flex;flex-direction:column;gap:12px;">' +
                            '  <div style="display:flex;justify-content:space-between;align-items:center;"><span class="mono">' + C.esc(p.sku) + "</span>" + C.statusBadge(p.stock > 0 ? "In Stock" : "Out of Stock") + "</div>" +
                            '  <p style="margin:0;color:var(--text-secondary);line-height:1.55;">' + C.esc(p.description) + "</p>" +
                            '  <div class="details-row" style="display:flex;justify-content:space-between;padding:8px 0;border-top:1px solid var(--divider);"><span>Category</span><strong>' + C.esc(p.category) + "</strong></div>" +
                            '  <div class="details-row" style="display:flex;justify-content:space-between;padding:8px 0;border-top:1px solid var(--divider);"><span>Available Stock</span><strong>' + C.esc(p.stock) + " units</strong></div>" +
                            '  <div class="details-row" style="display:flex;justify-content:space-between;padding:8px 0;border-top:1px solid var(--divider);"><span>Unit Price</span><strong>' + C.formatCurrency(p.price) + "</strong></div>" +
                            "</div>",
                        footerHtml:
                            '<button type="button" class="btn btn-secondary" data-modal-close>Close</button>' +
                            '<button type="button" class="btn btn-primary" id="modal-add-cart"' + (p.stock === 0 ? " disabled" : "") + ">Add to Cart</button>",
                        onMount: function (_bd, ft, close) {
                            const addBtn = ft.querySelector("#modal-add-cart");
                            if (addBtn) {
                                addBtn.addEventListener("click", function () {
                                    ctx.addToCart(p);
                                    close();
                                    draw();
                                });
                            }
                        },
                    });
                });
            });

            container.querySelectorAll("[data-add-cart]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const p = D.products.find(function (x) { return x.id === Number(b.getAttribute("data-add-cart")); });
                    if (p) {
                        ctx.addToCart(p);
                        draw();
                    }
                });
            });
        }

        draw();
    }

    function renderCart(container, ctx) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        const cart = ctx.cart;
        const subtotal = cart.reduce(function (sum, item) { return sum + item.price * item.qty; }, 0);
        const shipping = D.defaultShippingCharge;
        const grandTotal = subtotal + shipping;

        container.innerHTML =
            C.previewNotice("Cart & Order Placement UI preview. Placing an order saves Pending Approval without deducting stock (Phase 5).") +
            '<div class="split-grid">' +
            '  <section class="glass-panel card">' +
            '    <div class="card-header"><div><h2 class="card-title">Your Cart</h2><p class="card-subtitle">Adjust quantities or remove items</p></div></div>' +
            (cart.length
                ? '<div class="table-wrap"><table class="data-table"><thead><tr><th>Product</th><th>Price</th><th>Qty</th><th>Line Total</th><th></th></tr></thead><tbody>' +
                  cart.map(function (it) {
                      return (
                          "<tr>" +
                          "<td><strong>" + C.esc(it.name) + '</strong><div class="mono" style="color:var(--text-muted);font-size:0.75rem;">' + C.esc(it.sku) + "</div></td>" +
                          "<td>" + C.formatCurrency(it.price) + "</td>" +
                          '<td><div style="display:inline-flex;align-items:center;gap:6px;">' +
                          '  <button type="button" class="btn btn-secondary btn-sm" data-cart-dec="' + it.productId + '">-</button>' +
                          "  <strong>" + C.esc(it.qty) + "</strong>" +
                          '  <button type="button" class="btn btn-secondary btn-sm" data-cart-inc="' + it.productId + '">+</button>' +
                          "</div></td>" +
                          "<td><strong>" + C.formatCurrency(it.price * it.qty) + "</strong></td>" +
                          '<td><button type="button" class="btn btn-danger-soft btn-sm" data-cart-del="' + it.productId + '">Remove</button></td>' +
                          "</tr>"
                      );
                  }).join("") +
                  "</tbody></table></div>"
                : C.emptyState("Cart Is Empty", "Browse active products to add items to your cart.", "cart")) +
            "  </section>" +
            '  <section class="glass-panel card">' +
            '    <div class="card-header"><div><h2 class="card-title">Delivery &amp; Summary</h2><p class="card-subtitle">Flat shipping charge: ' + C.formatCurrency(shipping) + "</p></div></div>" +
            '    <form id="checkout-form" novalidate style="display:flex;flex-direction:column;gap:12px;">' +
            '      <div class="form-field"><label class="form-label" for="chk-name">Recipient Name <span class="required-mark">*</span></label><input class="form-control" id="chk-name" value="' + C.esc(ctx.profile.displayName) + '" /><span class="field-error" id="err-chk-name"></span></div>' +
            '      <div class="form-field"><label class="form-label" for="chk-phone">Contact Phone <span class="required-mark">*</span></label><input class="form-control" id="chk-phone" value="' + C.esc(ctx.profile.phone || "") + '" /><span class="field-error" id="err-chk-phone"></span></div>' +
            '      <div class="form-field"><label class="form-label" for="chk-addr">Delivery Address <span class="required-mark">*</span></label><textarea class="form-control" id="chk-addr">' + C.esc(ctx.profile.address || "") + '</textarea><span class="field-error" id="err-chk-addr"></span></div>' +
            '      <div style="border-top:1px solid var(--divider);padding-top:12px;display:flex;flex-direction:column;gap:6px;font-size:var(--text-sm);">' +
            '        <div style="display:flex;justify-content:space-between;"><span>Subtotal</span><strong>' + C.formatCurrency(subtotal) + "</strong></div>" +
            '        <div style="display:flex;justify-content:space-between;"><span>Flat Shipping Charge</span><strong>' + C.formatCurrency(shipping) + "</strong></div>" +
            '        <div style="display:flex;justify-content:space-between;font-size:var(--text-lg);"><span>Grand Total</span><strong>' + C.formatCurrency(grandTotal) + "</strong></div>" +
            "      </div>" +
            '      <button type="submit" class="btn btn-primary" style="width:100%;"' + (!cart.length ? " disabled" : "") + ">Place Order Preview</button>" +
            "    </form>" +
            "  </section>" +
            "</div>";

        container.querySelectorAll("[data-cart-dec]").forEach(function (b) {
            b.addEventListener("click", function () { ctx.updateCartQty(Number(b.getAttribute("data-cart-dec")), -1); renderCart(container, ctx); });
        });
        container.querySelectorAll("[data-cart-inc]").forEach(function (b) {
            b.addEventListener("click", function () { ctx.updateCartQty(Number(b.getAttribute("data-cart-inc")), 1); renderCart(container, ctx); });
        });
        container.querySelectorAll("[data-cart-del]").forEach(function (b) {
            b.addEventListener("click", function () { ctx.removeFromCart(Number(b.getAttribute("data-cart-del"))); renderCart(container, ctx); });
        });
        container.querySelector("#checkout-form").addEventListener("submit", function (e) {
            e.preventDefault();
            const n = container.querySelector("#chk-name").value.trim();
            const p = container.querySelector("#chk-phone").value.trim();
            const a = container.querySelector("#chk-addr").value.trim();
            container.querySelector("#err-chk-name").textContent = n ? "" : "Recipient name is required.";
            container.querySelector("#err-chk-phone").textContent = p ? "" : "Contact phone is required.";
            container.querySelector("#err-chk-addr").textContent = a ? "" : "Delivery address is required.";
            if (n && p && a && cart.length) {
                C.showToast("Checkout Form Validated", "Real order placement with Pending Approval persists in Phase 5.", "info");
            }
        });
    }

    function renderMyOrders(container, ctx) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        const myOrders = D.orders.filter(function (o) { return o.customerName === ctx.profile.displayName; });

        container.innerHTML =
            C.previewNotice("Customer My Orders view (scoped strictly to the logged-in customer). Only Pending Approval orders can be cancelled.") +
            '<section class="glass-panel card"><div class="card-header"><div><h2 class="card-title">My Order History</h2><p class="card-subtitle">Orders placed by ' + C.esc(ctx.profile.displayName) + "</p></div></div>" +
            '<div class="table-wrap"><table class="data-table"><thead><tr><th>Order #</th><th>Placed On</th><th>Grand Total</th><th>Status</th><th>Actions</th></tr></thead><tbody>' +
            myOrders.map(function (o) {
                return (
                    "<tr>" +
                    '<td class="mono"><strong>' + C.esc(o.orderNumber) + "</strong></td>" +
                    "<td>" + C.esc(o.createdAt) + "</td>" +
                    "<td>" + C.formatCurrency(o.grandTotal) + "</td>" +
                    "<td>" + C.statusBadge(o.status) + "</td>" +
                    '<td><div style="display:flex;gap:6px;">' +
                    '  <button type="button" class="btn btn-secondary btn-sm" data-my-ord="' + o.id + '">View Items</button>' +
                    (o.status === "Pending Approval" ? '<button type="button" class="btn btn-danger-soft btn-sm" data-cancel-ord="' + o.id + '">Cancel</button>' : "") +
                    "</div></td></tr>"
                );
            }).join("") +
            "</tbody></table></div></section>";

        container.querySelectorAll("[data-my-ord]").forEach(function (b) {
            b.addEventListener("click", function () {
                const ord = myOrders.find(function (x) { return x.id === Number(b.getAttribute("data-my-ord")); });
                if (!ord) return;
                C.openModal({
                    title: "Order " + ord.orderNumber,
                    large: true,
                    bodyHtml:
                        '<div class="table-wrap"><table class="data-table"><thead><tr><th>SKU</th><th>Product</th><th>Price</th><th>Qty</th><th>Total</th></tr></thead><tbody>' +
                        ord.items.map(function (it) {
                            return '<tr><td class="mono">' + C.esc(it.sku) + "</td><td>" + C.esc(it.name) + "</td><td>" + C.formatCurrency(it.price) + "</td><td>" + C.esc(it.qty) + "</td><td>" + C.formatCurrency(it.total) + "</td></tr>";
                        }).join("") +
                        "</tbody></table></div>",
                });
            });
        });

        container.querySelectorAll("[data-cancel-ord]").forEach(function (b) {
            b.addEventListener("click", function () {
                const ord = myOrders.find(function (x) { return x.id === Number(b.getAttribute("data-cancel-ord")); });
                C.confirmDialog(
                    "Cancel Pending Order",
                    "Cancel order " + (ord ? ord.orderNumber : "") + "? Since it is still Pending Approval, no stock has been deducted.",
                    "Confirm Cancel Preview",
                    function () { C.showToast("Cancellation Previewed", "Order cancellation connects in Phase 5.", "info"); }
                );
            });
        });
    }

    function renderTrackOrder(container) {
        const C = global.ISMSComponents;
        const D = global.ISMSSampleData;
        let selected = D.shipments[0];

        function draw() {
            container.innerHTML =
                C.previewNotice("Customer Track Order timeline (manual shipment updates — no simulated GPS).") +
                '<div class="two-col-grid">' +
                '  <section class="glass-panel card">' +
                '    <div class="card-header"><div><h2 class="card-title">My Shipments</h2><p class="card-subtitle">Select a shipment to inspect its timeline</p></div></div>' +
                '    <div style="display:flex;flex-direction:column;gap:10px;">' +
                D.shipments.map(function (s) {
                    const activeStyle = selected && selected.id === s.id ? "border-color:var(--accent-primary);background:var(--accent-primary-soft);" : "";
                    return (
                        '<button type="button" class="glass-panel" style="padding:14px;text-align:left;cursor:pointer;display:flex;justify-content:space-between;align-items:center;color:var(--text-main);font-family:inherit;' + activeStyle + '" data-pick-ship="' + s.id + '">' +
                        '  <div><div class="mono" style="font-weight:700;">' + C.esc(s.trackingNumber) + '</div><div style="font-size:var(--text-xs);color:var(--text-muted);margin-top:2px;">Order ' + C.esc(s.orderNumber) + "</div></div>" +
                        C.statusBadge(s.status) +
                        "</button>"
                    );
                }).join("") +
                "    </div>" +
                "  </section>" +
                '  <section class="glass-panel card">' +
                '    <div class="card-header"><div><h2 class="card-title">' + C.esc(selected.trackingNumber) + '</h2><p class="card-subtitle">Delivering to ' + C.esc(selected.address) + "</p></div>" + C.statusBadge(selected.status) + "</div>" +
                C.timelineHtml(selected.events) +
                "  </section>" +
                "</div>";

            container.querySelectorAll("[data-pick-ship]").forEach(function (b) {
                b.addEventListener("click", function () {
                    const id = Number(b.getAttribute("data-pick-ship"));
                    selected = D.shipments.find(function (x) { return x.id === id; }) || selected;
                    draw();
                });
            });
        }

        draw();
    }

    function renderProfile(container, ctx) {
        const C = global.ISMSComponents;
        container.innerHTML =
            C.previewNotice("Customer Profile & Theme Preference view.") +
            '<section class="glass-panel card" style="max-width:680px;">' +
            '  <div class="card-header"><div><h2 class="card-title">My Profile</h2><p class="card-subtitle">Account details and display theme</p></div></div>' +
            '  <div class="form-grid">' +
            '    <div class="form-field"><label class="form-label">Full Name</label><input class="form-control" value="' + C.esc(ctx.profile.displayName) + '" readonly /></div>' +
            '    <div class="form-field"><label class="form-label">Role</label><input class="form-control" value="Customer" readonly /></div>' +
            '    <div class="form-field"><label class="form-label">Phone</label><input class="form-control" value="' + C.esc(ctx.profile.phone || "") + '" readonly /></div>' +
            '    <div class="form-field"><label class="form-label">Email</label><input class="form-control" value="' + C.esc(ctx.profile.email || "") + '" readonly /></div>' +
            '    <div class="form-field full-span"><label class="form-label">Default Delivery Address</label><input class="form-control" value="' + C.esc(ctx.profile.address || "") + '" readonly /></div>' +
            "  </div>" +
            '  <div style="margin-top:18px;display:flex;gap:10px;align-items:center;">' +
            '    <span style="font-size:var(--text-sm);font-weight:600;">Theme:</span>' +
            '    <button type="button" class="btn ' + (ctx.theme === "light" ? "btn-primary" : "btn-secondary") + ' btn-sm" data-prof-theme="light">Light</button>' +
            '    <button type="button" class="btn ' + (ctx.theme === "dark" ? "btn-primary" : "btn-secondary") + ' btn-sm" data-prof-theme="dark">Dark</button>' +
            "  </div>" +
            "</section>";

        container.querySelectorAll("[data-prof-theme]").forEach(function (b) {
            b.addEventListener("click", function () { ctx.setTheme(b.getAttribute("data-prof-theme")); });
        });
    }

    global.ISMSScreensCustomer = { render: renderCustomerScreen };
})(window);
