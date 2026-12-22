"""Fictional multi-line textile export demo; not based on Shenzhou records."""
INVOICE = """Invoice No: TC-TEXTILE-2026-001
Invoice Date: 2026-11-18
Exporter: Demo Apparel Ltd (FICTIONAL)
Consignee: Harbor Retail USA LLC (FICTIONAL)
Purchase Order: PO-TX-2026-081
Country of Origin: China
Currency: USD
Terms of Delivery: FOB
Style No | Description | Size | Colour | Quantity (pcs) | Unit Price (USD) | Amount (USD)
TS100 | Cotton knitted T-shirt | M | Navy | 1000 | 4.50 | 4500.00
TS100 | Cotton knitted T-shirt | L | Navy | 800 | 4.50 | 3600.00
HD200 | Cotton fleece hoodie | M | Grey | 300 | 12.00 | 3600.00
PT300 | Cotton woven trousers | 32 | Black | 600 | 9.00 | 5400.00
Total Quantity: 2700
Total Value (USD): 17100.00
Cartons: 54
"""

PACKING = """Invoice No: TC-TEXTILE-2026-001
Exporter: Demo Apparel Ltd (FICTIONAL)
Consignee: Harbor Retail USA LLC (FICTIONAL)
Purchase Order: PO-TX-2026-081
Country of Origin: China
Style No | Description | Size | Colour | Quantity (pcs) | Cartons | Gross Weight (kg) | Net Weight (kg)
PT300 | Cotton woven trousers | 32 | Black | 600 | 12 | 210 | 195
TS100 | Cotton knitted T-shirt | L | Navy | 800 | 16 | 272 | 256
HD200 | Cotton fleece hoodie | M | Grey | 300 | 6 | 165 | 150
TS100 | Cotton knitted T-shirt | M | Navy | 1000 | 20 | 340 | 320
Total Quantity: 2700
Cartons: 54
Gross Weight (kg): 987
Net Weight (kg): 921
"""

INVOICE_ERROR = INVOICE.replace(
    "HD200 | Cotton fleece hoodie | M | Grey | 300 | 12.00 | 3600.00",
    "HD200 | Cotton fleece hoodie | M | Grey | 300 | 12.00 | 3500.00"
)
PACKING_ERROR = PACKING.replace(
    "HD200 | Cotton fleece hoodie | M | Grey | 300 | 6 | 165 | 150",
    "HD200 | Cotton fleece hoodie | M | Grey | 250 | 6 | 165 | 150"
)
