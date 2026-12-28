import streamlit as st
import pandas as pd
from datetime import datetime, timezone
from supabase import create_client, Client
from google import genai

st.set_page_config(page_title="Hệ thống CRM & AI Analytics", layout="wide")

@st.cache_resource
def init_supabase() -> Client:
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

supabase = init_supabase()

st.title("Hệ thống Nhập liệu CRM theo Danh mục Sản phẩm")
st.caption("Kết nối trực tiếp cơ sở dữ liệu PostgreSQL trên Supabase & Tích hợp AI Agent")

tab1, tab2, tab3, tab4 = st.tabs([
    "1. Tạo Khách hàng (CUSTOMER)",
    "2. Tạo Đơn hàng (ORDERS & ORDER_DETAIL)",
    "3. Chăm sóc & Đánh giá (INTERACTION & REVIEW)",
    "4. Trợ lý AI Phân tích CRM"
])

# --- TAB 1: KHÁCH HÀNG ---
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
            city = st.selectbox("Tỉnh / Thành phố", ["Hà Nội", "TP. Hồ Chí Minh", "Đà Nẵng", "Hải Phòng", "Cần Thơ", "Khác"])
            customer_tier = st.selectbox("Hạng khách hàng", ["Lead", "Standard", "Silver", "Gold", "VIP"])

        if st.form_submit_button("Lưu Khách hàng", type="primary"):
            if not full_name.strip():
                st.error("Vui lòng nhập Họ và tên.")
            elif not (phone.strip().isdigit() and len(phone.strip()) == 10):
                st.error("Số điện thoại không hợp lệ! Vui lòng nhập đúng 10 chữ số.")
            else:
                try:
                    supabase.table("customer").insert({
                        "full_name": full_name.strip(),
                        "gender": gender,
                        "phone": phone.strip(),
                        "email": email.strip() if email.strip() else None,
                        "city": city,
                        "customer_tier": customer_tier,
                        "registration_date": datetime.now(timezone.utc).isoformat()
                    }).execute()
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

# --- TAB 2: ĐƠN HÀNG ---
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

            if st.form_submit_button("Tạo Đơn hàng", type="primary"):
                try:
                    res_order = supabase.table("orders").insert({
                        "customer_id": cust_options[sel_cust],
                        "marketplace_id": mkt_options[sel_mkt],
                        "rep_id": rep_options[sel_rep],
                        "order_date": datetime.now(timezone.utc).isoformat(),
                        "order_status": order_status
                    }).execute()
                    new_order_id = res_order.data[0]["order_id"]

                    supabase.table("order_detail").insert({
                        "order_id": new_order_id,
                        "product_id": prod_options[sel_prod]["product_id"],
                        "quantity": int(quantity),
                        "unit_price": float(unit_price),
                        "discount_amount": float(discount_amount)
                    }).execute()
                    st.success(f"Đã tạo thành công Đơn hàng #{new_order_id}!")
                except Exception as e:
                    st.error(f"Lỗi khi tạo đơn hàng: {e}")
    except Exception as e:
        st.error(f"Không thể tải dữ liệu cho Tab 2: {e}")
        # --- TAB 3: CSKH & ĐÁNH GIÁ ---
with tab3:
    col_left, col_right = st.columns(2)
    try:
        customers_t3 = supabase.table("customer").select("customer_id, full_name").order("customer_id", desc=True).execute().data
        products_t3 = supabase.table("product").select("product_id, product_name").execute().data
        categories_t3 = supabase.table("category").select("category_id, category_name").execute().data
        reps_t3 = supabase.table("sales_rep").select("rep_id, full_name").execute().data

        cust_map = {f"{c['customer_id']} - {c['full_name']}": c["customer_id"] for c in customers_t3}
        prod_map_t3 = {f"{p['product_id']} - {p['product_name']}": p["product_id"] for p in products_t3}
        cat_map = {c["category_name"]: c["category_id"] for c in categories_t3}
        rep_map = {r["full_name"]: r["rep_id"] for r in reps_t3}

        with col_left:
            st.subheader("Ghi nhận Tương tác CSKH")
            with st.form("form_interaction", clear_on_submit=True):
                i_cust = st.selectbox("Khách hàng", list(cust_map.keys()), key="i_cust")
                i_rep = st.selectbox("Nhân viên CSKH", list(rep_map.keys()), key="i_rep")
                i_cat = st.selectbox("Danh mục liên quan", list(cat_map.keys()), key="i_cat")
                i_type = st.selectbox("Loại tương tác", ["Tư vấn", "Khiếu nại", "Hậu mãi", "Upsell"])
                i_channel = st.selectbox("Kênh liên hệ", ["Zalo", "Hotline", "Email", "Facebook", "Livechat"])
                i_outcome = st.selectbox("Kết quả xử lý", ["Đã giải quyết", "Đang theo dõi", "Chuyển cấp trên", "Thành công"])
                i_notes = st.text_area("Ghi chú chi tiết", placeholder="VD: Khách phàn nàn giao hàng chậm...")

                if st.form_submit_button("Lưu Tương tác", type="primary"):
                    try:
                        supabase.table("customer_interaction").insert({
                            "customer_id": cust_map[i_cust],
                            "rep_id": rep_map[i_rep],
                            "category_id": cat_map[i_cat],
                            "interaction_date": datetime.now(timezone.utc).isoformat(),
                            "interaction_type": i_type,
                            "channel": i_channel,
                            "outcome": i_outcome,
                            "notes": i_notes.strip()
                        }).execute()
                        st.success("Đã lưu lịch sử tương tác CSKH!")
                    except Exception as e:
                        st.error(f"Lỗi khi lưu tương tác: {e}")

        with col_right:
            st.subheader("Ghi nhận Đánh giá (Review)")
            with st.form("form_review", clear_on_submit=True):
                r_cust = st.selectbox("Khách hàng đánh giá", list(cust_map.keys()), key="r_cust")
                r_prod = st.selectbox("Sản phẩm", list(prod_map_t3.keys()), key="r_prod")
                r_rating = st.slider("Số sao đánh giá", min_value=1, max_value=5, value=5)
                r_content = st.text_area("Nội dung đánh giá", placeholder="VD: Sản phẩm dùng tốt...")

                if st.form_submit_button("Lưu Đánh giá", type="primary"):
                    try:
                        supabase.table("review").insert({
                            "customer_id": cust_map[r_cust],
                            "product_id": prod_map_t3[r_prod],
                            "rating": int(r_rating),
                            "review_content": r_content.strip(),
                            "review_date": datetime.now(timezone.utc).isoformat()
                        }).execute()
                        st.success("Đã lưu đánh giá sản phẩm!")
                    except Exception as e:
                        st.error(f"Lỗi khi lưu đánh giá: {e}")
    except Exception as e:
        st.error(f"Không thể tải dữ liệu cho Tab 3: {e}")

# --- TAB 4: AI AGENT PHÂN TÍCH CRM ---
with tab4:
    st.subheader("🤖 Trợ lý AI Phân tích Dữ liệu CRM")
    st.caption("Tự động đọc dữ liệu Đánh giá (Review) và Tương tác CSKH từ Supabase để phân tích.")

    col_q1, col_q2 = st.columns(2)
    sample_q = ""
    if col_q1.button("📉 Khách hàng đang phàn nàn nhiều nhất về vấn đề gì?"):
        sample_q = "Khách hàng đang phàn nàn nhiều nhất về vấn đề gì qua các đánh giá thấp sao và lịch sử CSKH? Đề xuất 3 giải pháp khắc phục."
    if col_q2.button("⭐ Tóm tắt tình hình CSKH và nhóm sản phẩm cần chú ý"):
        sample_q = "Tóm tắt tình hình chăm sóc khách hàng hiện tại và chỉ ra các sản phẩm có điểm đánh giá thấp cần ưu tiên cải thiện."

    user_question = st.text_input("Đặt câu hỏi phân tích cho AI Agent:", value=sample_q, placeholder="VD: Những vấn đề nào đang khiến khách hàng đánh giá 1-2 sao?")

    if st.button("Phân tích ngay", type="primary") or sample_q:
        if not user_question.strip():
            st.warning("Vui lòng nhập câu hỏi trước khi phân tích.")
        else:
            with st.spinner("AI Agent đang truy xuất dữ liệu từ Supabase và phân tích..."):
                try:
                    reviews = supabase.table("review").select("rating, review_content, product_id").limit(50).execute().data
                    interactions = supabase.table("customer_interaction").select("interaction_type, channel, notes, outcome").limit(50).execute().data
                    products_ai = supabase.table("product").select("product_id, product_name, brand").execute().data

                    prod_lookup = {p["product_id"]: p["product_name"] for p in products_ai}
                    for r in reviews:
                        r["product_name"] = prod_lookup.get(r["product_id"], "Không rõ")

                    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                    prompt = f"""
                    Bạn là chuyên gia phân tích dữ liệu CRM. Hãy dựa HOÀN TOÀN vào dữ liệu thực tế dưới đây để trả lời câu hỏi bằng tiếng Việt.
                    Trình bày ngắn gọn, có gạch đầu dòng, nêu rõ tên sản phẩm hoặc vấn đề cụ thể và kết thúc bằng 2-3 đề xuất hành động.
                    - Dữ liệu Đánh giá (review): {reviews}
                    - Dữ liệu CSKH (customer_interaction): {interactions}
                    Câu hỏi: {user_question}
                    """
                    response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
                    st.success("Phân tích hoàn tất!")
                    st.markdown(response.text)
                except Exception as e:
                    st.error(f"Đã xảy ra lỗi: {e}")
