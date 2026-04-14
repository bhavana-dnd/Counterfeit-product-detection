import qrcode
import pandas as pd
import os

# IMPORTANT: your laptop IP
BASE_URL = "https://unversatile-jed-uncoaxing.ngrok-free.dev"

# Load dataset
df = pd.read_csv("data.csv")

# Ensure folder exists
os.makedirs("qr_codes", exist_ok=True)

# Generate QR codes with URL
for _, row in df.iterrows():
    product_id = row["product_id"]

    qr_data = f"{BASE_URL}/?product_id={product_id}"

    qr = qrcode.make(qr_data)
    qr.save(f"qr_codes/{product_id}.png")

print("QR Codes generated successfully!")