"""Giao diện hỏi đáp.   streamlit run tro_ly/app.py"""
import os
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etl import cau_hinh  # noqa: E402
from tro_ly.tro_ly import TroLy, mo_hinh_tu_env  # noqa: E402

st.set_page_config(page_title="Hỏi đáp số liệu nội trú", layout="centered")
st.title("Hỏi đáp số liệu nội trú")
st.caption("Câu hỏi tiếng Việt được chuyển thành SQL chỉ đọc trên schema mart. Luôn xem lại câu SQL trước khi dùng con số.")


@st.cache_resource
def tro_ly():
    cau_hinh.dsn()                                   # nạp .env
    return TroLy(os.environ["TRO_LY_DSN"], mo_hinh_tu_env())


def ve(kq):
    if kq.ly_do:
        st.info(kq.ly_do)
    if kq.nhan_xet:
        st.write(kq.nhan_xet)
    if kq.bang is not None:
        st.dataframe(kq.bang, hide_index=True)
        so = [c for c in kq.bang.columns[1:] if kq.bang[c].dtype.kind in "if"]
        if so and 3 <= len(kq.bang) <= 40:
            st.bar_chart(kq.bang, x=kq.bang.columns[0], y=so[-1])
    if kq.sql and not kq.tu_choi:
        with st.expander(f"Câu SQL đã chạy ({kq.giay} giây)"):
            st.code(kq.sql, language="sql")


lich_su = st.session_state.setdefault("lich_su", [])
for cu in lich_su:
    st.chat_message("user").write(cu.cau_hoi)
    with st.chat_message("assistant"):
        ve(cu)
if cau_hoi := st.chat_input("Ví dụ: Tỷ lệ tái nhập viện theo nhóm tuổi?"):
    st.chat_message("user").write(cau_hoi)
    with st.chat_message("assistant"), st.spinner("Đang truy vấn…"):
        kq = tro_ly().hoi(cau_hoi, [(c.cau_hoi, c.sql) for c in lich_su if c.bang is not None])
        ve(kq)
    lich_su.append(kq)
