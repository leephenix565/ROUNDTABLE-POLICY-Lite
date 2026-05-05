from agents.llm_client import LLMClient


def _config(tmp_path):
    return {
        "model": {
            "model_name": "deepseek-v4-flash",
            "temperature": 0.0,
            "top_p": 1.0,
            "api_key_env": "DEEPSEEK_API_KEY_TEST_ONLY",
            "base_url_env": "DEEPSEEK_BASE_URL_TEST_ONLY",
            "max_retries": 1,
        },
        "paths": {"cache_dir": str(tmp_path / "cache")},
    }


def test_mock_client_returns_deterministic_json(tmp_path):
    client = LLMClient(_config(tmp_path), mock_mode=True, phase="test")
    output = client.chat_json(
        "Role: Sentiment Analyst.",
        "Task category: sentiment_cls\nAllowed labels if any: ['positive', 'negative', 'neutral']\nContext:\n\nQuestion:\nClassify: Profit improved.\nReturn strict JSON",
        128,
    )
    assert output["final_answer"] == "positive"
    assert output["risk_flags"] == ["mock_mode"]


def test_cache_key_is_stable(tmp_path):
    client = LLMClient(_config(tmp_path), mock_mode=True)
    key1 = client.cache_key("sys", "user", 100, {"x": 1})
    key2 = client.cache_key("sys", "user", 100, {"x": 1})
    assert key1 == key2


def test_mock_client_uses_cache_on_repeat(tmp_path):
    client = LLMClient(_config(tmp_path), mock_mode=True)
    first = client.chat_json("sys", "Task category: table_text_qa\nContext: Revenue was 10.\nQuestion: What was revenue?\nReturn strict JSON", 100)
    assert client.last_call_info["cached"] is False
    second = client.chat_json("sys", "Task category: table_text_qa\nContext: Revenue was 10.\nQuestion: What was revenue?\nReturn strict JSON", 100)
    assert client.last_call_info["cached"] is True
    assert first == second


def test_missing_api_key_returns_structured_fallback(tmp_path, monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY_TEST_ONLY", raising=False)
    client = LLMClient(_config(tmp_path), mock_mode=False)
    output = client.chat_json("sys", "user", 100)
    assert output["final_answer"] == ""
    assert "missing_api_key" in output["risk_flags"]
