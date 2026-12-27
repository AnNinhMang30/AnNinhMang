import streamlit as st

st.title("Phát hiện bất thường lưu lượng mạng")
file = st.file_uploader("Tải file CSV chứa flow", type="csv")
if file:
    st.info("Chưa có mô hình. Cần huấn luyện trước.")
