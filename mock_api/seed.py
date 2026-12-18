# mock_api/seed.py
from sqlmodel import Session, select
from mock_api.models import UserTable, ProductTable, OrderTable, OrderItemTable, TransactionTable, TicketTable


def seed_initial_data(session: Session):
    """Seed sample data into SQLite if tables are empty."""

    # Seed Users if missing
    if not session.exec(select(UserTable)).first():
        users_data = [
            UserTable(user_id="U00421", name="Nguyen Van An", email="van.an@gmail.com"),
            UserTable(user_id="U00876", name="Tran Thi Bich", email="bich.tran@gmail.com"),
            UserTable(user_id="U01133", name="Pham Duc Minh", email="duc.minh@outlook.com"),
            UserTable(user_id="U00654", name="Le Ngoc Linh", email="ngoc.linh@yahoo.com"),
            UserTable(user_id="U00312", name="Hoang Thanh Tung", email="thanh.tung@gmail.com"),
            UserTable(user_id="U01245", name="Vu Hoang Long", email="hoanglong.vu@gmail.com"),
            UserTable(user_id="U00519", name="Do Thi Thao", email="thaodt99@yahoo.com"),
            UserTable(user_id="U00922", name="Nguyen Minh Triet", email="triet.nm@fpt.edu.vn"),
            UserTable(user_id="U00288", name="Dang Hoang Yen", email="hoangyen.dang@gmail.com"),
        ]
        session.add_all(users_data)
        session.commit()

    # Seed Products (preserve existing stock/prices, backfill images and newly added catalog items)
    products_data = [
        ProductTable(product_id="PROD-001", name="Samsung Galaxy A55 5G", category="Mobile Phones", price_vnd=9490000, stock_quantity=15, description="6.6-inch Super AMOLED screen, Exynos 1480, 50MP camera.", warranty_months=12, image_url="/media/product-1.webp"),
        ProductTable(product_id="PROD-002", name="Logitech MX Master 3S", category="Computer Accessories", price_vnd=2190000, stock_quantity=30, description="Wireless performance ergonomic mouse with 8K DPI sensor.", warranty_months=12, image_url="/media/product-2.webp"),
        ProductTable(product_id="PROD-003", name="MacBook Air M3 13-inch", category="Laptops", price_vnd=28990000, stock_quantity=8, description="Apple M3 chip, 8GB RAM, 256GB SSD, Liquid Retina display.", warranty_months=12, image_url="/media/product-3.webp"),
        ProductTable(product_id="PROD-004", name="Sony WH-1000XM5 Headphones", category="Audio", price_vnd=7490000, stock_quantity=12, description="Industry-leading noise canceling wireless headphones.", warranty_months=12, image_url="/media/product-4.webp"),
        ProductTable(product_id="PROD-005", name="Xiaomi Smart Band 9", category="Wearables", price_vnd=890000, stock_quantity=50, description="1.62-inch AMOLED screen, 21-day battery life, health tracking.", warranty_months=12, image_url="/media/product-5.webp"),
        ProductTable(product_id="PROD-006", name="ASUS ROG Zephyrus G14", category="Laptops", price_vnd=34990000, stock_quantity=5, description="AMD Ryzen 9, RTX 4060, 16GB RAM, ROG Nebula Display.", warranty_months=24, image_url="/media/product-6.webp"),
        ProductTable(product_id="PROD-007", name="Keychron Q1 Pro Mechanical Keyboard", category="Computer Accessories", price_vnd=4500000, stock_quantity=20, description="QMK/VIA wireless custom mechanical keyboard, aluminum body.", warranty_months=12, image_url="/media/product-7.webp"),
        ProductTable(product_id="PROD-008", name="iPad Air M2 11-inch", category="Tablets", price_vnd=16990000, stock_quantity=10, description="Apple M2 chip, 11-inch Liquid Retina, Wi-Fi 128GB.", warranty_months=12, image_url="/media/product-8.webp"),
        ProductTable(product_id="PROD-009", name="Dell XPS 13 9340", category="Laptops", price_vnd=36990000, stock_quantity=6, description="Intel Core Ultra 7, 16GB RAM, 512GB SSD, 13.4-inch FHD+ InfinityEdge.", warranty_months=24),
        ProductTable(product_id="PROD-010", name="Lenovo ThinkPad X1 Carbon Gen 12", category="Laptops", price_vnd=42500000, stock_quantity=4, description="Intel Core Ultra 7, 32GB RAM, 1TB SSD, ultra-light carbon fiber chassis.", warranty_months=24),
        ProductTable(product_id="PROD-011", name="Acer Swift Go 14 OLED", category="Laptops", price_vnd=18990000, stock_quantity=11, description="Intel Core Ultra 5, 16GB RAM, 512GB SSD, 2.8K 90Hz OLED display.", warranty_months=24),
        ProductTable(product_id="PROD-012", name="HP Pavilion 15 Student Edition", category="Laptops", price_vnd=14490000, stock_quantity=14, description="AMD Ryzen 5, 16GB RAM, 512GB SSD, thin and light for office and study.", warranty_months=24),
        ProductTable(product_id="PROD-013", name="iPhone 16 Pro 256GB", category="Mobile Phones", price_vnd=31990000, stock_quantity=9, description="6.3-inch Super Retina XDR 120Hz, A18 Pro chip, titanium design, 48MP triple camera.", warranty_months=12),
        ProductTable(product_id="PROD-014", name="Samsung Galaxy S24 Ultra 256GB", category="Mobile Phones", price_vnd=27490000, stock_quantity=7, description="6.8-inch Dynamic AMOLED 2X, Snapdragon 8 Gen 3, built-in S Pen, 200MP camera.", warranty_months=12),
        ProductTable(product_id="PROD-015", name="Xiaomi Redmi Note 13 Pro 5G", category="Mobile Phones", price_vnd=7990000, stock_quantity=22, description="6.67-inch 1.5K AMOLED 120Hz, Snapdragon 7s Gen 2, 200MP OIS camera, 67W fast charge.", warranty_months=12),
        ProductTable(product_id="PROD-016", name="OPPO Reno12 5G", category="Mobile Phones", price_vnd=11990000, stock_quantity=0, description="6.7-inch curved AMOLED 120Hz, AI portrait camera, 80W SuperVOOC charging.", warranty_months=12),
        ProductTable(product_id="PROD-017", name="Samsung Galaxy Tab S9 FE", category="Tablets", price_vnd=9990000, stock_quantity=13, description="10.9-inch 90Hz display, IP68 water resistance, S Pen included in box.", warranty_months=12),
        ProductTable(product_id="PROD-018", name="Xiaomi Pad 6 256GB", category="Tablets", price_vnd=8490000, stock_quantity=16, description="11-inch 2.8K 144Hz display, Snapdragon 870, quad Dolby Atmos speakers.", warranty_months=12),
        ProductTable(product_id="PROD-019", name="iPad Pro M4 11-inch", category="Tablets", price_vnd=28990000, stock_quantity=4, description="Ultra Retina XDR Tandem OLED display, Apple M4 chip, Wi-Fi 256GB.", warranty_months=12),
        ProductTable(product_id="PROD-020", name="Apple AirPods Pro 2 USB-C", category="Audio", price_vnd=5990000, stock_quantity=18, description="Active Noise Cancellation, Adaptive Audio, H2 chip. Non-returnable once opened.", warranty_months=12),
        ProductTable(product_id="PROD-021", name="JBL Charge 5 Bluetooth Speaker", category="Audio", price_vnd=3690000, stock_quantity=25, description="Portable waterproof IP67 speaker, 20-hour playtime, built-in powerbank.", warranty_months=12),
        ProductTable(product_id="PROD-022", name="Sennheiser Momentum 4 Wireless", category="Audio", price_vnd=8290000, stock_quantity=0, description="Audiophile 42mm transducers, adaptive ANC, up to 60 hours battery life.", warranty_months=24),
        ProductTable(product_id="PROD-023", name="Apple Watch Series 10 42mm GPS", category="Wearables", price_vnd=10990000, stock_quantity=11, description="Thinnest Apple Watch, wide-angle OLED display, sleep apnea notifications.", warranty_months=12),
        ProductTable(product_id="PROD-024", name="Garmin Forerunner 265", category="Wearables", price_vnd=11690000, stock_quantity=8, description="AMOLED GPS running smartwatch, multi-band GNSS, training readiness metrics.", warranty_months=12),
        ProductTable(product_id="PROD-025", name="Anker PowerCore 24K 140W PowerBank", category="Computer Accessories", price_vnd=2490000, stock_quantity=28, description="24,000mAh portable charger with smart digital display and bi-directional 140W USB-C.", warranty_months=18),
        ProductTable(product_id="PROD-026", name="UGREEN Revodok Pro 9-in-1 USB-C Hub", category="Computer Accessories", price_vnd=890000, stock_quantity=35, description="4K 60Hz HDMI, 100W PD charging, 1Gbps Ethernet, SD/TF card reader.", warranty_months=12),
        ProductTable(product_id="PROD-027", name="Razer DeathAdder V3 Pro", category="Computer Accessories", price_vnd=3290000, stock_quantity=17, description="63g ultra-lightweight wireless esports mouse, Focus Pro 30K optical sensor.", warranty_months=24),
        ProductTable(product_id="PROD-028", name="Baseus 100W USB-C Braided Cable 2m", category="Computer Accessories", price_vnd=290000, stock_quantity=60, description="Durable nylon braided fast-charging USB-C cable with E-Marker chip.", warranty_months=6),
    ]
    changed_products = False
    for prod in products_data:
        existing = session.get(ProductTable, prod.product_id)
        if existing is None:
            session.add(prod)
            changed_products = True
        elif existing.image_url is None and prod.image_url is not None:
            existing.image_url = prod.image_url
            changed_products = True
    if changed_products:
        session.commit()

    # Seed Orders & Order Items if missing
    if not session.exec(select(OrderTable)).first():
        orders_data = [
            (
                OrderTable(
                    order_id="VN1024", customer="Nguyen Van An", user_id="U00421",
                    status="In Transit", payment="VNPay QR – Paid", order_date="2025-05-18",
                    estimated_delivery="2025-05-22", carrier="Giao Hang Nhanh (GHN)",
                    tracking_number="GHN-88291047", delivery_address="45 Hoang Quoc Viet, Cau Giay, Hanoi"
                ),
                [OrderItemTable(name="Samsung Galaxy A55 5G", quantity=1, price_vnd=9490000)]
            ),
            (
                OrderTable(
                    order_id="VN1025", customer="Tran Thi Bich", user_id="U00876",
                    status="Delivered", payment="Cash on Delivery – Paid", order_date="2025-05-15",
                    delivered_date="2025-05-17", carrier="Viettel Post", tracking_number="VTEL-44018833",
                    delivery_address="12 Le Van Luong, Thanh Xuan, Hanoi"
                ),
                [OrderItemTable(name="Logitech MX Master 3S", quantity=1, price_vnd=2190000)]
            ),
            (
                OrderTable(
                    order_id="VN1026", customer="Pham Duc Minh", user_id="U01133",
                    status="Pending Payment", payment="Internet Banking – Awaiting Confirmation",
                    order_date="2025-05-20", note="Payment not yet confirmed by bank. Order will auto-cancel after 24 hours if unpaid."
                ),
                [OrderItemTable(name="MacBook Air M3 13-inch", quantity=1, price_vnd=28990000)]
            ),
            (
                OrderTable(
                    order_id="VN1027", customer="Le Ngoc Linh", user_id="U00654",
                    status="Return Requested", payment="Credit Card", order_date="2025-05-19",
                    return_reason="R01 – Defective upon arrival (left ear cup no sound)",
                    return_status="Approved – Awaiting pickup", refund_method="Credit card reversal",
                    estimated_refund_date="2025-05-27"
                ),
                [OrderItemTable(name="Sony WH-1000XM5 Headphones", quantity=1, price_vnd=7490000)]
            ),
            (
                OrderTable(
                    order_id="VN1028", customer="Hoang Thanh Tung", user_id="U00312",
                    status="Cancelled", payment="MoMo Wallet", order_date="2025-05-19",
                    cancellation_reason="Customer requested cancellation within 1 hour of order",
                    refund_status="Refunded to MoMo wallet on 2025-05-19"
                ),
                [OrderItemTable(name="Xiaomi Smart Band 9", quantity=1, price_vnd=890000)]
            ),
            (
                OrderTable(
                    order_id="VN1029", customer="Vu Hoang Long", user_id="U01245",
                    status="Processing", payment="Credit Card (Visa) – Paid", order_date="2025-05-21",
                    estimated_delivery="2025-05-25", carrier="Ninja Van", tracking_number="NJV-99104822",
                    delivery_address="182 Dien Bien Phu, Ward 7, District 3, Ho Chi Minh City"
                ),
                [
                    OrderItemTable(name="ASUS ROG Zephyrus G14", quantity=1, price_vnd=34990000),
                    OrderItemTable(name="Razer DeathAdder V3 Pro", quantity=1, price_vnd=3290000)
                ]
            ),
            (
                OrderTable(
                    order_id="VN1030", customer="Do Thi Thao", user_id="U00519",
                    status="Delayed", payment="ShopeePay – Paid", order_date="2025-05-14",
                    estimated_delivery="2025-05-24", carrier="J&T Express", tracking_number="JT-77301982",
                    delivery_address="88 Le Loi, Hai Chau District, Da Nang",
                    note="Shipment held briefly at the Hanoi sorting hub due to weather delays."
                ),
                [OrderItemTable(name="Keychron Q1 Pro Mechanical Keyboard", quantity=1, price_vnd=4500000)]
            ),
            (
                OrderTable(
                    order_id="VN1031", customer="Nguyen Minh Triet", user_id="U00922",
                    status="Partially Refunded", payment="VNPay QR – Paid", order_date="2025-05-22",
                    delivery_address="Room 402, Block B, Sunrise City, District 7, Ho Chi Minh City",
                    note="Out of stock on Anker PowerBank; cables shipped successfully.",
                    refund_status="2,100,000 VND returned to source account on 2025-05-23"
                ),
                [
                    OrderItemTable(name="Anker PowerBank 24K", quantity=1, price_vnd=2100000),
                    OrderItemTable(name="Apple Lightning Cable 1m", quantity=2, price_vnd=490000)
                ]
            ),
            (
                OrderTable(
                    order_id="VN1032", customer="Dang Hoang Yen", user_id="U00288",
                    status="Shipped", payment="Techcombank Financing / Installment – Approved",
                    order_date="2025-05-22", estimated_delivery="2025-05-26",
                    carrier="Giao Hang Tiet Kiem (GHTK)", tracking_number="GHTK-552019482",
                    delivery_address="54 Tran Hung Dao, Ninh Kieu District, Can Tho"
                ),
                [OrderItemTable(name="iPad Air M2 11-inch", quantity=1, price_vnd=16990000)]
            ),
        ]

        for order_obj, items in orders_data:
            session.add(order_obj)
            for item in items:
                item.order_id = order_obj.order_id
                session.add(item)
        session.commit()

    # Seed Transactions if missing
    if not session.exec(select(TransactionTable)).first():
        transactions_data = [
            TransactionTable(
                transaction_id="TXN-20250518-00421", user_id="U00421", amount_vnd=9490000,
                payment_method="VNPay QR", status="Success", timestamp="2025-05-18 14:32:07",
                linked_order="VN1024", bank_reference="VCB-REF-7731029"
            ),
            TransactionTable(
                transaction_id="TXN-20250520-01133", user_id="U01133", amount_vnd=28990000,
                payment_method="Internet Banking (Techcombank)", status="Pending",
                timestamp="2025-05-20 09:15:44", linked_order="VN1026", note="Awaiting bank confirmation webhook"
            ),
            TransactionTable(
                transaction_id="TXN-20250515-00876", user_id="U00876", amount_vnd=2190000,
                payment_method="Cash on Delivery", status="Collected by Driver",
                timestamp="2025-05-17 16:48:00", linked_order="VN1025"
            ),
            TransactionTable(
                transaction_id="TXN-20250519-00312", user_id="U00312", amount_vnd=890000,
                payment_method="MoMo", status="Refunded", timestamp="2025-05-19 10:02:33",
                linked_order="VN1028", note="Refunded on 2025-05-19 10:55:10"
            ),
            TransactionTable(
                transaction_id="TXN-20250521-01245", user_id="U01245", amount_vnd=38280000,
                payment_method="Credit Card (Visa/VNPay Gate)", status="Success",
                timestamp="2025-05-21 19:45:12", linked_order="VN1029", bank_reference="VCB-REF-9982415"
            ),
            TransactionTable(
                transaction_id="TXN-20250514-00519", user_id="U00519", amount_vnd=4500000,
                payment_method="ShopeePay Wallet", status="Success",
                timestamp="2025-05-14 11:20:05", linked_order="VN1030", bank_reference="SPP-7710294-MP"
            ),
            TransactionTable(
                transaction_id="TXN-20250522-00922", user_id="U00922", amount_vnd=3080000,
                payment_method="VNPay QR", status="Partially Refunded",
                timestamp="2025-05-22 08:14:22", linked_order="VN1031", bank_reference="VNP-RFD-882104",
                note="Refunded on 2025-05-23 10:00:15"
            ),
            TransactionTable(
                transaction_id="TXN-20250522-00288", user_id="U00288", amount_vnd=16990000,
                payment_method="Techcombank Installment Pay", status="Success",
                timestamp="2025-05-22 15:30:00", linked_order="VN1032", bank_reference="TCB-INS-002914"
            ),
        ]
        session.add_all(transactions_data)
        session.commit()

    # Seed Tickets if missing
    if not session.exec(select(TicketTable)).first():
        tickets_data = [
            TicketTable(
                ticket_id="TKT-0881", user_id="U00654", user_name="Le Ngoc Linh",
                issue="Defective headphones – left ear cup silent", priority="High",
                status="In Progress", assigned_to="Nguyen Thi Mai", created="2025-05-19 08:30:00",
                created_at="2025-05-19T08:30:00", last_update="2025-05-20",
                resolution="Return approved, pickup scheduled for 2025-05-22"
            ),
            TicketTable(
                ticket_id="TKT-0882", user_id="U00421", user_name="Nguyen Van An",
                issue="Wants to know delivery ETA for order VN1024", priority="Low",
                status="Resolved via chatbot", assigned_to="Chatbot", created="2025-05-20 11:05:00",
                created_at="2025-05-20T11:05:00", last_update="2025-05-20",
                resolution="Chatbot confirmed delivery by 2025-05-22 via GHN tracking"
            ),
            TicketTable(
                ticket_id="TKT-0883", user_id="U00519", user_name="Do Thi Thao",
                issue="Order VN1030 past original delivery estimate", priority="Medium",
                status="Resolved", assigned_to="Tran Van Binh", created="2025-05-20 14:15:00",
                created_at="2025-05-20T14:15:00", last_update="2025-05-20",
                resolution="Contacted J&T Express hub. Confirmed logistics bottleneck cleared; updated status to Delayed with new ETA of 2025-05-24."
            ),
            TicketTable(
                ticket_id="TKT-0884", user_id="U00922", user_name="Nguyen Minh Triet",
                issue="Inquiry about missing item refund timeline for VN1031", priority="Medium",
                status="Closed", assigned_to="Nguyen Thi Mai", created="2025-05-23 09:12:00",
                created_at="2025-05-23T09:12:00", last_update="2025-05-23",
                resolution="System verified the 2,100,000 VND partial refund transaction initiated. Provided bank transaction ID to client."
            ),
            TicketTable(
                ticket_id="TKT-0885", user_id="U01245", user_name="Vu Hoang Long",
                issue="Requests change of delivery address for VN1029 before shipping", priority="High",
                status="Open", assigned_to=None, created="2025-05-21 20:05:00",
                created_at="2025-05-21T20:05:00", last_update="2025-05-21"
            ),
        ]
        session.add_all(tickets_data)
        session.commit()
