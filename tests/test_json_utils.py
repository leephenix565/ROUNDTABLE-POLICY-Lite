from agents.json_utils import parse_json_object, role_fallback_output, strip_markdown_fences


def test_raw_json_parses():
    parsed = parse_json_object('{"final_answer": "12.5%", "self_confidence": 0.8}')
    assert parsed["final_answer"] == "12.5%"
    assert parsed["self_confidence"] == 0.8


def test_fenced_json_parses():
    text = '```json\n{"final_answer": "positive"}\n```'
    parsed = parse_json_object(text)
    assert parsed["final_answer"] == "positive"
    assert strip_markdown_fences(text) == '{"final_answer": "positive"}'


def test_json_with_extra_text_is_extracted():
    text = 'Here is the answer: {"final_answer": "neutral", "nested": {"x": 1}} done.'
    parsed = parse_json_object(text)
    assert parsed["final_answer"] == "neutral"
    assert parsed["nested"]["x"] == 1


def test_malformed_json_returns_fallback():
    parsed = parse_json_object("not json")
    assert parsed["final_answer"] == ""
    assert parsed["self_confidence"] == 0.0
    assert parsed["metadata"]["parse_failed"] is True


def test_role_fallback_output_shape():
    output = role_fallback_output("risk_analyst", "table_text_qa", "api_failure")
    assert output["role"] == "risk_analyst"
    assert output["task_category"] == "table_text_qa"
    assert output["final_answer"] == ""
    assert output["self_confidence"] == 0.0
    assert "api_failure" in output["risk_flags"]
