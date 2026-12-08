import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# 与一脉相传一致：本地 .env 优先加载，不覆盖已有环境变量
_env_file = BASE_DIR / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#") or "=" not in _line:
            continue
        _k, _v = _line.split("=", 1)
        os.environ.setdefault(_k.strip(), _v.strip())

DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "fupan.db"

for _d in (DATA_DIR, UPLOAD_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# hy3，OpenAI 兼容接口
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://tokenhub.tencentmaas.com/v1")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_MODEL = os.environ.get("LLM_MODEL", "hy3")
LLM_TIMEOUT = int(os.environ.get("LLM_TIMEOUT", "180"))
# hy3 是 reasoning 模型，reasoning_content 会占用大量输出额度，4096 会导致正文为空
LLM_MAX_TOKENS = int(os.environ.get("LLM_MAX_TOKENS", "8192"))

MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_SOURCE_CHARS = 60_000

WEB_DIR = BASE_DIR.parent / "web"
