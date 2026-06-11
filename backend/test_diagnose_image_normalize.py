"""诊断接口图片 Data URL 规范化测试"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from app_services.llm_service import LLMService


def test_strip_data_url_prefix():
    raw = "iVBORw0KGgoAAAANSUhEUg"
    data_url = f"data:image/png;base64,{raw}"
    assert LLMService._normalize_image_base64(data_url) == raw


def test_raw_base64_unchanged():
    raw = "iVBORw0KGgoAAAANSUhEUg"
    assert LLMService._normalize_image_base64(raw) == raw


def test_build_vl_image_url_no_double_prefix():
    raw = "iVBORw0KGgoAAAANSUhEUg"
    data_url = f"data:image/png;base64,{raw}"
    url = LLMService._build_vl_image_url(data_url)
    assert url == f"data:image/jpeg;base64,{raw}"
    assert "data:image/jpeg;base64,data:" not in url


if __name__ == "__main__":
    test_strip_data_url_prefix()
    test_raw_base64_unchanged()
    test_build_vl_image_url_no_double_prefix()
    print("ALL DIAGNOSE IMAGE TESTS PASSED")
