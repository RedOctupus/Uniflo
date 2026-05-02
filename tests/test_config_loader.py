from __future__ import annotations

from pathlib import Path

from uniflo.config.loader import load_config, resolve_config_env_vars


def test_load_config_supports_legacy_toml_and_env_refs(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-deepseek-key")
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        """
[llm]
model = "deepseek-reasoner"
base_url = "https://api.deepseek.com"
api_key = "env:DEEPSEEK_API_KEY"
max_tokens = 8192
temperature = 0.0
""".strip(),
        encoding="utf-8",
    )

    config = resolve_config_env_vars(load_config(config_path))

    assert config.agents.defaults.model == "deepseek-reasoner"
    assert config.agents.defaults.provider == "deepseek"
    assert config.get_provider_name() == "deepseek"
    assert config.get_api_key() == "test-deepseek-key"
    assert config.get_api_base() == "https://api.deepseek.com"
