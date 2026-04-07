import json
import os
import threading
from pathlib import Path
from typing import Dict, List, Optional

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib

from pydantic import BaseModel, Field


def get_project_root() -> Path:
    return Path(__file__).resolve().parents[2]


PROJECT_ROOT = get_project_root()
WORKSPACE_ROOT = PROJECT_ROOT / "workspace"


class LLMSettings(BaseModel):
    model: str = Field(..., description="Model name")
    base_url: str = Field(..., description="API base URL")
    api_key: str = Field(..., description="API key")
    max_tokens: int = Field(4096, description="Maximum number of tokens per request")
    max_input_tokens: Optional[int] = Field(
        None,
        description="Maximum input tokens to use across all requests (None for unlimited)",
    )
    temperature: float = Field(1.0, description="Sampling temperature")
    api_type: str = Field(..., description="Azure, Openai, or Ollama")
    api_version: str = Field(..., description="Azure Openai version if AzureOpenai")


class ProxySettings(BaseModel):
    server: str = Field(None, description="Proxy server address")
    username: Optional[str] = Field(None, description="Proxy username")
    password: Optional[str] = Field(None, description="Proxy password")


class SearchSettings(BaseModel):
    engine: str = Field(default="Google", description="Search engine the llm to use")
    fallback_engines: List[str] = Field(
        default_factory=lambda: ["DuckDuckGo", "Baidu", "Bing"],
        description="Fallback search engines to try if the primary engine fails",
    )
    retry_delay: int = Field(
        default=60,
        description="Seconds to wait before retrying all engines again after they all fail",
    )
    max_retries: int = Field(
        default=3,
        description="Maximum number of times to retry all engines when all fail",
    )
    lang: str = Field(default="en", description="Language code for search results")
    country: str = Field(default="us", description="Country code for search results")


class RunflowSettings(BaseModel):
    use_data_analysis_agent: bool = Field(
        default=False, description="Enable data analysis agent in run flow"
    )


class BrowserSettings(BaseModel):
    headless: bool = Field(False, description="Whether to run browser in headless mode")
    disable_security: bool = Field(
        True, description="Disable browser security features"
    )
    extra_chromium_args: List[str] = Field(default_factory=list)
    chrome_instance_path: Optional[str] = Field(None)
    wss_url: Optional[str] = Field(None)
    cdp_url: Optional[str] = Field(None)
    proxy: Optional[ProxySettings] = Field(None)
    max_content_length: int = Field(2000)


class SandboxSettings(BaseModel):
    use_sandbox: bool = Field(False)
    image: str = Field("python:3.12-slim")
    work_dir: str = Field("/workspace")
    memory_limit: str = Field("512m")
    cpu_limit: float = Field(1.0)
    timeout: int = Field(300)
    network_enabled: bool = Field(False)


class DaytonaSettings(BaseModel):
    daytona_api_key: str = Field(default="")
    daytona_server_url: Optional[str] = Field("https://app.daytona.io/api")
    daytona_target: Optional[str] = Field("us")
    sandbox_image_name: Optional[str] = Field("whitezxj/sandbox:0.1.0")
    sandbox_entrypoint: Optional[str] = Field(
        "/usr/bin/supervisord -n -c /etc/supervisor/conf.d/supervisord.conf"
    )
    VNC_password: Optional[str] = Field("123456")


class MCPServerConfig(BaseModel):
    type: str = Field(..., description="Server connection type (sse or stdio)")
    url: Optional[str] = Field(None)
    command: Optional[str] = Field(None)
    args: List[str] = Field(default_factory=list)


class MCPSettings(BaseModel):
    server_reference: str = Field("modules.orchestration.runtime.mcp.server")
    servers: Dict[str, MCPServerConfig] = Field(default_factory=dict)

    @classmethod
    def load_server_config(cls) -> Dict[str, MCPServerConfig]:
        config_path = PROJECT_ROOT / "config" / "mcp.json"
        try:
            config_file = config_path if config_path.exists() else None
            if not config_file:
                return {}
            with config_file.open() as f:
                data = json.load(f)
            servers = {}
            for server_id, server_config in data.get("mcpServers", {}).items():
                servers[server_id] = MCPServerConfig(
                    type=server_config["type"],
                    url=server_config.get("url"),
                    command=server_config.get("command"),
                    args=server_config.get("args", []),
                )
            return servers
        except Exception as e:
            raise ValueError(f"Failed to load MCP server config: {e}")


class AppConfig(BaseModel):
    llm: Dict[str, LLMSettings]
    sandbox: Optional[SandboxSettings] = Field(None)
    browser_config: Optional[BrowserSettings] = Field(None)
    search_config: Optional[SearchSettings] = Field(None)
    mcp_config: Optional[MCPSettings] = Field(None)
    run_flow_config: Optional[RunflowSettings] = Field(None)
    daytona_config: Optional[DaytonaSettings] = Field(None)

    model_config = {"arbitrary_types_allowed": True}


class Config:
    _instance = None
    _lock = threading.Lock()
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not self._initialized:
            with self._lock:
                if not self._initialized:
                    self._config = None
                    self._load_initial_config()
                    self._initialized = True

    def reload(self) -> None:
        with self._lock:
            self._load_initial_config()
            self._initialized = True

    @staticmethod
    def _get_config_path() -> Path:
        config_path = PROJECT_ROOT / "config" / "config.toml"
        if config_path.exists():
            return config_path
        example_path = PROJECT_ROOT / "config" / "config.example.toml"
        if example_path.exists():
            return example_path
        raise FileNotFoundError("No configuration file found in config directory")

    def _load_config(self) -> dict:
        with self._get_config_path().open("rb") as f:
            return tomllib.load(f)

    def _load_initial_config(self):
        raw_config = self._load_config()
        base_llm = raw_config.get("llm", {})
        llm_overrides = {
            k: v for k, v in raw_config.get("llm", {}).items() if isinstance(v, dict)
        }

        def resolve_env(val: Optional[str]) -> Optional[str]:
            if not val or not isinstance(val, str):
                return val
            v = val.strip()
            if v.startswith("env:"):
                return os.getenv(v[len("env:") :], "")
            if v.startswith("${") and v.endswith("}"):
                return os.getenv(v[2:-1], "")
            return val

        default_settings = {
            "model": base_llm.get("model"),
            "base_url": base_llm.get("base_url"),
            "api_key": resolve_env(base_llm.get("api_key")),
            "max_tokens": base_llm.get("max_tokens", 4096),
            "max_input_tokens": base_llm.get("max_input_tokens"),
            "temperature": base_llm.get("temperature", 1.0),
            "api_type": base_llm.get("api_type", ""),
            "api_version": base_llm.get("api_version", ""),
        }

        browser_config = raw_config.get("browser", {})
        browser_settings = None
        if browser_config:
            proxy_config = browser_config.get("proxy", {})
            proxy_settings = None
            if proxy_config and proxy_config.get("server"):
                proxy_settings = ProxySettings(
                    **{
                        k: v
                        for k, v in proxy_config.items()
                        if k in ["server", "username", "password"] and v
                    }
                )
            valid_browser_params = {
                k: v
                for k, v in browser_config.items()
                if k in BrowserSettings.__annotations__ and v is not None
            }
            if proxy_settings:
                valid_browser_params["proxy"] = proxy_settings
            if valid_browser_params:
                browser_settings = BrowserSettings(**valid_browser_params)

        search_settings = (
            SearchSettings(**raw_config["search"]) if raw_config.get("search") else None
        )
        sandbox_settings = SandboxSettings(**raw_config.get("sandbox", {}))
        daytona_settings = DaytonaSettings(**raw_config.get("daytona", {}))

        mcp_config = raw_config.get("mcp", {})
        if mcp_config:
            mcp_config["servers"] = MCPSettings.load_server_config()
            mcp_settings = MCPSettings(**mcp_config)
        else:
            mcp_settings = MCPSettings(servers=MCPSettings.load_server_config())

        run_flow_settings = RunflowSettings(**raw_config.get("runflow", {}))

        self._config = AppConfig(
            llm={
                "default": default_settings,
                **{
                    name: {**default_settings, **override_config}
                    for name, override_config in llm_overrides.items()
                },
            },
            sandbox=sandbox_settings,
            browser_config=browser_settings,
            search_config=search_settings,
            mcp_config=mcp_settings,
            run_flow_config=run_flow_settings,
            daytona_config=daytona_settings,
        )

    @property
    def llm(self) -> Dict[str, LLMSettings]:
        return self._config.llm

    @property
    def sandbox(self) -> SandboxSettings:
        return self._config.sandbox

    @property
    def daytona(self) -> DaytonaSettings:
        return self._config.daytona_config

    @property
    def browser_config(self) -> Optional[BrowserSettings]:
        return self._config.browser_config

    @property
    def search_config(self) -> Optional[SearchSettings]:
        return self._config.search_config

    @property
    def mcp_config(self) -> MCPSettings:
        return self._config.mcp_config

    @property
    def run_flow_config(self) -> RunflowSettings:
        return self._config.run_flow_config

    @property
    def workspace_root(self) -> Path:
        return WORKSPACE_ROOT

    @property
    def root_path(self) -> Path:
        return PROJECT_ROOT


config = Config()


__all__ = [
    "PROJECT_ROOT",
    "WORKSPACE_ROOT",
    "AppConfig",
    "BrowserSettings",
    "Config",
    "DaytonaSettings",
    "LLMSettings",
    "MCPServerConfig",
    "MCPSettings",
    "ProxySettings",
    "RunflowSettings",
    "SandboxSettings",
    "SearchSettings",
    "config",
]
