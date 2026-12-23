"""Luồng Dagster cho cùng kết quả với dòng lệnh, và cũng không công bố bản lỗi."""
import pytest

dg = pytest.importorskip("dagster", reason="Dagster là phần tuỳ chọn (requirements-mo-rong.txt)")

import du_lieu_gia  # noqa: E402


@pytest.fixture
def chay(kho_gia, monkeypatch):
    def _chay(thu_muc):
        monkeypatch.setenv("DW_DSN", kho_gia.dsn)
        monkeypatch.setenv("MIMIC_DIR", str(thu_muc))
        from dieu_phoi import defs
        return defs.resolve_job_def("nap_kho").execute_in_process(raise_on_error=False)
    return _chay


def test_nap_thanh_cong(kho_gia, chay):
    ket_qua = chay(kho_gia.thu_muc)
    assert ket_qua.success
    assert kho_gia.mot("SELECT trang_thai FROM meta.etl_run ORDER BY run_id DESC LIMIT 1") == "THÀNH CÔNG"
    assert kho_gia.mot("SELECT COUNT(*) FROM mart.dm_admission") == 27
    kiem_dinh = ket_qua.get_asset_check_evaluations()
    assert len(kiem_dinh) == kho_gia.mot("SELECT COUNT(*) FROM meta.dq_result WHERE run_id = (SELECT MAX(run_id) FROM meta.dq_result)")


def test_vi_pham_muc_chan_thi_khong_cong_bo(kho_gia, chay, tmp_path):
    truoc = kho_gia.mot("SELECT 'mart.dm_admission'::REGCLASS::OID")
    b = du_lieu_gia.tao_bang()
    b["hosp/diagnoses_icd"][0]["icd_code"] = "XX999"
    ket_qua = chay(du_lieu_gia.ghi(b, tmp_path))
    assert not ket_qua.success
    assert "ban_dang_dung" not in {e.step_key for e in ket_qua.get_step_success_events()}
    assert kho_gia.mot("SELECT 'mart.dm_admission'::REGCLASS::OID") == truoc         # vẫn đúng view cũ, chưa bị thay
    kho_gia.xay()                                                                    # lần nạp sau tự dọn phần dở dang
    assert kho_gia.hoi("SELECT nspname FROM pg_namespace WHERE nspname ~ '_(moi|cu)$'") == []
