import streamlit as st
import pandas as pd
from datetime import datetime, timezone
from supabase import create_client, Client
from google import genai

# --- CẤU HÌNH TRANG ---
st.set_page_config(page_title="Hệ thống CRM & AI Analytics", layout="wide")

# --- KẾT NỐI SUPABASE ---
@st.cache_resource
def init_supabase() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

supabase = init_supabase()

# --- TIÊU ĐỀ CHÍNH ---
st.title("Hệ thống Nhập liệu CRM theo Danh mục Sản phẩm")
st.caption("Kết nối trực tiếp cơ sở dữ liệu PostgreSQL trên Supabase & Tích hợp AI Agent")

# --- CHIA 4 TAB ---
tab1, tab2, tab3, tab4 = st.tabs([
    "1. Tạo Khách hàng (CUSTOMER)",
    "2. Tạo Đơn hàng (ORDERS & ORDER_DETAIL)",
    "3. Chăm sóc & Đánh giá (INTERACTION & REVIEW)",
    "4. Trợ lý AI Phân tích CRM"
])

# ==========================================
# TAB 1: TẠO KHÁCH HÀNG
# ==========================================
with tab1:
    st.subheader("Thêm hồ sơ Khách hàng mới")

    with st.form("form_customer", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            full_name = st.text_input("Họ và tên (*)", placeholder="VD: Nguyễn Văn A")
            phone = st.text_input("Số điện thoại (*) (10 chữ số)", placeholder="VD: 0987654321")
            email = st.text_input("Email", placeholder="VD: nguyenvana@gmail.com")
        with col2:
            gender = st.selectbox("Giới tính", ["Nam", "Nữ", "Khác"])
            city = st.selectbox(
                "Tỉnh / Thành phố",
                ["Hà Nội", "TP. Hồ Chí Minh", "Đà Nẵng", "Hải Phòng", "Cần Thơ", "Khác"]
            )
            customer_tier = st.selectbox(
                "Hạng khách hàng",
                ["Lead", "Standard", "Silver", "Gold", "VIP"]
            )

        submitted_cust = st.form_submit_button("Lưu Khách hàng", type="primary")

        if submitted_cust:
            if not full_name.strip():
                st.error("Vui lòng nhập Họ và tên.")
            elif not (phone.strip().isdigit() and len(phone.strip()) == 10):
                st.error("Số điện thoại không hợp lệ! Vui lòng nhập đúng 10 chữ số.")
            else:
                try:
                    new_customer = {
                        "full_name": full_name.strip(),
                        "gender": gender,
                        "phone": phone.strip(),
                        "email": email.strip() if email.strip() else None,
                        "city": city,
                        "customer_tier": customer_tier,
                        "registration_date": datetime.now(timezone.utc).isoformat()
                    }
                    supabase.table("customer").insert(new_customer).execute()
                    st.success(f"Đã thêm thành công khách hàng: {full_name}")
                except Exception as e:
                    st.error(f"Lỗi khi lưu khách hàng: {e}")

    st.divider()
    st.markdown("**5 khách hàng mới nhất trên Supabase:**")
    try:
        recent_cust = supabase.table("customer").select("*").order("customer_id", desc=True).limit(5).execute()
        if recent_cust.data:
            st.dataframe(pd.DataFrame(recent_cust.data), use_container_width=True)
        else:
            st.info("Chưa có dữ liệu khách hàng.")
    except Exception as e:
        st.error(f"Không thể tải danh sách khách hàng: {e}")

# ==========================================
# TAB 2: TẠO ĐƠN HÀNG (ORDERS & ORDER_DETAIL)
# ==========================================
with tab2:
    st.subheader("Tạo Đơn hàng mới")

    try:
        customers = supabase.table("customer").select("customer_id, full_name, phone").order("customer_id", desc=True).execute().data
        products = supabase.table("product").select("product_id, product_name, list_price").execute().data
        marketplaces = supabase.table("marketplace").select("marketplace_id, marketplace_name").execute().data
        sales_reps = supabase.table("sales_rep").select("rep_id, full_name").execute().data

        cust_options = {f"{c['customer_id']} - {c['full_name']} ({c['phone']})": c["customer_id"] for c in customers}
        prod_options = {f"{p['product_id']} - {p['product_name']}": p for p in products}
        mkt_options = {m["marketplace_name"]: m["marketplace_id"] for m in marketplaces}
        rep_options = {r["full_name"]: r["rep_id"] for r in sales_reps}

        with st.form("form_order", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                sel_cust = st.selectbox("Chọn Khách hàng (*)", list(cust_options.keys()))
                sel_mkt = st.selectbox("Kênh bán / Sàn (*)", list(mkt_options.keys()))
                sel_rep = st.selectbox("Nhân viên phụ trách (*)", list(rep_options.keys()))
                order_status = st.selectbox("Trạng thái đơn hàng", ["Completed", "Processing", "Pending", "Cancelled"])
            with c2:
                sel_prod = st.selectbox("Chọn Sản phẩm (*)", list(prod_options.keys()))
                quantity = st.number_input("Số lượng (*)", min_value=1, value=1, step=1)
                default_price = float(prod_options[sel_prod].get("list_price") or 0) if sel_prod else 0.0
                unit_price = st.number_input("Đơn giá (VNĐ)", min_value=0.0, value=default_price, step=10000.0)
                discount_amount = st.number_input("Giảm giá (VNĐ)", min_value=0.0, value=0.0, step=10000.0)

            submitted_order = st.form_submit_button("Tạo Đơn hàng", type="primary")

            if submitted_order:
                try:
                    # 1. Lưu bảng orders
                    order_data = {
                        "customer_id": cust_options[sel_cust],
                        "marketplace_id": mkt_options[sel_mkt],
                        "rep_id": rep_options[sel_rep],
                        "order_date": datetime.now(timezone.utc).isoformat(),
                        "order_status": order_status
                    }
                    res_order = supabase.table("orders").insert(order_data).execute()
                    new_order_id = res_order.data[0]["order_id"]

                    # 2. Lưu bảng order_detail
                    detail_data = {
                        "order_id": new_order_id,
                        "product_id": prod_options[sel_prod]["product_id"],
                        "quantity": int(quantity),
                        "unit_
