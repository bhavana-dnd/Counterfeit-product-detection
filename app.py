import streamlit as st
import pandas as pd
from sklearn.ensemble import IsolationForest
import plotly.express as px
import random

import sqlite3
from datetime import datetime

from blockchain import Blockchain
if "blockchain" not in st.session_state:
    st.session_state.blockchain = Blockchain()
# new start

# -----------------------------
# DATABASE SETUP
# -----------------------------
conn = sqlite3.connect("users.db", check_same_thread=False)
c = conn.cursor()

c.execute("""
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY,
    password TEXT,
    role TEXT
)
""")
conn.commit()

# -----------------------------
# FUNCTIONS
# -----------------------------


def add_user(username, password, role):
    try:
        c.execute("INSERT INTO users VALUES (?, ?, ?)",
                  (username, password, role))
        conn.commit()
        return True
    except:
        return False


def login_user(username, password, role):
    c.execute("SELECT * FROM users WHERE username=? AND password=? AND role=?",
              (username, password, role))
    return c.fetchone()


# -----------------------------
# SESSION STATE
# -----------------------------
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "username" not in st.session_state:
    st.session_state.username = ""

if "role" not in st.session_state:
    st.session_state.role = ""


# new end

if "scan_logs" not in st.session_state:
    st.session_state.scan_logs = []


# -----------------------------
# Page config
# -----------------------------
st.set_page_config(
    page_title="Counterfeit Risk Intelligence Platform",
    layout="wide"
)

# -----------------------------
# Load dataset
# -----------------------------
base_df = pd.read_csv("data.csv")

# Ensure regulatory_status exists
if "regulatory_status" not in base_df.columns:
    base_df["regulatory_status"] = "Active"

base_df["regulatory_status"] = base_df["regulatory_status"].fillna("Active")

# -----------------------------
# Session state for live regulator updates
# -----------------------------
if "df_updated" not in st.session_state:
    st.session_state.df_updated = base_df.copy()

df = st.session_state.df_updated.copy()

# -----------------------------
# Recompute AI + risk every run so regulator updates reflect immediately
# -----------------------------
features = df[["scan_count", "validity_days_left", "duplicate_flag"]]
model = IsolationForest(contamination=0.3, random_state=42)
df["anomaly"] = model.fit_predict(features)
df["anomaly_score"] = model.decision_function(features)


def calculate_risk(row):
    score = 0
    score += row["scan_count"] * 5
    score += row["duplicate_flag"] * 30

    if row["validity_days_left"] < 0:
        score += 40
    elif row["validity_days_left"] <= 30:
        score += 20

    # Regulatory penalties
    if row["regulatory_status"] == "Frozen":
        score += 20
    elif row["regulatory_status"] == "Blacklisted":
        score += 40

    return min(score, 100)


df["risk_score"] = df.apply(calculate_risk, axis=1)


def get_risk_level(score):
    if score <= 30:
        return "Low"
    elif score <= 60:
        return "Medium"
    else:
        return "High"


df["risk_level"] = df["risk_score"].apply(get_risk_level)

# Persist recomputed columns in session
st.session_state.df_updated = df.copy()

# -----------------------------
# BLOCKCHAIN: INITIAL PRODUCT REGISTRATION
# -----------------------------
if "blockchain_initialized" not in st.session_state:
    for _, row in df.iterrows():
        st.session_state.blockchain.add_block({
            "type": "PRODUCT_REGISTERED",
            "product_id": row["product_id"],
            "manufacturer": row["manufacturer"],
            "timestamp": str(datetime.now())
        })
    st.session_state.blockchain_initialized = True

# -----------------------------
# AI Explanation Function
# -----------------------------


def generate_explanation(row):
    reasons = []

    if row["duplicate_flag"] == 1:
        reasons.append("Duplicate product detected")

    if row["scan_count"] > 5:
        reasons.append("Unusually high scan frequency")

    if row["validity_days_left"] < 0:
        reasons.append("Product is expired")
    elif row["validity_days_left"] <= 30:
        reasons.append("Product nearing expiry")

    if row["regulatory_status"] == "Blacklisted":
        reasons.append("Blacklisted by regulatory authority")
    elif row["regulatory_status"] == "Frozen":
        reasons.append("Product is under regulatory review")

    if row["anomaly"] == -1:
        reasons.append("AI detected anomalous behavior pattern")

    return reasons


def detect_impossible_scans(logs, time_threshold=60):
    fraud_logs = []
    seen_pairs = set()

    for i in range(len(logs)):
        for j in range(i):
            log1 = logs[i]
            log2 = logs[j]

            if log1["product_id"] == log2["product_id"]:
                time_diff = abs(
                    (log1["timestamp"] - log2["timestamp"]).total_seconds())

                if log1["location"] != log2["location"] and time_diff <= time_threshold:

                    pair_key = (log1["product_id"],
                                log1["location"], log2["location"])

                    if pair_key not in seen_pairs:
                        seen_pairs.add(pair_key)

                        fraud_logs.append({
                            "product_id": log1["product_id"],
                            "location_1": log2["location"],
                            "location_2": log1["location"],
                            "time_diff_sec": round(time_diff, 2),
                            "message": "🚨 Same QR scanned in different locations within short time"
                        })

    return fraud_logs

# new start
# Login


# -----------------------------
# BEAUTIFUL LOGIN UI
# -----------------------------
if not st.session_state.logged_in:
    st.markdown("""
    <style>
    .card {
        padding: 20px;
        border-radius: 15px;
        border: 1px solid rgba(200,200,200,0.2);
    }
    </style>
    """, unsafe_allow_html=True)
    st.title("🛡️ AI Counterfeit Risk Intelligence Platform")
    st.caption("Secure Authentication Portal")
    st.divider()

    tab1, tab2 = st.tabs(["🔑 Login", "📝 Sign Up"])

    # ---------------- LOGIN ----------------
    with tab1:
        st.subheader("Login to Your Account")

        col1, col2, col3 = st.columns([1, 2, 1])

        with col2:
            username = st.text_input("👤 Username")
            password = st.text_input("🔒 Password", type="password")
            role = st.selectbox("🎭 Select Role",
                                ["User", "Shop / Retailer", "Admin", "Regulator"])

            if st.button("🚀 Login"):
                user = login_user(username, password, role)

                if user:
                    st.session_state.logged_in = True
                    st.session_state.username = user[0]
                    st.session_state.role = user[2]
                    st.success("✅ Login Successful")
                    st.rerun()
                else:
                    st.error("❌ Invalid Credentials or Role")

    # ---------------- SIGNUP ----------------
    with tab2:
        st.subheader("Create New Account")

        col1, col2, col3 = st.columns([1, 2, 1])

        with col2:
            new_user = st.text_input("👤 Username ", key="signup_user")
            new_pass = st.text_input(
                "🔒 Password ", type="password", key="signup_pass")
            role = st.selectbox("🎭 Select Role ",
                                ["User", "Shop / Retailer", "Admin", "Regulator"],
                                key="signup_role")

            if st.button("✨ Create Account"):
                if new_user == "" or new_pass == "":
                    st.warning("⚠️ Please fill all fields")
                else:
                    if add_user(new_user, new_pass, role):
                        st.success("🎉 Account Created Successfully!")
                    else:
                        st.error("❌ Username already exists")

    st.stop()

# new end


# -----------------------------
# Sidebar - Role Selection
# -----------------------------
st.sidebar.title("Login")

# new start

role = st.session_state.role

# new end

st.sidebar.write(f"Logged in as: **{role}**")

st.sidebar.title("Dashboard")

st.sidebar.write(f"👤 {st.session_state.username}")
st.sidebar.write(f"🔑 Role: {role}")

if st.sidebar.button("Logout"):
    st.session_state.logged_in = False
    st.session_state.username = ""
    st.session_state.role = ""
    st.rerun()


# -----------------------------
# Header
# -----------------------------
st.title("BLOCKCHAIN & AI-Driven Counterfeit Product Risk Intelligence Platform")
st.markdown("### Stakeholders: Manufacturer • Shop / Retailer • User • Regulator")


# =========================================================
# USER VIEW
# =========================================================

if role == "User":
    st.subheader("User Verification Portal")

    category_options = ["All", "Medicine", "Cosmetic", "Electronics"]
    selected_category = st.selectbox(
        "Select Product Category", category_options)

    if selected_category == "All":
        filtered_df = df.copy()
    else:
        filtered_df = df[df["product_category"] == selected_category]

    url_product_id = st.query_params.get("product_id", "")
    product_id = st.text_input("Enter Product ID", value=url_product_id)

    with st.expander("Show products in selected category"):
        st.dataframe(
            filtered_df[["product_id", "product_name",
                         "product_category", "shop_name", "location"]],
            use_container_width=True
        )

    check_clicked = st.button("Check Product")
    should_check = check_clicked or bool(url_product_id)

    if should_check:
        result = filtered_df[filtered_df["product_id"].str.upper(
        ) == product_id.strip().upper()]

        if result.empty and selected_category != "All":
            result = df[df["product_id"].str.upper() ==
                        product_id.strip().upper()]

        if result.empty and selected_category != "All":
            result = df[df["product_id"].str.upper() ==
                        product_id.strip().upper()]

        if not result.empty:
            possible_rows = result.copy()
            row = possible_rows.sample(1).iloc[0]

            # -----------------------------
            # Log Scan with Timestamp
            # -----------------------------
            current_time = datetime.now()

            current_time = datetime.now()

            scan_entry = {
                "product_id": row["product_id"],
                "location": row["location"],
                "timestamp": current_time
            }
            # Store scan event in blockchain
            st.session_state.blockchain.add_block({
                "type": "SCAN_EVENT",
                "product_id": row["product_id"],
                "location": row["location"],
                "timestamp": str(current_time),
                "user": st.session_state.username
            })
            st.session_state.scan_logs.append(scan_entry)

            col1, col2 = st.columns([2, 1])

            with col1:
                st.success("Product Found in Registry")

                st.write("### Product Details")
                st.write(f"**Product ID:** {row['product_id']}")
                st.write(f"**Product Name:** {row['product_name']}")
                st.write(f"**Category:** {row['product_category']}")
                st.write(f"**Batch ID:** {row['batch_id']}")

                st.write("### Manufacturer Details")
                st.write(f"**Manufacturer:** {row['manufacturer']}")

                st.write("### Shop / Retailer Details")
                st.write(f"**Shop Name:** {row['shop_name']}")
                st.write(f"**Shop Type:** {row['shop_type']}")
                st.write(f"**Location:** {row['location']}")

                st.write("### Verification Indicators")
                st.write(
                    f"**Validity Days Left:** {row['validity_days_left']}")
                st.write(f"**Scan Count:** {row['scan_count']}")
                st.write(f"**Duplicate Flag:** {row['duplicate_flag']}")
                st.write(f"**Regulatory Status:** {row['regulatory_status']}")

                st.write("### Scan Activity (Simulated)")
                scan_data = pd.DataFrame({
                    "Stage": [
                        "Registered by Manufacturer",
                        "Sent to Shop",
                        "Available at Retailer",
                        "Verified by User"
                    ],
                    "Entity": [
                        row["manufacturer"],
                        row["shop_name"],
                        row["shop_name"],
                        "Customer / User"
                    ],
                    "Location": [
                        row["location"],
                        row["location"],
                        row["location"],
                        row["location"]
                    ]
                })
                st.table(scan_data)

            with col2:
                qr_path = f"qr_codes/{row['product_id']}.png"
                try:
                    st.image(
                        qr_path, caption=f"QR Code - {row['product_id']}", width=220)
                except Exception:
                    st.info("QR image not available")

                st.write("### Risk Analysis")
                # new add Risk Explanation
                st.write("### 🧠 AI Risk Explanation")

                reasons = generate_explanation(row)

                if reasons:
                    for r in reasons:
                        st.write(f"• {r}")
                else:
                    st.success("No risk factors detected")

                # new end Risk Explanation

                st.metric("Risk Score", int(row["risk_score"]))
                st.metric("Risk Level", row["risk_level"])
# new start
                st.metric("Anomaly Score", round(row["anomaly_score"], 2))
# new end
                if row["anomaly"] == -1:
                    st.error("AI Detection: Suspicious Pattern")
                else:
                    st.success("AI Detection: Normal Pattern")

                if row["validity_days_left"] < 0:
                    st.error("Status: EXPIRED PRODUCT")
                elif row["validity_days_left"] <= 30:
                    st.warning("Status: Near Expiry")
                else:
                    st.success("Status: Valid Product")

                if row["regulatory_status"] == "Blacklisted":
                    st.error(
                        "REGULATORY ALERT: This product is BLACKLISTED. Retailers cannot sell it and users must not use it.")
                elif row["regulatory_status"] == "Frozen":
                    st.warning(
                        "REGULATORY ALERT: This product is FROZEN. Retailers should hold sale until clearance.")
                else:
                    st.success("REGULATORY STATUS: Active")

                if row["regulatory_status"] == "Blacklisted":
                    st.error(
                        "FINAL VERDICT: BLACKLISTED - DO NOT SELL / DO NOT USE")
                elif row["regulatory_status"] == "Frozen":
                    st.warning(
                        "FINAL VERDICT: FROZEN - HOLD PRODUCT / VERIFY WITH REGULATOR")
                elif row["validity_days_left"] < 0:
                    st.error("FINAL VERDICT: EXPIRED & HIGH RISK")
                elif row["risk_level"] == "High":
                    st.error("FINAL VERDICT: FAKE / HIGH RISK")
                elif row["risk_level"] == "Medium":
                    st.warning("FINAL VERDICT: SUSPICIOUS - VERIFY MANUALLY")
                else:
                    st.success("FINAL VERDICT: GENUINE PRODUCT")

        else:
            st.error("Product NOT Found in Registry")
            st.write("**Risk Level:** High")
            st.write("**Status:** Unverified / Potentially Suspicious")
    st.write("DEBUG LOGS:", st.session_state.scan_logs)

# =========================================================
# SHOP / RETAILER VIEW
# =========================================================
elif role == "Shop / Retailer":
    st.subheader("Shop / Retailer Dashboard")

    st.write("### Product Inventory at Shops / Retailers")
    st.dataframe(
        df[[
            "product_id",
            "product_name",
            "product_category",
            "shop_name",
            "shop_type",
            "location",
            "regulatory_status",
            "risk_score",
            "risk_level"
        ]],
        use_container_width=True
    )

    st.write("### Sale Restriction Summary")
    restricted_df = df[df["regulatory_status"].isin(["Frozen", "Blacklisted"])]
    st.dataframe(
        restricted_df[[
            "product_id",
            "product_name",
            "shop_name",
            "shop_type",
            "location",
            "regulatory_status",
            "risk_level"
        ]],
        use_container_width=True
    )

    st.write("### Pharmacy / Electronics / Cosmetic Store Risk Summary")
    shop_summary = df.groupby(["shop_type", "shop_name"], as_index=False)[
        "risk_score"].mean()
    shop_chart = px.bar(
        shop_summary,
        x="shop_name",
        y="risk_score",
        color="shop_type",
        title="Average Risk Score by Shop"
    )
    st.plotly_chart(shop_chart, use_container_width=True)

    st.write("### High-Risk Products Available at Shops")
    shop_high_risk = df[df["risk_level"] == "High"][
        ["product_id", "product_name", "shop_name", "shop_type",
            "location", "regulatory_status", "risk_score"]
    ]
    st.dataframe(shop_high_risk, use_container_width=True)

# =========================================================
# ADMIN VIEW
# =========================================================

elif role == "Admin":
    st.subheader("Admin Dashboard")

    st.subheader("System Overview")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Products", len(df))
    k2.metric("High Risk Products", len(df[df["risk_level"] == "High"]))
    k3.metric("Frozen / Blacklisted",
              len(df[df["regulatory_status"].isin(["Frozen", "Blacklisted"])]))
    k4.metric("Average Risk Score", round(df["risk_score"].mean(), 2))

    st.subheader("Risk Intelligence Dashboard")

    c1, c2 = st.columns(2)

    with c1:
        category_chart = px.bar(
            df.groupby("product_category", as_index=False)[
                "risk_score"].mean(),
            x="product_category",
            y="risk_score",
            title="Average Risk Score by Product Category",
            text_auto=True
        )
        st.plotly_chart(category_chart, use_container_width=True)

    with c2:
        shop_type_chart = px.bar(
            df.groupby("shop_type", as_index=False)["risk_score"].mean(),
            x="shop_type",
            y="risk_score",
            title="Average Risk Score by Shop Type",
            text_auto=True
        )
        st.plotly_chart(shop_type_chart, use_container_width=True)

    st.subheader("Location-Based Risk Heat Map")

    heatmap_data = df.pivot_table(
        index="location",
        columns="product_category",
        values="risk_score",
        aggfunc="mean",
        fill_value=0
    )

    heatmap_fig = px.imshow(
        heatmap_data,
        text_auto=True,
        aspect="auto",
        title="Average Risk Score by Location and Product Category"
    )
    st.plotly_chart(heatmap_fig, use_container_width=True)

    st.subheader("Geographical Risk Map")

    geo_fig = px.scatter_geo(
        df,
        lat="latitude",
        lon="longitude",
        color="risk_level",
        hover_name="product_name",
        hover_data={
            "location": True,
            "manufacturer": True,
            "shop_name": True,
            "shop_type": True,
            "regulatory_status": True,
            "risk_score": True,
            "latitude": False,
            "longitude": False
        },
        color_discrete_map={
            "High": "red",
            "Medium": "orange",
            "Low": "green"
        }
    )

    geo_fig.update_layout(
        height=600,
        width=1200,
        margin={"r": 0, "t": 40, "l": 0, "b": 0}
    )

    geo_fig.update_geos(
        projection_type="natural earth",
        showland=True,
        landcolor="rgb(240,240,240)",
        countrycolor="black",
        coastlinecolor="black",
        showcountries=True,
        lataxis_range=[0, 40],
        lonaxis_range=[60, 110]
    )

    st.plotly_chart(geo_fig, use_container_width=True)

    st.subheader("Top High-Risk Products")
    top_risk = df.sort_values(by="risk_score", ascending=False).head(10)
    st.dataframe(
        top_risk[[
            "product_id",
            "product_name",
            "product_category",
            "manufacturer",
            "shop_name",
            "location",
            "regulatory_status",
            "risk_score",
            "risk_level"
        ]],
        use_container_width=True
    )

    st.subheader("Potential Duplicate / Suspicious Products")
    duplicate_df = df[df["duplicate_flag"] == 1][[
        "product_id",
        "product_name",
        "product_category",
        "manufacturer",
        "shop_name",
        "location",
        "regulatory_status",
        "duplicate_flag",
        "risk_score",
        "risk_level"
    ]]
    st.dataframe(duplicate_df, use_container_width=True)

    st.subheader("Full Dataset Preview")
    st.dataframe(df, use_container_width=True)

    st.subheader("🚨 Fraud Detection Alerts")

    fraud_logs = detect_impossible_scans(st.session_state.scan_logs)

    if fraud_logs:
        st.error("Impossible Scan Events Detected")
        st.dataframe(fraud_logs, use_container_width=True)
    else:
        st.success("No fraud detected")

    st.subheader("🔗 Blockchain Ledger")

    chain_data = []
    for block in st.session_state.blockchain.chain:
        chain_data.append({
            "Index": block.index,
            "Timestamp": block.timestamp,
            "Data": block.data,
            "Prev Hash": block.previous_hash[:10],
            "Hash": block.hash[:10]
        })

    st.dataframe(chain_data, use_container_width=True)

    # Validate chain
    if st.session_state.blockchain.is_chain_valid():
        st.success("Blockchain Integrity: VALID ✅")
    else:
        st.error("Blockchain Integrity: COMPROMISED ❌")

# =========================================================
# REGULATOR VIEW
# =========================================================
elif role == "Regulator":
    st.subheader("Regulator Dashboard")

    r1, r2, r3 = st.columns(3)
    r1.metric("Blacklisted Products", len(
        df[df["regulatory_status"] == "Blacklisted"]))
    r2.metric("Frozen Products", len(df[df["regulatory_status"] == "Frozen"]))
    r3.metric("High Risk Products", len(df[df["risk_level"] == "High"]))

    st.write("### High-Risk Products Under Review")
    st.dataframe(
        df[df["risk_level"] == "High"][
            [
                "product_id", "product_name", "product_category",
                "manufacturer", "shop_name", "location",
                "regulatory_status", "risk_score", "risk_level"
            ]
        ],
        use_container_width=True
    )

    st.write("### Simulated Regulatory Action")
    selected_product = st.selectbox(
        "Select Product", df["product_id"].tolist())
    current_status = df.loc[df["product_id"] ==
                            selected_product, "regulatory_status"].values[0]
    # Store regulatory action in blockchain
    st.session_state.blockchain.add_block({
        "type": "REGULATORY_ACTION",
        "product_id": selected_product,
        "action": selected_action,
        "timestamp": str(datetime.now()),
        "regulator": st.session_state.username
    })
    st.info(f"Current Regulatory Status: {current_status}")

    selected_action = st.selectbox(
        "Regulatory Action", ["Keep Active", "Freeze", "Blacklist"])

    if st.button("Apply Regulatory Action"):
        if selected_action == "Keep Active":
            df.loc[df["product_id"] == selected_product,
                   "regulatory_status"] = "Active"
            st.success(f"{selected_product} set to Active")
        elif selected_action == "Freeze":
            df.loc[df["product_id"] == selected_product,
                   "regulatory_status"] = "Frozen"
            st.warning(
                f"{selected_product} is now Frozen. Retailers should not sell it until cleared.")
        elif selected_action == "Blacklist":
            df.loc[df["product_id"] == selected_product,
                   "regulatory_status"] = "Blacklisted"
            st.error(
                f"{selected_product} is now Blacklisted. Retailers cannot sell it and users must not use it.")

        # Re-save updated dataframe to session
        st.session_state.df_updated = df.copy()
        st.rerun()

    st.write("### Frozen Products")
    st.dataframe(
        df[df["regulatory_status"] == "Frozen"],
        use_container_width=True
    )

    st.write("### Blacklisted Products")
    st.dataframe(
        df[df["regulatory_status"] == "Blacklisted"],
        use_container_width=True
    )

    st.write("### Regulatory Status Distribution")
    reg_chart = px.pie(
        df,
        names="regulatory_status",
        title="Regulatory Status Distribution"
    )
    st.plotly_chart(reg_chart, use_container_width=True)

    st.write("### Current Regulatory Status Table")
    st.dataframe(
        df[["product_id", "product_name",
            "regulatory_status", "risk_score", "risk_level"]],
        use_container_width=True
    )

    st.subheader("🚨 Fraud Detection Alerts")

    fraud_logs = detect_impossible_scans(st.session_state.scan_logs)

    if fraud_logs:
        st.error("Impossible Scan Events Detected")
        st.dataframe(fraud_logs, use_container_width=True)
    else:
        st.success("No fraud detected")
