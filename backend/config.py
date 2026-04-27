from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    db_path: str = "data/graph.db"
    upload_dir: str = "data/uploads"

    lm_studio_base_url: str = "http://localhost:1234/v1"
    lm_studio_model: str = "qwen2.5-7b-instruct-1m"

    max_document_chars: int = 12000
    extraction_document_chars: int = 8000
    default_rounds: int = 5
    default_max_agents: int = 8
    llm_timeout_seconds: int = 180
    llm_max_tokens: int = 8192
    llm_disable_thinking: bool = True

    class Config:
        env_prefix = "MINI_MIROFISH_"
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
