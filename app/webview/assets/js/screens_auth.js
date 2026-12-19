(function (global) {
    "use strict";

    function renderAuthScreen(container, ctx) {
        const C = global.ISMSComponents;
        const I = global.ISMSIcons;
        let activeTab = ctx.authTab || (ctx.needsAdminSetup ? "setup" : "login");
        let authError = "";

        function render() {
            const bridge = ctx.bridgeState || {};
            const themeIcon = ctx.theme === "dark" ? I.get("sun") : I.get("moon");
            const themeLabel = ctx.theme === "dark" ? "Light Mode" : "Dark Mode";

            container.innerHTML =
                '<div class="auth-viewport">' +
                '  <div class="auth-shell">' +
                '    <section class="glass-panel auth-showcase">' +
                "      <div>" +
                '        <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:20px;">' +
                '          <div class="brand-lockup">' +
                '            <div class="brand-mark" aria-hidden="true">IS</div>' +
                "            <div>" +
                '              <div style="font-size:var(--text-xs);font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:var(--accent-primary);">Offline Desktop Suite</div>' +
                '              <h1 id="app-title" style="margin:2px 0 0 0;font-size:1.35rem;line-height:1.2;">Inventory &amp; Shipping Management System</h1>' +
                "            </div>" +
                "          </div>" +
                '          <button type="button" class="btn btn-secondary btn-sm" id="auth-theme-toggle" aria-label="Toggle Light or Dark Theme">' +
                themeIcon +
                "<span>" + C.esc(themeLabel) + "</span>" +
                "</button>" +
                "        </div>" +
                '        <p style="margin:0 0 18px 0;color:var(--text-secondary);line-height:1.6;">' +
                "          Single-computer local desktop system for product catalogue, stock movements, customer order approvals, and manual shipment status tracking." +
                "        </p>" +
                '        <div style="display:flex;flex-direction:column;gap:8px;font-size:var(--text-xs);color:var(--text-secondary);">' +
                '          <div><strong style="color:var(--text-main);">Admin:</strong> Manages products, inventory, order approvals, shipments, staff roles, and reports.</div>' +
                '          <div><strong style="color:var(--text-main);">Staff:</strong> Accesses only the modules permitted by Admin-assigned roles.</div>' +
                '          <div><strong style="color:var(--text-main);">Customer:</strong> Browses active products, places orders, and tracks own shipments.</div>' +
                "        </div>" +
                "      </div>" +
                '      <div class="runtime-strip" aria-label="Desktop runtime status">' +
                '        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">' +
                '          <span id="bridge-badge" class="badge ' + (bridge.connected ? "badge-success" : "badge-warning") + '">' +
                '            <span class="badge-dot" aria-hidden="true"></span>' +
                '            <span id="bridge-badge-text">' + C.esc(bridge.badgeText || "Connecting to Python Bridge...") + "</span>" +
                "          </span>" +
                '          <button type="button" id="recheck-btn" class="btn btn-subtle btn-sm">Verify Bridge</button>' +
                "        </div>" +
                '        <div class="runtime-grid">' +
                '          <div><span style="color:var(--text-muted);">Python:</span> <strong id="python-version">' + C.esc(bridge.pythonVersion || "Checking...") + "</strong></div>" +
                '          <div><span style="color:var(--text-muted);">WebView:</span> <strong id="qt-version">' + C.esc(bridge.qtVersion || "Checking...") + "</strong></div>" +
                '          <div><span style="color:var(--text-muted);">Network:</span> <strong id="offline-status">' + C.esc(bridge.offlineStatus || "Offline Local Only") + "</strong></div>" +
                '          <div><span style="color:var(--text-muted);">Stack:</span> <strong id="architecture-value">' + C.esc(bridge.architecture || "PySide6 + Qt WebEngine") + "</strong></div>" +
                "        </div>" +
                "      </div>" +
                "    </section>" +
                '    <section class="glass-panel-strong auth-card" aria-label="Authentication">' +
                '      <div class="tab-strip" role="tablist">' +
                '        <button type="button" role="tab" class="tab-btn ' + (activeTab === "login" ? "is-active" : "") + '" data-auth-tab="login">Sign In</button>' +
                '        <button type="button" role="tab" class="tab-btn ' + (activeTab === "register" ? "is-active" : "") + '" data-auth-tab="register">Customer Sign Up</button>' +
                '        <button type="button" role="tab" class="tab-btn ' + (activeTab === "setup" ? "is-active" : "") + '" data-auth-tab="setup">First-Run Setup</button>' +
                "      </div>" +
                (authError ? '<div class="notice-banner notice-error" id="auth-error-banner" role="alert"><span>' + C.esc(authError) + "</span></div>" : "") +
                '      <div id="auth-tab-body"></div>' +
                "    </section>" +
                "  </div>" +
                "</div>";

            bindShowcaseEvents();
            renderTabBody();
        }

        function bindShowcaseEvents() {
            const themeBtn = container.querySelector("#auth-theme-toggle");
            if (themeBtn) {
                themeBtn.addEventListener("click", function () {
                    ctx.toggleTheme();
                });
            }

            const recheckBtn = container.querySelector("#recheck-btn");
            if (recheckBtn) {
                recheckBtn.addEventListener("click", function () {
                    ctx.refreshBridgeStatus();
                });
            }

            container.querySelectorAll("[data-auth-tab]").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    activeTab = btn.getAttribute("data-auth-tab");
                    authError = "";
                    ctx.setAuthTab(activeTab);
                    render();
                });
            });
        }

        function setSubmitLoading(btn, loading, idleText) {
            if (!btn) return;
            btn.disabled = loading;
            btn.classList.toggle("is-loading", loading);
            btn.innerHTML = loading
                ? '<span class="btn-spinner" aria-hidden="true"></span><span>Processing...</span>'
                : C.esc(idleText);
        }

        function renderTabBody() {
            const body = container.querySelector("#auth-tab-body");
            if (!body) return;

            if (activeTab === "login") {
                body.innerHTML =
                    '<div><h2 style="margin:0;font-size:var(--text-xl);">Sign in to Workspace</h2><p class="card-subtitle">Authenticate with your local SQLite account.</p></div>' +
                    (ctx.needsAdminSetup
                        ? '<div class="notice-banner notice-warning"><span>No Admin account exists yet. Complete <strong>First-Run Setup</strong> first.</span></div>'
                        : "") +
                    '<form id="login-form" novalidate style="display:flex;flex-direction:column;gap:14px;">' +
                    '  <div class="form-field">' +
                    '    <label class="form-label" for="login-username">Username <span class="required-mark">*</span></label>' +
                    '    <input class="form-control" id="login-username" type="text" autocomplete="username" placeholder="Enter your username" required />' +
                    '    <span class="field-error" id="err-login-username"></span>' +
                    "  </div>" +
                    '  <div class="form-field">' +
                    '    <label class="form-label" for="login-password">Password <span class="required-mark">*</span></label>' +
                    '    <input class="form-control" id="login-password" type="password" autocomplete="current-password" placeholder="Enter your password" required />' +
                    '    <span class="field-error" id="err-login-password"></span>' +
                    "  </div>" +
                    '  <button type="submit" id="btn-login-submit" class="btn btn-primary" style="width:100%;">Sign In</button>' +
                    "</form>";

                const form = body.querySelector("#login-form");
                form.addEventListener("submit", function (e) {
                    e.preventDefault();
                    const user = body.querySelector("#login-username").value.trim();
                    const pass = body.querySelector("#login-password").value;
                    body.querySelector("#err-login-username").textContent = user ? "" : "Username is required.";
                    body.querySelector("#err-login-password").textContent = pass ? "" : "Password is required.";
                    if (!user || !pass) return;

                    const btn = body.querySelector("#btn-login-submit");
                    setSubmitLoading(btn, true, "Sign In");
                    ctx.login(user, pass, function (res) {
                        setSubmitLoading(btn, false, "Sign In");
                        if (!res.success) {
                            authError = res.error || "Sign-in failed.";
                            render();
                        }
                    });
                });
                return;
            }

            if (activeTab === "register") {
                body.innerHTML =
                    '<div><h2 style="margin:0;font-size:var(--text-xl);">Customer Self-Registration</h2><p class="card-subtitle">New accounts automatically receive the Customer role. Staff accounts are created only by Admin.</p></div>' +
                    '<form id="register-form" novalidate style="display:flex;flex-direction:column;gap:12px;">' +
                    '  <div class="form-grid">' +
                    '    <div class="form-field"><label class="form-label" for="reg-name">Full Name <span class="required-mark">*</span></label><input class="form-control" id="reg-name" placeholder="Priya Mehta" /><span class="field-error" id="err-reg-name"></span></div>' +
                    '    <div class="form-field"><label class="form-label" for="reg-user">Username <span class="required-mark">*</span></label><input class="form-control" id="reg-user" placeholder="priya.mehta" /><span class="field-error" id="err-reg-user"></span></div>' +
                    '    <div class="form-field"><label class="form-label" for="reg-phone">Phone <span class="required-mark">*</span></label><input class="form-control" id="reg-phone" placeholder="+91 98300 41290" /><span class="field-error" id="err-reg-phone"></span></div>' +
                    '    <div class="form-field"><label class="form-label" for="reg-email">Email</label><input class="form-control" id="reg-email" type="email" placeholder="priya@example.com" /><span class="field-error"></span></div>' +
                    '    <div class="form-field full-span"><label class="form-label" for="reg-addr">Delivery Address <span class="required-mark">*</span></label><input class="form-control" id="reg-addr" placeholder="42 Park Street, Kolkata 700016" /><span class="field-error" id="err-reg-addr"></span></div>' +
                    '    <div class="form-field"><label class="form-label" for="reg-pass">Password <span class="required-mark">*</span></label><input class="form-control" id="reg-pass" type="password" placeholder="Min 8 characters" /><span class="field-error" id="err-reg-pass"></span></div>' +
                    '    <div class="form-field"><label class="form-label" for="reg-pass2">Confirm Password <span class="required-mark">*</span></label><input class="form-control" id="reg-pass2" type="password" placeholder="Repeat password" /><span class="field-error" id="err-reg-pass2"></span></div>' +
                    "  </div>" +
                    '  <button type="submit" id="btn-register-submit" class="btn btn-primary" style="width:100%;">Create Customer Account</button>' +
                    "</form>";

                body.querySelector("#register-form").addEventListener("submit", function (e) {
                    e.preventDefault();
                    const name = body.querySelector("#reg-name").value.trim();
                    const user = body.querySelector("#reg-user").value.trim();
                    const phone = body.querySelector("#reg-phone").value.trim();
                    const email = body.querySelector("#reg-email").value.trim();
                    const addr = body.querySelector("#reg-addr").value.trim();
                    const p1 = body.querySelector("#reg-pass").value;
                    const p2 = body.querySelector("#reg-pass2").value;

                    body.querySelector("#err-reg-name").textContent = name ? "" : "Full name is required.";
                    body.querySelector("#err-reg-user").textContent = user ? "" : "Username is required.";
                    body.querySelector("#err-reg-phone").textContent = phone ? "" : "Phone number is required.";
                    body.querySelector("#err-reg-addr").textContent = addr ? "" : "Address is required.";
                    body.querySelector("#err-reg-pass").textContent = p1.length >= 8 ? "" : "Use at least 8 characters.";
                    body.querySelector("#err-reg-pass2").textContent = p1 === p2 && p2 ? "" : "Passwords must match.";

                    if (!(name && user && phone && addr && p1.length >= 8 && p1 === p2)) return;

                    const btn = body.querySelector("#btn-register-submit");
                    setSubmitLoading(btn, true, "Create Customer Account");
                    ctx.registerCustomer(
                        {
                            full_name: name,
                            username: user,
                            phone: phone,
                            email: email,
                            address: addr,
                            password: p1,
                        },
                        function (res) {
                            setSubmitLoading(btn, false, "Create Customer Account");
                            if (!res.success) {
                                authError = res.error || "Registration failed.";
                                render();
                            }
                        }
                    );
                });
                return;
            }

            if (!ctx.needsAdminSetup) {
                body.innerHTML =
                    '<div><h2 style="margin:0;font-size:var(--text-xl);">First-Run Admin Setup</h2><p class="card-subtitle">Initial administrator setup status.</p></div>' +
                    '<div class="notice-banner notice-info"><span>An initial Admin account is already configured in the database. Please use <strong>Sign In</strong> to access the system.</span></div>' +
                    '<button type="button" class="btn btn-primary" id="btn-go-signin">Go to Sign In</button>';
                body.querySelector("#btn-go-signin").addEventListener("click", function () {
                    activeTab = "login";
                    ctx.setAuthTab("login");
                    render();
                });
                return;
            }

            body.innerHTML =
                '<div><h2 style="margin:0;font-size:var(--text-xl);">First-Run Admin Setup</h2><p class="card-subtitle">Create the initial Administrator account securely. No default password exists.</p></div>' +
                '<form id="setup-form" novalidate style="display:flex;flex-direction:column;gap:12px;">' +
                '  <div class="form-field"><label class="form-label" for="adm-name">Admin Full Name <span class="required-mark">*</span></label><input class="form-control" id="adm-name" placeholder="Ankan Sen" /><span class="field-error" id="err-adm-name"></span></div>' +
                '  <div class="form-field"><label class="form-label" for="adm-user">Admin Username <span class="required-mark">*</span></label><input class="form-control" id="adm-user" placeholder="admin" /><span class="field-error" id="err-adm-user"></span></div>' +
                '  <div class="form-grid">' +
                '    <div class="form-field"><label class="form-label" for="adm-pass">Password <span class="required-mark">*</span></label><input class="form-control" id="adm-pass" type="password" placeholder="Min 8 characters" /><span class="field-error" id="err-adm-pass"></span></div>' +
                '    <div class="form-field"><label class="form-label" for="adm-pass2">Confirm Password <span class="required-mark">*</span></label><input class="form-control" id="adm-pass2" type="password" placeholder="Repeat password" /><span class="field-error" id="err-adm-pass2"></span></div>' +
                "  </div>" +
                '  <button type="submit" id="btn-setup-submit" class="btn btn-primary" style="width:100%;">Create Initial Admin Account</button>' +
                "</form>";

            body.querySelector("#setup-form").addEventListener("submit", function (e) {
                e.preventDefault();
                const name = body.querySelector("#adm-name").value.trim();
                const user = body.querySelector("#adm-user").value.trim();
                const p1 = body.querySelector("#adm-pass").value;
                const p2 = body.querySelector("#adm-pass2").value;

                body.querySelector("#err-adm-name").textContent = name ? "" : "Full name is required.";
                body.querySelector("#err-adm-user").textContent = user ? "" : "Username is required.";
                body.querySelector("#err-adm-pass").textContent = p1.length >= 8 ? "" : "Use at least 8 characters.";
                body.querySelector("#err-adm-pass2").textContent = p1 === p2 && p2 ? "" : "Passwords must match.";

                if (!(name && user && p1.length >= 8 && p1 === p2)) return;

                const btn = body.querySelector("#btn-setup-submit");
                setSubmitLoading(btn, true, "Create Initial Admin Account");
                ctx.setupInitialAdmin(
                    {
                        full_name: name,
                        username: user,
                        password: p1,
                    },
                    function (res) {
                        setSubmitLoading(btn, false, "Create Initial Admin Account");
                        if (!res.success) {
                            authError = res.error || "Admin setup failed.";
                            render();
                        }
                    }
                );
            });
        }

        render();
    }

    global.ISMSScreensAuth = { render: renderAuthScreen };
})(window);
