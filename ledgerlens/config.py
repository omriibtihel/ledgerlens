"""Configuration, lue une seule fois depuis l'environnement (fichier .env accepté).

Aucun autre module ne lit `os.environ` : la configuration est passée explicitement
par la racine de composition (`bootstrap.py`), ce qui rend chaque composant
testable avec ses propres réglages.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    """Lecture minimale d'un fichier .env (CLE=valeur), sans écraser l'environnement."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///data/ledgerlens.db"
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "openai/gpt-oss-120b"
    llm_api_key: str = field(default="", repr=False)
    ocr_enabled: bool = True
    ocr_lang: str = "fra"
    agent_max_steps: int = 6
    cors_origins: tuple[str, ...] = ("http://localhost:5173",)

    @classmethod
    def from_env(cls, env_file: str | Path = ".env") -> Settings:
        _load_dotenv(Path(env_file))
        e = os.environ
        return cls(
            database_url=e.get("LEDGERLENS_DATABASE_URL", cls.database_url),
            llm_base_url=e.get("LEDGERLENS_LLM_BASE_URL", cls.llm_base_url),
            llm_model=e.get("LEDGERLENS_LLM_MODEL", cls.llm_model),
            llm_api_key=e.get("LEDGERLENS_LLM_API_KEY") or e.get("GROQ_API_KEY", ""),
            ocr_enabled=e.get("LEDGERLENS_OCR", "1") not in ("0", "false", "non"),
            ocr_lang=e.get("LEDGERLENS_OCR_LANG", cls.ocr_lang),
            agent_max_steps=int(e.get("LEDGERLENS_AGENT_MAX_STEPS", cls.agent_max_steps)),
            cors_origins=tuple(
                o.strip() for o in e.get("LEDGERLENS_CORS_ORIGINS", ",".join(cls.cors_origins)).split(",") if o.strip()
            ),
        )
