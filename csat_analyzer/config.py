import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    llm_base_url: str
    llm_model: str
    llm_timeout: int
    service_description_path: Path
    output_dir: Path
    vanilla_version: str


def load_config() -> Config:
    return Config(
        llm_base_url=os.environ.get("CSAT_LLM_BASE_URL", "http://localhost:8336/v1"),
        llm_model=os.environ.get("CSAT_LLM_MODEL", "gemma4"),
        llm_timeout=int(os.environ.get("CSAT_LLM_TIMEOUT", "3600")),
        service_description_path=Path(
            os.environ.get("CSAT_SERVICE_DESCRIPTION", "service-description.txt")
        ).expanduser().resolve(),
        output_dir=Path(os.environ.get("CSAT_OUTPUT_DIR", "./output")).expanduser().resolve(),
        vanilla_version=os.environ.get("CSAT_VANILLA_VERSION", "4.18.0"),
    )
