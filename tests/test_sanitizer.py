"""Tests for PII regex sanitization."""

from md_sanitizer import sanitize_markdown


def test_phone_redacted():
    text = "联系电话：13812345678，备用：138-1234-5678"
    result, stats = sanitize_markdown(text)
    assert "[PHONE_REDACTED]" in result
    assert "13812345678" not in result
    assert stats["PHONE_REDACTED"] == 2


def test_id_card_redacted():
    text = "身份证号：110105199001011234"
    result, stats = sanitize_markdown(text)
    assert "[ID_REDACTED]" in result
    assert "110105199001011234" not in result


def test_email_redacted():
    text = "邮箱：test@example.com"
    result, stats = sanitize_markdown(text)
    assert "[EMAIL_REDACTED]" in result
    assert "test@example.com" not in result


def test_amount_redacted():
    text = "总投资额2.5亿元，一期投入￥5000万"
    result, stats = sanitize_markdown(text)
    assert "[AMOUNT_REDACTED]" in result
    assert stats["AMOUNT_REDACTED"] >= 1


def test_case_number_redacted():
    text = "案号：(2023)京0105民初12345号"
    result, stats = sanitize_markdown(text)
    assert "[CASE_NO_REDACTED]" in result


def test_no_false_positive_on_normal_text():
    text = "本项目位于云南省大理市，面积约500亩。"
    result, stats = sanitize_markdown(text)
    total = sum(stats.values())
    assert total == 0
    assert result == text
