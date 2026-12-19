(function (global) {
    "use strict";

    const ADMIN_NAV = [
        { section: "Overview", items: [{ id: "dashboard", label: "Dashboard", icon: "dashboard" }] },
        {
            section: "Catalog & Stock",
            items: [
                { id: "products", label: "Products", icon: "box" },
                { id: "categories", label: "Categories", icon: "tag" },
                { id: "inventory", label: "Inventory", icon: "warehouse" },
                { id: "suppliers", label: "Suppliers", icon: "supplier" },
            ],
        },
        {
            section: "Fulfilment",
            items: [
                { id: "orders", label: "Orders", icon: "orders", badgeKey: "pendingOrders" },
                { id: "shipping", label: "Shipping", icon: "truck" },
            ],
        },
        {
            section: "Administration",
            items: [
                { id: "customers", label: "Customers", icon: "users" },
                { id: "staff", label: "Staff & Roles", icon: "shield" },
                { id: "reports", label: "Reports", icon: "chart" },
                { id: "settings", label: "Settings", icon: "settings" },
            ],
        },
    ];

    const CUSTOMER_NAV = [
        {
            section: "Shop & Track",
            items: [
                { id: "customer_home", label: "Home / Products", icon: "box" },
                { id: "customer_cart", label: "Cart", icon: "cart", badgeKey: "cartCount" },
                { id: "customer_orders", label: "My Orders", icon: "orders" },
                { id: "customer_track", label: "Track Order", icon: "mapPin" },
                { id: "customer_profile", label: "My Profile", icon: "user" },
            ],
        },
    ];

    const PAGE_TITLES = {
        dashboard: "Dashboard",
        products: "Products",
        categories: "Categories",
        inventory: "Inventory & Stock",
        suppliers: "Suppliers",
        orders: "Orders",
        shipping: "Shipping",
        customers: "Customers",
        staff: "Staff & Roles",
        reports: "Reports",
        settings: "Settings",
        customer_home: "Home / Products",
        customer_cart: "Shopping Cart",
        customer_orders: "My Orders",
        customer_track: "Track Order",
        customer_profile: "My Profile",
    };

    const state = {
        bridge: null,
        theme: "light",
        sidebarCollapsed: false,
        needsAdminSetup: true,
        isAuthenticated: false,
        authenticatedUser: null,
        activeRole: null,
        activeRoute: "dashboard",
        authTab: null,
        notificationsOpen: false,
        cart: JSON.parse(JSON.stringify(global.ISMSSampleData.initialCart)),
        liveCartCount: 0,
        livePendingOrdersCount: 0,
        bridgeState: {
            connected: false,
            badgeText: "Connecting to Python Bridge...",
            pythonVersion: "Checking...",
            qtVersion: "Checking...",
            offlineStatus: "Offline Local Only",
            architecture: "PySide6 + Qt WebEngine",
        },
    };

    function parseJson(raw) {
        try {
            return JSON.parse(raw);
        } catch (_err) {
            return { success: false, error: "Invalid bridge response." };
        }
    }

    function applyThemeToDom(theme) {
        state.theme = theme === "dark" ? "dark" : "light";
        document.documentElement.setAttribute("data-theme", state.theme);
        window.__ismsTheme = state.theme;
    }

    function setTheme(theme) {
        const next = theme === "dark" ? "dark" : "light";
        applyThemeToDom(next);
        renderApp();
        if (state.bridge && typeof state.bridge.set_theme === "function") {
            state.bridge.set_theme(next, function (raw) {
                const res = parseJson(raw);
                if (!res.success) {
                    global.ISMSComponents.showToast("Theme Error", res.error || "Unable to save theme.", "error");
                }
            });
        }
    }

    function toggleTheme() {
        setTheme(state.theme === "dark" ? "light" : "dark");
    }

    function toggleSidebar() {
        state.sidebarCollapsed = !state.sidebarCollapsed;
        renderApp();
        if (state.bridge && typeof state.bridge.set_sidebar_collapsed === "function") {
            state.bridge.set_sidebar_collapsed(state.sidebarCollapsed, function () {});
        }
    }

    function roleKeyFromName(roleName) {
        if (roleName === "Admin") return "admin";
        if (roleName === "Inventory Staff") return "inventory_staff";
        if (roleName === "Shipping Staff") return "shipping_staff";
        if (roleName === "Customer") return "customer";
        return "staff";
    }

    function getActiveProfile() {
        if (state.isAuthenticated && state.authenticatedUser) {
            const u = state.authenticatedUser;
            return {
                key: roleKeyFromName(u.role_name),
                label: u.role_name,
                displayName: u.full_name,
                initials: u.initials,
                phone: u.phone || "",
                email: u.email || "",
                address: u.address || "",
                permissions: u.allowed_routes || [],
            };
        }
        return state.activeRole ? global.ISMSSampleData.roleProfiles[state.activeRole] : null;
    }

    function getNavSectionsForProfile(profile) {
        if (profile.key === "customer") {
            if (!state.isAuthenticated) return CUSTOMER_NAV;
            return CUSTOMER_NAV.map(function (group) {
                return {
                    section: group.section,
                    items: group.items.filter(function (item) {
                        return profile.permissions.indexOf(item.id) >= 0;
                    }),
                };
            }).filter(function (group) { return group.items.length > 0; });
        }

        if (profile.key === "admin" && !state.isAuthenticated) {
            return ADMIN_NAV;
        }

        return ADMIN_NAV.map(function (group) {
            return {
                section: group.section,
                items: group.items.filter(function (item) {
                    return profile.permissions.indexOf(item.id) >= 0;
                }),
            };
        }).filter(function (group) {
            return group.items.length > 0;
        });
    }

    function enterRolePreview(roleKey) {
        const profile = global.ISMSSampleData.roleProfiles[roleKey] || global.ISMSSampleData.roleProfiles.admin;
        state.isAuthenticated = false;
        state.authenticatedUser = null;
        state.activeRole = profile.key;
        state.activeRoute = profile.key === "customer" ? "customer_home" : "dashboard";
        state.notificationsOpen = false;
        renderApp();
    }

    function applyAuthSuccess(authData) {
        state.needsAdminSetup = Boolean(authData.needs_admin_setup);
        state.isAuthenticated = Boolean(authData.authenticated && authData.user);
        state.authenticatedUser = authData.user || null;
        if (state.isAuthenticated && state.authenticatedUser) {
            const routes = state.authenticatedUser.allowed_routes || [];
            state.activeRole = roleKeyFromName(state.authenticatedUser.role_name);
            state.activeRoute = routes.length ? routes[0] : "dashboard";
            refreshAuthenticatedBadges();
        } else {
            state.activeRole = null;
            state.liveCartCount = 0;
            state.livePendingOrdersCount = 0;
        }
        state.authTab = null;
        state.notificationsOpen = false;
        renderApp();
    }

    function refreshAuthenticatedBadges() {
        if (!state.bridge || !state.isAuthenticated || !state.authenticatedUser) return;
        const perms = state.authenticatedUser.permissions || [];
        if (state.authenticatedUser.role_name === "Customer") {
            state.bridge.get_cart(function (raw) {
                const res = parseJson(raw);
                if (res.success && res.data) {
                    state.liveCartCount = Number(res.data.total_items || 0);
                    renderShellChrome();
                }
            });
        } else if (perms.indexOf("orders.view") >= 0) {
            state.bridge.get_order_summary(function (raw) {
                const res = parseJson(raw);
                if (res.success && res.data) {
                    state.livePendingOrdersCount = Number(res.data.pending_orders || 0);
                    renderShellChrome();
                }
            });
        }
    }

    function setupInitialAdmin(payload, callback) {
        if (!state.bridge) return;
        state.bridge.setup_initial_admin(JSON.stringify(payload), function (raw) {
            const res = parseJson(raw);
            if (res.success && res.data) {
                applyAuthSuccess(res.data);
                global.ISMSComponents.showToast("Admin Created", "Initial Admin account configured and signed in.", "success");
            }
            if (typeof callback === "function") callback(res);
        });
    }

    function registerCustomer(payload, callback) {
        if (!state.bridge) return;
        state.bridge.register_customer(JSON.stringify(payload), function (raw) {
            const res = parseJson(raw);
            if (res.success && res.data) {
                applyAuthSuccess(res.data);
                global.ISMSComponents.showToast("Welcome", "Customer account created.", "success");
            }
            if (typeof callback === "function") callback(res);
        });
    }

    function login(username, password, callback) {
        if (!state.bridge) return;
        state.bridge.login(username, password, function (raw) {
            const res = parseJson(raw);
            if (res.success && res.data) {
                applyAuthSuccess(res.data);
                global.ISMSComponents.showToast("Signed In", "Welcome back, " + res.data.user.full_name + ".", "success");
            }
            if (typeof callback === "function") callback(res);
        });
    }

    function logoutToAuth() {
        state.notificationsOpen = false;
        if (state.isAuthenticated && state.bridge && typeof state.bridge.logout === "function") {
            state.bridge.logout(function (raw) {
                const res = parseJson(raw);
                if (res.success && res.data) {
                    applyAuthSuccess(res.data);
                } else {
                    state.isAuthenticated = false;
                    state.authenticatedUser = null;
                    state.activeRole = null;
                    renderApp();
                }
                global.ISMSComponents.showToast("Signed Out", "Your session has been cleared.", "info");
            });
            return;
        }
        state.isAuthenticated = false;
        state.authenticatedUser = null;
        state.activeRole = null;
        renderApp();
        global.ISMSComponents.showToast("Signed Out", "Returned to login view.", "info");
    }

    function navigate(route) {
        const profile = getActiveProfile();
        if (!profile) return;
        const allowedSections = getNavSectionsForProfile(profile);
        const allowedIds = [];
        allowedSections.forEach(function (g) {
            g.items.forEach(function (it) { allowedIds.push(it.id); });
        });
        if (allowedIds.indexOf(route) < 0) {
            global.ISMSComponents.showToast("Access Restricted", "That module is not permitted for the active role.", "warning");
            return;
        }
        state.activeRoute = route;
        state.notificationsOpen = false;
        renderApp();
    }

    function getCartCount() {
        if (state.isAuthenticated) {
            return state.liveCartCount;
        }
        return state.cart.reduce(function (sum, item) { return sum + item.qty; }, 0);
    }

    function addToCart(productOrId, qtyArg, cb) {
        if (state.isAuthenticated) {
            const productId = typeof productOrId === "object" ? productOrId.id : Number(productOrId);
            const quantity = Number(qtyArg || 1);
            state.bridge.add_to_cart(productId, quantity, function (raw) {
                const res = parseJson(raw);
                if (res.success && res.data) {
                    state.liveCartCount = Number(res.data.total_items || 0);
                    renderShellChrome();
                    global.ISMSComponents.showToast("Added to Cart", "Saved to your persistent cart.", "success");
                } else {
                    global.ISMSComponents.showToast("Cart Notice", res.error || "Unable to add item.", "warning");
                }
                if (typeof cb === "function") cb(res);
            });
            return;
        }
        const product = productOrId;
        const existing = state.cart.find(function (c) { return c.productId === product.id; });
        if (existing) {
            if (existing.qty < product.stock) existing.qty += 1;
        } else {
            state.cart.push({
                productId: product.id,
                sku: product.sku,
                name: product.name,
                price: product.price,
                qty: 1,
                maxStock: product.stock,
            });
        }
        renderShellChrome();
        global.ISMSComponents.showToast("Added to Cart (Preview)", product.name, "success");
    }

    function updateCartQty(productId, delta) {
        const item = state.cart.find(function (c) { return c.productId === productId; });
        if (!item) return;
        item.qty += delta;
        if (item.qty <= 0) {
            removeFromCart(productId);
        } else {
            renderShellChrome();
        }
    }

    function removeFromCart(productId) {
        state.cart = state.cart.filter(function (c) { return c.productId !== productId; });
        renderShellChrome();
    }

    function getBadgeValue(key) {
        if (key === "pendingOrders") {
            if (state.isAuthenticated) return state.livePendingOrdersCount;
            return global.ISMSSampleData.orders.filter(function (o) { return o.status === "Pending Approval"; }).length;
        }
        if (key === "cartCount") {
            return getCartCount();
        }
        return 0;
    }

    function buildContext() {
        const userPerms = (state.isAuthenticated && state.authenticatedUser && state.authenticatedUser.permissions) || [];
        return {
            theme: state.theme,
            authTab: state.authTab,
            needsAdminSetup: state.needsAdminSetup,
            isAuthenticated: state.isAuthenticated,
            authenticatedUser: state.authenticatedUser,
            hasPermission: function (permKey) {
                return userPerms.indexOf(permKey) >= 0;
            },
            bridgeState: state.bridgeState,
            profile: getActiveProfile(),
            cart: state.cart,
            setTheme: setTheme,
            toggleTheme: toggleTheme,
            setAuthTab: function (tab) { state.authTab = tab; },
            setupInitialAdmin: setupInitialAdmin,
            registerCustomer: registerCustomer,
            login: login,
            enterRolePreview: enterRolePreview,
            navigate: navigate,
            refreshBridgeStatus: refreshBridgeStatus,
            getCartCount: getCartCount,
            addToCart: addToCart,
            updateCartQty: updateCartQty,
            removeFromCart: removeFromCart,
            listStaffManagementData: function (cb) {
                state.bridge.list_staff_management_data(function (raw) { cb(parseJson(raw)); });
            },
            createStaffUser: function (payload, cb) {
                state.bridge.create_staff_user(JSON.stringify(payload), function (raw) { cb(parseJson(raw)); });
            },
            setUserActive: function (userId, isActive, cb) {
                state.bridge.set_user_active(userId, isActive, function (raw) { cb(parseJson(raw)); });
            },
            updateRolePermissions: function (roleId, keys, cb) {
                state.bridge.update_role_permissions(roleId, JSON.stringify(keys), function (raw) { cb(parseJson(raw)); });
            },
            listCustomers: function (cb) {
                state.bridge.list_customers(function (raw) { cb(parseJson(raw)); });
            },
            listCategories: function (includeInactive, search, cb) {
                state.bridge.list_categories(Boolean(includeInactive), String(search || ""), function (raw) { cb(parseJson(raw)); });
            },
            saveCategory: function (payload, cb) {
                state.bridge.save_category(JSON.stringify(payload), function (raw) { cb(parseJson(raw)); });
            },
            setCategoryActive: function (id, isActive, cb) {
                state.bridge.set_category_active(Number(id), Boolean(isActive), function (raw) { cb(parseJson(raw)); });
            },
            listSuppliers: function (includeInactive, search, cb) {
                state.bridge.list_suppliers(Boolean(includeInactive), String(search || ""), function (raw) { cb(parseJson(raw)); });
            },
            saveSupplier: function (payload, cb) {
                state.bridge.save_supplier(JSON.stringify(payload), function (raw) { cb(parseJson(raw)); });
            },
            setSupplierActive: function (id, isActive, cb) {
                state.bridge.set_supplier_active(Number(id), Boolean(isActive), function (raw) { cb(parseJson(raw)); });
            },
            listProducts: function (filters, cb) {
                state.bridge.list_products(JSON.stringify(filters || {}), function (raw) { cb(parseJson(raw)); });
            },
            saveProduct: function (payload, cb) {
                state.bridge.save_product(JSON.stringify(payload), function (raw) { cb(parseJson(raw)); });
            },
            setProductActive: function (id, isActive, cb) {
                state.bridge.set_product_active(Number(id), Boolean(isActive), function (raw) { cb(parseJson(raw)); });
            },
            recordStockMovement: function (payload, cb) {
                state.bridge.record_stock_movement(JSON.stringify(payload), function (raw) { cb(parseJson(raw)); });
            },
            listStockMovements: function (filters, cb) {
                state.bridge.list_stock_movements(JSON.stringify(filters || {}), function (raw) { cb(parseJson(raw)); });
            },
            getInventorySummary: function (cb) {
                state.bridge.get_inventory_summary(function (raw) { cb(parseJson(raw)); });
            },
            listCatalogue: function (filters, cb) {
                state.bridge.list_catalogue(JSON.stringify(filters || {}), function (raw) { cb(parseJson(raw)); });
            },
            refreshCart: function (cb) {
                state.bridge.get_cart(function (raw) {
                    const res = parseJson(raw);
                    if (res.success && res.data) {
                        state.liveCartCount = Number(res.data.total_items || 0);
                        renderShellChrome();
                    }
                    if (typeof cb === "function") cb(res);
                });
            },
            updateCartItem: function (productId, quantity, cb) {
                state.bridge.update_cart_item(Number(productId), Number(quantity), function (raw) {
                    const res = parseJson(raw);
                    if (res.success && res.data) {
                        state.liveCartCount = Number(res.data.total_items || 0);
                        renderShellChrome();
                    }
                    if (typeof cb === "function") cb(res);
                });
            },
            removeCartItem: function (productId, cb) {
                state.bridge.remove_from_cart(Number(productId), function (raw) {
                    const res = parseJson(raw);
                    if (res.success && res.data) {
                        state.liveCartCount = Number(res.data.total_items || 0);
                        renderShellChrome();
                    }
                    if (typeof cb === "function") cb(res);
                });
            },
            placeOrder: function (addressData, cb) {
                state.bridge.place_order(JSON.stringify(addressData || {}), function (raw) {
                    const res = parseJson(raw);
                    if (res.success) {
                        state.liveCartCount = 0;
                        renderShellChrome();
                    }
                    if (typeof cb === "function") cb(res);
                });
            },
            listMyOrders: function (cb) {
                state.bridge.list_my_orders(function (raw) { cb(parseJson(raw)); });
            },
            cancelMyOrder: function (orderId, cb) {
                state.bridge.cancel_my_order(Number(orderId), function (raw) { cb(parseJson(raw)); });
            },
            listOrders: function (filters, cb) {
                state.bridge.list_orders(JSON.stringify(filters || {}), function (raw) { cb(parseJson(raw)); });
            },
            reviewOrder: function (orderId, decision, reason, cb) {
                state.bridge.review_order(Number(orderId), String(decision || ""), String(reason || ""), function (raw) {
                    const res = parseJson(raw);
                    if (res.success) refreshAuthenticatedBadges();
                    if (typeof cb === "function") cb(res);
                });
            },
            getOrderSummary: function (cb) {
                state.bridge.get_order_summary(function (raw) { cb(parseJson(raw)); });
            },
            getShippingChargeSetting: function (cb) {
                state.bridge.get_shipping_charge_setting(function (raw) { cb(parseJson(raw)); });
            },
            updateShippingChargeSetting: function (amount, cb) {
                state.bridge.update_shipping_charge_setting(Number(amount), function (raw) { cb(parseJson(raw)); });
            },
            listShipments: function (filters, cb) {
                state.bridge.list_shipments(JSON.stringify(filters || {}), function (raw) { cb(parseJson(raw)); });
            },
            updateShipmentStatus: function (shipmentId, status, note, cb) {
                state.bridge.update_shipment_status(Number(shipmentId), String(status || ""), String(note || ""), function (raw) { cb(parseJson(raw)); });
            },
            getShippingSummary: function (cb) {
                state.bridge.get_shipping_summary(function (raw) { cb(parseJson(raw)); });
            },
            listMyShipments: function (search, cb) {
                state.bridge.list_my_shipments(String(search || ""), function (raw) { cb(parseJson(raw)); });
            },
            getInventoryReport: function (filters, cb) {
                state.bridge.get_inventory_report(JSON.stringify(filters || {}), function (raw) { cb(parseJson(raw)); });
            },
            getOrdersReport: function (filters, cb) {
                state.bridge.get_orders_report(JSON.stringify(filters || {}), function (raw) { cb(parseJson(raw)); });
            },
            getShippingReport: function (filters, cb) {
                state.bridge.get_shipping_report(JSON.stringify(filters || {}), function (raw) { cb(parseJson(raw)); });
            },
            exportReportPdf: function (reportType, filters, useSaveDialog, cb) {
                state.bridge.export_report_pdf(String(reportType || ""), JSON.stringify(filters || {}), Boolean(useSaveDialog), function (raw) { cb(parseJson(raw)); });
            },
            listAuditLogs: function (filters, cb) {
                state.bridge.list_audit_logs(JSON.stringify(filters || {}), function (raw) { cb(parseJson(raw)); });
            },
            createBackup: function (cb) {
                state.bridge.create_backup(function (raw) { cb(parseJson(raw)); });
            },
            listBackups: function (cb) {
                state.bridge.list_backups(function (raw) { cb(parseJson(raw)); });
            },
            restoreBackup: function (backupPath, cb) {
                state.bridge.restore_backup(String(backupPath || ""), function (raw) { cb(parseJson(raw)); });
            },
            restoreBackupDialog: function (cb) {
                state.bridge.restore_backup_dialog(function (raw) { cb(parseJson(raw)); });
            },
        };
    }

    function renderShellChrome() {
        const profile = getActiveProfile();
        if (!profile) return;
        const cartBadge = document.querySelector("[data-nav-badge='cartCount']");
        if (cartBadge) {
            const count = getCartCount();
            cartBadge.textContent = String(count);
            cartBadge.style.display = count > 0 ? "inline-block" : "none";
        }
        const ordBadge = document.querySelector("[data-nav-badge='pendingOrders']");
        if (ordBadge) {
            const pending = getBadgeValue("pendingOrders");
            ordBadge.textContent = String(pending);
            ordBadge.style.display = pending > 0 ? "inline-block" : "none";
        }
    }

    function renderApp() {
        const root = document.getElementById("app-root");
        const C = global.ISMSComponents;
        const I = global.ISMSIcons;
        const ctx = buildContext();

        if (!ctx.profile) {
            global.ISMSScreensAuth.render(root, ctx);
            return;
        }

        const profile = ctx.profile;
        const navSections = getNavSectionsForProfile(profile);
        const pageTitle = PAGE_TITLES[state.activeRoute] || "Workspace";
        const themeIcon = state.theme === "dark" ? I.get("sun") : I.get("moon");
        const notifs = global.ISMSSampleData.notifications;

        const modePill = state.isAuthenticated
            ? '<span class="badge badge-success"><span class="badge-dot" aria-hidden="true"></span>Authenticated</span>'
            : '<span class="preview-pill">UI Preview Mode</span>';

        const previewRoleSwitcher = state.isAuthenticated
            ? ""
            : '<div class="role-switcher">' +
              '  <label for="topbar-role-select" style="font-size:var(--text-xs);color:var(--text-muted);font-weight:600;">Role:</label>' +
              '  <select id="topbar-role-select" class="form-control role-switcher-select" aria-label="Switch UI preview role">' +
              '    <option value="admin"' + (profile.key === "admin" ? " selected" : "") + ">Admin</option>" +
              '    <option value="inventory_staff"' + (profile.key === "inventory_staff" ? " selected" : "") + ">Staff: Inventory</option>" +
              '    <option value="shipping_staff"' + (profile.key === "shipping_staff" ? " selected" : "") + ">Staff: Shipping</option>" +
              '    <option value="customer"' + (profile.key === "customer" ? " selected" : "") + ">Customer</option>" +
              "  </select>" +
              "</div>";

        root.innerHTML =
            '<div class="desktop-shell ' + (state.sidebarCollapsed ? "is-collapsed" : "") + '" data-active-role="' + C.esc(profile.key) + '">' +
            '  <aside class="sidebar" aria-label="Role navigation">' +
            '    <div class="sidebar-brand">' +
            '      <div class="brand-lockup">' +
            '        <div class="brand-mark" aria-hidden="true">IS</div>' +
            '        <div class="brand-text"><span class="brand-name">ISMS Desktop</span><span class="brand-role">' + C.esc(profile.label) + " Panel</span></div>" +
            "      </div>" +
            '      <button type="button" class="btn btn-subtle btn-icon" id="btn-collapse-sidebar" aria-label="Toggle sidebar">' + I.get("menu") + "</button>" +
            "    </div>" +
            '    <nav class="sidebar-nav">' +
            navSections.map(function (group) {
                return (
                    '<div class="nav-section-title">' + C.esc(group.section) + "</div>" +
                    group.items.map(function (it) {
                        const active = state.activeRoute === it.id ? " is-active" : "";
                        const badgeCount = it.badgeKey ? getBadgeValue(it.badgeKey) : 0;
                        const badgeHtml = it.badgeKey
                            ? '<span class="nav-badge" data-nav-badge="' + C.esc(it.badgeKey) + '" style="' + (badgeCount > 0 ? "" : "display:none;") + '">' + C.esc(badgeCount) + "</span>"
                            : "";
                        return (
                            '<button type="button" class="nav-item' + active + '" data-route="' + C.esc(it.id) + '">' +
                            I.get(it.icon) +
                            '<span class="nav-label">' + C.esc(it.label) + "</span>" +
                            badgeHtml +
                            "</button>"
                        );
                    }).join("")
                );
            }).join("") +
            "    </nav>" +
            '    <div class="sidebar-footer">' +
            '      <button type="button" class="nav-item" id="btn-sidebar-logout">' + I.get("logout") + '<span class="nav-label">Logout</span></button>' +
            "    </div>" +
            "  </aside>" +
            '  <div class="shell-main">' +
            '    <header class="topbar">' +
            '      <div class="topbar-left">' +
            '        <h1 class="page-heading" id="shell-page-title">' + C.esc(pageTitle) + "</h1>" +
            modePill +
            "      </div>" +
            '      <div class="topbar-right">' +
            previewRoleSwitcher +
            '        <div class="popover-anchor">' +
            '          <button type="button" class="btn btn-secondary btn-icon" id="btn-notifications" aria-label="Notifications">' +
            I.get("bell") +
            '            <span class="notif-dot" aria-hidden="true"></span>' +
            "          </button>" +
            '          <div class="glass-panel-strong popover-panel" id="notif-popover"' + (state.notificationsOpen ? "" : " hidden") + ">" +
            '            <div style="font-size:var(--text-xs);font-weight:700;padding:4px 8px 8px;border-bottom:1px solid var(--divider);">Notifications (Sample)</div>' +
            notifs.map(function (n) {
                return '<div class="notif-item"><strong>' + C.esc(n.title) + '</strong><div style="color:var(--text-secondary);margin-top:2px;">' + C.esc(n.detail) + '</div><div style="color:var(--text-muted);margin-top:2px;">' + C.esc(n.time) + "</div></div>";
            }).join("") +
            "          </div>" +
            "        </div>" +
            '        <button type="button" class="btn btn-secondary btn-icon" id="btn-theme-toggle" aria-label="Toggle Light or Dark Theme" title="Toggle Theme">' + themeIcon + "</button>" +
            '        <div class="profile-chip">' +
            '          <span class="avatar-circle">' + C.esc(profile.initials) + "</span>" +
            '          <div class="profile-meta"><span class="profile-name">' + C.esc(profile.displayName) + '</span><span class="profile-role">' + C.esc(profile.label) + "</span></div>" +
            "        </div>" +
            '        <button type="button" class="btn btn-subtle btn-sm" id="btn-topbar-logout">Logout</button>' +
            "      </div>" +
            "    </header>" +
            '    <main class="content-scroll"><div class="page-view" id="page-content"></div></main>' +
            "  </div>" +
            "</div>";

        root.querySelector("#btn-collapse-sidebar").addEventListener("click", toggleSidebar);
        root.querySelector("#btn-theme-toggle").addEventListener("click", toggleTheme);
        root.querySelector("#btn-sidebar-logout").addEventListener("click", logoutToAuth);
        root.querySelector("#btn-topbar-logout").addEventListener("click", logoutToAuth);

        const roleSelect = root.querySelector("#topbar-role-select");
        if (roleSelect) {
            roleSelect.addEventListener("change", function (e) {
                enterRolePreview(e.target.value);
            });
        }

        root.querySelector("#btn-notifications").addEventListener("click", function (e) {
            e.stopPropagation();
            state.notificationsOpen = !state.notificationsOpen;
            const pop = root.querySelector("#notif-popover");
            if (pop) pop.hidden = !state.notificationsOpen;
        });

        root.querySelectorAll("[data-route]").forEach(function (btn) {
            btn.addEventListener("click", function () {
                navigate(btn.getAttribute("data-route"));
            });
        });

        const pageContainer = root.querySelector("#page-content");
        if (profile.key === "customer") {
            global.ISMSScreensCustomer.render(pageContainer, state.activeRoute, ctx);
        } else {
            global.ISMSScreensAdmin.render(pageContainer, state.activeRoute, ctx);
        }
    }

    function refreshBridgeStatus() {
        if (!state.bridge) return;
        state.bridge.ping(function (rawPing) {
            const pingRes = parseJson(rawPing);
            if (pingRes.success && pingRes.data) {
                state.bridgeState.connected = true;
                state.bridgeState.badgeText = "Python Bridge Connected";
                state.bridgeState.pythonVersion = "Python " + pingRes.data.python_version;
                state.bridgeState.qtVersion = "Qt " + pingRes.data.qt_version;
                state.bridgeState.offlineStatus = pingRes.data.offline_only ? "Offline Local Only" : "Restricted";
            }
            state.bridge.get_app_info(function (rawInfo) {
                const infoRes = parseJson(rawInfo);
                if (infoRes.success && infoRes.data) {
                    state.bridgeState.architecture = infoRes.data.architecture;
                }
                if (!getActiveProfile()) renderApp();
            });
        });
    }

    function initApp() {
        renderApp();

        document.addEventListener("keydown", function (e) {
            if (e.key === "Escape") {
                global.ISMSComponents.closeModal();
                if (state.notificationsOpen) {
                    state.notificationsOpen = false;
                    const pop = document.getElementById("notif-popover");
                    if (pop) pop.hidden = true;
                }
            }
        });

        document.addEventListener("click", function (e) {
            if (state.notificationsOpen) {
                const pop = document.getElementById("notif-popover");
                const btn = document.getElementById("btn-notifications");
                if (pop && !pop.contains(e.target) && btn && !btn.contains(e.target)) {
                    state.notificationsOpen = false;
                    pop.hidden = true;
                }
            }
        });

        if (typeof QWebChannel === "undefined" || typeof qt === "undefined" || !qt.webChannelTransport) {
            state.bridgeState.badgeText = "Qt WebChannel Transport Missing";
            renderApp();
            return;
        }

        new QWebChannel(qt.webChannelTransport, function (channel) {
            state.bridge = channel.objects.appBridge;
            window.__ismsBridgeReady = true;

            state.bridge.get_ui_preferences(function (rawPrefs) {
                const prefsRes = parseJson(rawPrefs);
                if (prefsRes.success && prefsRes.data) {
                    applyThemeToDom(prefsRes.data.theme);
                    state.sidebarCollapsed = Boolean(prefsRes.data.sidebar_collapsed);
                }

                state.bridge.get_auth_state(function (rawAuth) {
                    const authRes = parseJson(rawAuth);
                    if (authRes.success && authRes.data) {
                        state.needsAdminSetup = Boolean(authRes.data.needs_admin_setup);
                        state.isAuthenticated = Boolean(authRes.data.authenticated && authRes.data.user);
                        state.authenticatedUser = authRes.data.user || null;
                    }
                    window.__ismsUiReady = true;
                    refreshBridgeStatus();
                    renderApp();
                });
            });
        });
    }

    global.ISMSApp = {
        setTheme: setTheme,
        toggleTheme: toggleTheme,
        enterRolePreview: enterRolePreview,
        navigate: navigate,
        logout: logoutToAuth,
        getState: function () {
            return {
                theme: state.theme,
                isAuthenticated: state.isAuthenticated,
                needsAdminSetup: state.needsAdminSetup,
                activeRole: state.activeRole,
                activeRoute: state.activeRoute,
                sidebarCollapsed: state.sidebarCollapsed,
            };
        },
    };

    document.addEventListener("DOMContentLoaded", initApp);
})(window);
