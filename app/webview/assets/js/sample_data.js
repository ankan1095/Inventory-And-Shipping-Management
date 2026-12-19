(function (global) {
    "use strict";

    // Phase 2 Sample Display Data only — no database or business persistence yet.
    global.ISMSSampleData = {
        currency: "₹",
        defaultShippingCharge: 0.0,
        defaultLowStockThreshold: 10,

        roleProfiles: {
            admin: {
                key: "admin",
                label: "Admin",
                displayName: "Ankan Sen",
                initials: "AS",
                permissions: ["*"],
            },
            inventory_staff: {
                key: "inventory_staff",
                label: "Inventory Staff",
                displayName: "Riya Das",
                initials: "RD",
                permissions: ["dashboard", "products", "categories", "inventory", "suppliers"],
            },
            shipping_staff: {
                key: "shipping_staff",
                label: "Shipping Staff",
                displayName: "Arjun Roy",
                initials: "AR",
                permissions: ["dashboard", "orders", "shipping"],
            },
            customer: {
                key: "customer",
                label: "Customer",
                displayName: "Priya Mehta",
                initials: "PM",
                email: "priya.mehta@local.demo",
                phone: "+91 98300 41290",
                address: "42 Park Street, Kolkata 700016",
                permissions: ["customer_home", "customer_cart", "customer_orders", "customer_track", "customer_profile"],
            },
        },

        categories: [
            { id: 1, name: "Shipping Boxes", description: "Corrugated cartons and protective mailers", active: true, productCount: 3 },
            { id: 2, name: "Packaging Tape & Seals", description: "Tamper-evident tapes, strapping, and seals", active: true, productCount: 2 },
            { id: 3, name: "Barcode & Thermal Labels", description: "Shipping labels and thermal ribbon rolls", active: true, productCount: 2 },
            { id: 4, name: "Electronics & Scanners", description: "Warehouse handheld scanners and scales", active: true, productCount: 1 },
        ],

        suppliers: [
            { id: 1, name: "Bengal PackWorks Pvt Ltd", contact: "S. Chatterjee", phone: "+91 98311 22010", email: "orders@bengalpack.demo", address: "Howrah Industrial Estate, WB", active: true },
            { id: 2, name: "Metro Thermal Supplies", contact: "N. Kulkarni", phone: "+91 98204 77812", email: "sales@metrothermal.demo", address: "Andheri East, Mumbai", active: true },
            { id: 3, name: "Apex Warehouse Hardware", contact: "V. Nair", phone: "+91 98450 63109", email: "support@apexhardware.demo", address: "Peenya Phase 2, Bengaluru", active: true },
        ],

        products: [
            { id: 101, sku: "BOX-COR-M12", name: "Heavy-Duty 5-Ply Shipping Box (Medium)", category: "Shipping Boxes", supplier: "Bengal PackWorks Pvt Ltd", price: 68.0, stock: 145, threshold: 25, active: true, description: "Durable 5-ply corrugated carton ideal for 3-8 kg parcel dispatch." },
            { id: 102, sku: "BOX-COR-L18", name: "Heavy-Duty 5-Ply Shipping Box (Large)", category: "Shipping Boxes", supplier: "Bengal PackWorks Pvt Ltd", price: 112.0, stock: 18, threshold: 20, active: true, description: "Reinforced large carton with moisture-resistant kraft liner." },
            { id: 103, sku: "MAIL-BUB-50", name: "Kraft Bubble Mailer Pack (50 pcs)", category: "Shipping Boxes", supplier: "Bengal PackWorks Pvt Ltd", price: 420.0, stock: 42, threshold: 10, active: true, description: "Self-sealing cushioned envelopes for fragile small items." },
            { id: 104, sku: "TAPE-TMP-48", name: "Tamper-Evident Security Tape (48mm)", category: "Packaging Tape & Seals", supplier: "Bengal PackWorks Pvt Ltd", price: 185.0, stock: 7, threshold: 15, active: true, description: "Leaves void pattern on removal for secure carton sealing." },
            { id: 105, sku: "WRAP-STR-18", name: "Industrial Stretch Film Roll (18 inch)", category: "Packaging Tape & Seals", supplier: "Bengal PackWorks Pvt Ltd", price: 540.0, stock: 26, threshold: 10, active: true, description: "High-puncture LLDPE pallet wrap roll, 300m length." },
            { id: 106, sku: "LBL-THM-4X6", name: "Direct Thermal Shipping Labels (4x6, 500)", category: "Barcode & Thermal Labels", supplier: "Metro Thermal Supplies", price: 295.0, stock: 64, threshold: 15, active: true, description: "Perforated smudge-proof thermal labels compatible with desktop printers." },
            { id: 107, sku: "LBL-FRG-250", name: "Handle With Care Sticker Roll (250 pcs)", category: "Barcode & Thermal Labels", supplier: "Metro Thermal Supplies", price: 140.0, stock: 0, threshold: 10, active: true, description: "High-visibility matte red warning labels for fragile parcels." },
            { id: 108, sku: "SCN-USB-2D", name: "Wired 2D USB Barcode Scanner", category: "Electronics & Scanners", supplier: "Apex Warehouse Hardware", price: 2450.0, stock: 9, threshold: 5, active: true, description: "Plug-and-play 1D/2D QR and SKU scanner for dispatch desks." },
            { id: 109, sku: "BOX-OLD-S06", name: "Legacy 3-Ply Small Carton (Discontinued)", category: "Shipping Boxes", supplier: "Bengal PackWorks Pvt Ltd", price: 32.0, stock: 4, threshold: 10, active: false, description: "Deactivated SKU retained for historical order integrity." },
        ],

        stockMovements: [
            { id: "MOV-901", product: "Heavy-Duty 5-Ply Shipping Box (Medium)", sku: "BOX-COR-M12", type: "IN", qty: 100, prev: 45, next: 145, reason: "Supplier restock PO-412", actor: "Ankan Sen (Admin)", time: "2026-12-08 10:15" },
            { id: "MOV-902", product: "Tamper-Evident Security Tape (48mm)", sku: "TAPE-TMP-48", type: "OUT", qty: 12, prev: 19, next: 7, reason: "Order ORD-2026-1041 approval deduction", actor: "Ankan Sen (Admin)", time: "2026-12-08 11:40" },
            { id: "MOV-903", product: "Handle With Care Sticker Roll (250 pcs)", sku: "LBL-FRG-250", type: "ADJUSTMENT", qty: -3, prev: 3, next: 0, reason: "Damaged rolls removed during audit", actor: "Riya Das (Inventory Staff)", time: "2026-12-07 17:05" },
        ],

        orders: [
            {
                id: 1,
                orderNumber: "ORD-2026-1045",
                customerName: "Priya Mehta",
                createdAt: "2026-12-08 15:20",
                status: "Pending Approval",
                subtotal: 1300.0,
                shippingCharge: 0.0,
                grandTotal: 1300.0,
                recipient: "Priya Mehta",
                address: "42 Park Street, Kolkata 700016",
                phone: "+91 98300 41290",
                items: [
                    { sku: "BOX-COR-M12", name: "Heavy-Duty 5-Ply Shipping Box (Medium)", price: 68.0, qty: 10, total: 680.0 },
                    { sku: "LBL-THM-4X6", name: "Direct Thermal Shipping Labels (4x6, 500)", price: 295.0, qty: 2, total: 590.0 },
                    { sku: "BOX-OLD-S06", name: "Sample Packing Slip Pouch", price: 30.0, qty: 1, total: 30.0 },
                ],
                rejectionReason: null,
            },
            {
                id: 2,
                orderNumber: "ORD-2026-1044",
                customerName: "Karan Verma",
                createdAt: "2026-12-08 13:05",
                status: "Pending Approval",
                subtotal: 2450.0,
                shippingCharge: 0.0,
                grandTotal: 2450.0,
                recipient: "Karan Verma",
                address: "18 Salt Lake Sector V, Kolkata 700091",
                phone: "+91 98745 10922",
                items: [
                    { sku: "SCN-USB-2D", name: "Wired 2D USB Barcode Scanner", price: 2450.0, qty: 1, total: 2450.0 },
                ],
                rejectionReason: null,
            },
            {
                id: 3,
                orderNumber: "ORD-2026-1041",
                customerName: "Priya Mehta",
                createdAt: "2026-12-07 16:40",
                status: "Approved",
                subtotal: 1500.0,
                shippingCharge: 0.0,
                grandTotal: 1500.0,
                recipient: "Priya Mehta",
                address: "42 Park Street, Kolkata 700016",
                phone: "+91 98300 41290",
                items: [
                    { sku: "MAIL-BUB-50", name: "Kraft Bubble Mailer Pack (50 pcs)", price: 420.0, qty: 2, total: 840.0 },
                    { sku: "WRAP-STR-18", name: "Industrial Stretch Film Roll (18 inch)", price: 540.0, qty: 1, total: 540.0 },
                    { sku: "TAPE-TMP-48", name: "Tamper-Evident Security Tape (48mm)", price: 120.0, qty: 1, total: 120.0 },
                ],
                rejectionReason: null,
            },
            {
                id: 4,
                orderNumber: "ORD-2026-1038",
                customerName: "Priya Mehta",
                createdAt: "2026-12-05 11:12",
                status: "Completed",
                subtotal: 885.0,
                shippingCharge: 0.0,
                grandTotal: 885.0,
                recipient: "Priya Mehta",
                address: "42 Park Street, Kolkata 700016",
                phone: "+91 98300 41290",
                items: [
                    { sku: "LBL-THM-4X6", name: "Direct Thermal Shipping Labels (4x6, 500)", price: 295.0, qty: 3, total: 885.0 },
                ],
                rejectionReason: null,
            },
            {
                id: 5,
                orderNumber: "ORD-2026-1035",
                customerName: "Sneha Iyer",
                createdAt: "2026-12-04 09:50",
                status: "Rejected",
                subtotal: 1400.0,
                shippingCharge: 0.0,
                grandTotal: 1400.0,
                recipient: "Sneha Iyer",
                address: "9 Ballygunge Circular Rd, Kolkata 700019",
                phone: "+91 98302 55411",
                items: [
                    { sku: "LBL-FRG-250", name: "Handle With Care Sticker Roll (250 pcs)", price: 140.0, qty: 10, total: 1400.0 },
                ],
                rejectionReason: "Requested SKU currently out of stock; awaiting supplier restock.",
            },
        ],

        shipments: [
            {
                id: 1,
                trackingNumber: "TRK-2026-88412",
                orderNumber: "ORD-2026-1041",
                customerName: "Priya Mehta",
                recipient: "Priya Mehta",
                address: "42 Park Street, Kolkata 700016",
                phone: "+91 98300 41290",
                shippingCharge: 0.0,
                status: "Out for Delivery",
                updatedAt: "2026-12-08 09:30",
                events: [
                    { status: "Out for Delivery", note: "Dispatched with local delivery van #4", actor: "Arjun Roy (Shipping Staff)", time: "2026-12-08 09:30" },
                    { status: "Shipped", note: "Departed central warehouse hub", actor: "Arjun Roy (Shipping Staff)", time: "2026-12-07 19:45" },
                    { status: "Packed", note: "Carton sealed and shipping label affixed", actor: "Arjun Roy (Shipping Staff)", time: "2026-12-07 17:30" },
                    { status: "Shipment Created", note: "Auto-created upon Admin order approval", actor: "Ankan Sen (Admin)", time: "2026-12-07 16:52" },
                ],
            },
            {
                id: 2,
                trackingNumber: "TRK-2026-88390",
                orderNumber: "ORD-2026-1038",
                customerName: "Priya Mehta",
                recipient: "Priya Mehta",
                address: "42 Park Street, Kolkata 700016",
                phone: "+91 98300 41290",
                shippingCharge: 0.0,
                status: "Delivered",
                updatedAt: "2026-12-06 14:15",
                events: [
                    { status: "Delivered", note: "Signed and received at reception", actor: "Ankan Sen (Admin)", time: "2026-12-06 14:15" },
                    { status: "Out for Delivery", note: "Assigned to morning route", actor: "Arjun Roy (Shipping Staff)", time: "2026-12-06 09:10" },
                    { status: "Shipped", note: "Loaded onto dispatch vehicle", actor: "Arjun Roy (Shipping Staff)", time: "2026-12-05 18:20" },
                    { status: "Packed", note: "Verified 3 thermal label rolls", actor: "Arjun Roy (Shipping Staff)", time: "2026-12-05 15:00" },
                    { status: "Shipment Created", note: "Auto-created upon Admin order approval", actor: "Ankan Sen (Admin)", time: "2026-12-05 11:40" },
                ],
            },
        ],

        customers: [
            { id: 1, name: "Priya Mehta", username: "priya.mehta", phone: "+91 98300 41290", email: "priya.mehta@local.demo", ordersCount: 3, status: "Active" },
            { id: 2, name: "Karan Verma", username: "karan.verma", phone: "+91 98745 10922", email: "karan.v@local.demo", ordersCount: 1, status: "Active" },
            { id: 3, name: "Sneha Iyer", username: "sneha.iyer", phone: "+91 98302 55411", email: "sneha.i@local.demo", ordersCount: 1, status: "Active" },
        ],

        staffMembers: [
            { id: 1, name: "Ankan Sen", username: "admin", role: "Admin", status: "Active", permissions: ["Full System Access"] },
            { id: 2, name: "Riya Das", username: "riya.inv", role: "Inventory Staff", status: "Active", permissions: ["View Products", "Manage Products", "Manage Categories", "Update Stock"] },
            { id: 3, name: "Arjun Roy", username: "arjun.ship", role: "Shipping Staff", status: "Active", permissions: ["View Orders", "View Shipments", "Update Shipment Status"] },
        ],

        notifications: [
            { id: 1, title: "2 Orders Pending Approval", detail: "ORD-2026-1045 and ORD-2026-1044 are awaiting Admin review.", time: "5m ago" },
            { id: 2, title: "Low Stock Warning", detail: "TAPE-TMP-48 has 7 units left (threshold: 15).", time: "28m ago" },
            { id: 3, title: "Out of Stock Alert", detail: "LBL-FRG-250 reached 0 units.", time: "1h ago" },
        ],

        initialCart: [
            { productId: 101, sku: "BOX-COR-M12", name: "Heavy-Duty 5-Ply Shipping Box (Medium)", price: 68.0, qty: 5, maxStock: 145 },
            { productId: 106, sku: "LBL-THM-4X6", name: "Direct Thermal Shipping Labels (4x6, 500)", price: 295.0, qty: 1, maxStock: 64 },
        ],
    };
})(window);
