import re
import pandas as pd
import streamlit as st
from supabase import create_client, Client

# ==================== 1. KẾT NỐI SUPABASE ====================
st.set_page_config(page_title="Hệ thống Nhập liệu CRM", layout="wide")

@st.cache_resource
def init_supabase() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

try:
    supabase = init_supabase()
except Exception as e:
    st.error(f"Lỗi đọc file .streamlit/secrets.toml: {e}")
    st.stop()

st.title("Hệ thống Nhập liệu CRM theo Danh mục Sản phẩm")
st.caption("Kết nối trực tiếp cơ sở dữ liệu PostgreSQL trên Supabase")

# Khởi tạo giỏ hàng tạm cho Tab 2 (hỗ trợ chọn nhiều sản phẩm/đơn)
if "order_cart" not in st.session_state:
    st.session_state.order_cart = []

# Hàm tiện ích lấy danh sách cho Dropdown
def get_options(table, id_col, name_col):
    res = supabase.table(table).select(f"{id_col}, {name_col}").order(id_col).execute()
    return {f"{row[id_col]} - {row[name_col]}": row[id_col] for row in res.data}

tab1, tab2, tab3 = st.tabs([
    "1. Tạo Khách hàng (CUSTOMER)",
    "2. Tạo Đơn hàng (ORDERS & ORDER_DETAIL)",
    "3. Chăm sóc & Đánh giá (INTERACTION & REVIEW)"
])

# ==================== TAB 1: TẠO KHÁCH HÀNG ====================
with tab1:
    st.subheader("Thêm hồ sơ Khách hàng mới")
    with st.form("form_customer", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            full_name = st.text_input("Họ và tên (*)", placeholder="VD: Nguyễn Văn A")
            phone = st.text_input("Số điện thoại (*) (10 chữ số)", placeholder="VD: 0987654321")
            email = st.text_input("Email", placeholder="VD: nguyenvana@gmail.com")
        with c2:
            gender = st.selectbox("Giới tính", ["Nam", "Nữ", "Khác"])
            city = st.selectbox("Tỉnh / Thành phố", ["Hà Nội", "TP.HCM", "Đà Nẵng", "Hải Phòng", "Cần Thơ", "Bắc Ninh", "Khác"])
            tier = st.selectbox("Hạng khách hàng", ["Lead", "Standard", "Silver", "Gold", "VIP"])

        if st.form_submit_button("Lưu Khách hàng", type="primary"):
            # Validation tầng Giao diện (Frontend)
            if not full_name.strip():
                st.error("Lỗi Validation: Họ và tên không được để trống.")
            elif not re.fullmatch(r"0\d{9}", phone.strip()):
                st.error("Lỗi Validation: Số điện thoại phải gồm đúng 10 chữ số và bắt đầu bằng số 0.")
            elif email.strip() and not re.fullmatch(r"[^@]+@[^@]+\.[^@]+", email.strip()):
                st.error("Lỗi Validation: Định dạng Email không hợp lệ.")
            else:
                try:
                    res = supabase.table("customer").insert({
                        "full_name": full_name.strip(),
                        "gender": gender,
                        "phone": phone.strip(),
                        "email": email.strip() if email.strip() else None,
                        "city": city,
                        "customer_tier": tier,
                    }).execute()
                    new_id = res.data[0]["customer_id"]
                    st.success(f"Đã thêm khách hàng '{full_name}' thành công! (customer_id = {new_id})")
                except Exception as e:
                    st.error(f"Lỗi ràng buộc CSDL (có thể trùng SĐT hoặc Email): {e}")

    st.divider()
    st.markdown("**5 khách hàng mới nhất trên Supabase:**")
    recent_cust = supabase.table("customer").select("*").order("customer_id", desc=True).limit(5).execute()
    if recent_cust.data:
        st.dataframe(pd.DataFrame(recent_cust.data), use_container_width=True, hide_index=True)

# ==================== TAB 2: TẠO ĐƠN HÀNG (NHIỀU SẢN PHẨM) ====================
with tab2:
    st.subheader("Tạo Đơn hàng mới (Ghi đồng thời ORDERS & ORDER_DETAIL)")

    cust_opts = get_options("customer", "customer_id", "full_name")
    mkt_opts = get_options("marketplace", "marketplace_id", "marketplace_name")
    rep_opts = get_options("sales_rep", "rep_id", "full_name")
    prod_res = supabase.table("product").select("product_id, product_name, list_price").order("product_id").execute()
    prod_map = {f"{p['product_id']} - {p['product_name']} ({int(p['list_price']):,}đ)": p for p in prod_res.data}

    # Phần A: Chọn thông tin chung của đơn hàng
    st.markdown("**Bước 1: Thông tin chung của đơn hàng**")
    o1, o2, o3, o4 = st.columns(4)
    with o1:
        sel_cust = st.selectbox("Khách hàng (*)", list(cust_opts.keys()))
    with o2:
        sel_mkt = st.selectbox("Sàn / Kênh bán (*)", list(mkt_opts.keys()))
    with o3:
        sel_rep = st.selectbox("Nhân viên phụ trách", list(rep_opts.keys()))
    with o4:
        order_status = st.selectbox("Trạng thái đơn", ["Pending", "Processing", "Shipped", "Completed", "Cancelled", "Returned"])

    # Phần B: Thêm 1 hoặc nhiều sản phẩm vào giỏ
    st.markdown("**Bước 2: Chọn sản phẩm thêm vào đơn hàng**")
    p1, p2, p3, p4 = st.columns([3, 1, 1.2, 1])
    with p1:
        sel_prod_label = st.selectbox("Sản phẩm (*)", list(prod_map.keys()))
    with p2:
        qty = st.number_input("Số lượng (*)", min_value=1, value=1, step=1)
    with p3:
        discount = st.number_input("Giảm giá (VNĐ)", min_value=0, value=0, step=50000)
    with p4:
        st.write("")
        st.write("")
        if st.button("Thêm vào đơn"):
            p_info = prod_map[sel_prod_label]
            u_price = float(p_info["list_price"])
            if discount > u_price * qty:
                st.error("Giảm giá không được lớn hơn thành tiền sản phẩm.")
            elif any(item["product_id"] == p_info["product_id"] for item in st.session_state.order_cart):
                st.warning("Sản phẩm này đã có trong đơn. Hãy xóa đi nếu muốn nhập lại số lượng.")
            else:
                st.session_state.order_cart.append({
                    "product_id": p_info["product_id"],
                    "product_name": p_info["product_name"],
                    "quantity": int(qty),
                    "unit_price": u_price,
                    "discount_amount": float(discount),
                    "net_amount": u_price * int(qty) - float(discount)
                })
                st.rerun()

    # Hiển thị giỏ hàng tạm
    if st.session_state.order_cart:
        cart_df = pd.DataFrame(st.session_state.order_cart)
        st.dataframe(cart_df, use_container_width=True, hide_index=True)
        total_net = cart_df["net_amount"].sum()
        st.info(f"**Tổng doanh thu thuần của đơn hàng:** {int(total_net):,} VNĐ ({len(cart_df)} dòng sản phẩm)")

        b1, b2 = st.columns([1, 5])
        with b1:
            if st.button("Lưu Đơn hàng vào Supabase", type="primary"):
                try:
                    # 1. Ghi vào bảng ORDERS
                    order_res = supabase.table("orders").insert({
                        "customer_id": cust_opts[sel_cust],
                        "marketplace_id": mkt_opts[sel_mkt],
                        "rep_id": rep_opts[sel_rep],
                        "order_status": order_status,
                    }).execute()
                    new_order_id = order_res.data[0]["order_id"]

                    # 2. Ghi đồng thời nhiều dòng vào ORDER_DETAIL
                    detail_rows = [
                        {
                            "order_id": new_order_id,
                            "product_id": item["product_id"],
                            "quantity": item["quantity"],
                            "unit_price": item["unit_price"],
                            "discount_amount": item["discount_amount"],
                        }
                        for item in st.session_state.order_cart
                    ]
                    supabase.table("order_detail").insert(detail_rows).execute()

                    st.session_state.order_cart = []
                    st.success(f"Đã tạo thành công Đơn hàng #{new_order_id} gồm {len(detail_rows)} sản phẩm!")
                except Exception as e:
                    st.error(f"Lỗi khi ghi đơn hàng: {e}")
        with b2:
            if st.button("Xóa giỏ hàng"):
                st.session_state.order_cart = []
                st.rerun()
    else:
        st.caption("Chưa có sản phẩm nào trong đơn. Hãy chọn sản phẩm và bấm 'Thêm vào đơn'.")

    st.divider()
    st.markdown("**5 đơn hàng mới nhất trên Supabase:**")
    recent_ord = supabase.table("orders").select("*").order("order_id", desc=True).limit(5).execute()
    if recent_ord.data:
        st.dataframe(pd.DataFrame(recent_ord.data), use_container_width=True, hide_index=True)

# ==================== TAB 3: CHĂM SÓC & ĐÁNH GIÁ ====================
with tab3:
    col_l, col_r = st.columns(2)

    with col_l:
        st.subheader("Lịch sử Chăm sóc (CUSTOMER_INTERACTION)")
        cat_opts = get_options("category", "category_id", "category_name")
        with st.form("form_interaction", clear_on_submit=True):
            i_cust = st.selectbox("Khách hàng", list(cust_opts.keys()), key="i_cust")
            i_cat = st.selectbox("Danh mục sản phẩm tư vấn", list(cat_opts.keys()))
            i_rep = st.selectbox("Nhân viên thực hiện", list(rep_opts.keys()), key="i_rep")
            i_channel = st.selectbox("Kênh tương tác", ["Call", "Email", "Zalo/Chat", "Meeting"])
            i_type = st.selectbox("Loại hoạt động", ["Tư vấn", "Khiếu nại", "Hậu mãi", "Upsell"])
            i_outcome = st.text_input("Kết quả tương tác", placeholder="VD: Quan tâm, Đã giải quyết...")
            i_notes = st.text_area("Ghi chú nội dung trao đổi")

            if st.form_submit_button("Lưu lịch sử chăm sóc", type="primary"):
                try:
                    supabase.table("customer_interaction").insert({
                        "customer_id": cust_opts[i_cust],
                        "category_id": cat_opts[i_cat],
                        "rep_id": rep_opts[i_rep],
                        "channel": i_channel,
                        "interaction_type": i_type,
                        "outcome": i_outcome.strip() if i_outcome.strip() else None,
                        "notes": i_notes.strip() if i_notes.strip() else None,
                    }).execute()
                    st.success("Đã lưu lịch sử chăm sóc khách hàng thành công!")
                except Exception as e:
                    st.error(f"Lỗi: {e}")

    with col_r:
        st.subheader("Đánh giá Sản phẩm (REVIEW)")
        with st.form("form_review", clear_on_submit=True):
            r_cust = st.selectbox("Khách hàng đánh giá", list(cust_opts.keys()), key="r_cust")
            r_prod = st.selectbox("Sản phẩm được đánh giá", list(prod_map.keys()), key="r_prod")
            r_rating = st.slider("Điểm đánh giá (1 - 5 sao)", min_value=1, max_value=5, value=5)
            r_content = st.text_area("Nội dung đánh giá")

            if st.form_submit_button("Lưu Đánh giá", type="primary"):
                try:
                    supabase.table("review").insert({
                        "customer_id": cust_opts[r_cust],
                        "product_id": prod_map[r_prod]["product_id"],
                        "rating": int(r_rating),
                        "review_content": r_content.strip() if r_content.strip() else None,
                    }).execute()
                    st.success(f"Đã ghi nhận đánh giá {r_rating} sao thành công!")
                except Exception as e:
                    st.error(f"Lỗi: {e}")
                    # 