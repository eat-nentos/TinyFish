import os
from dotenv import load_dotenv

load_dotenv()

MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
MAX_CONCURRENCY = int(os.getenv("MAX_CONCURRENCY", "4"))
SOURCE_TIMEOUT_S = float(os.getenv("SOURCE_TIMEOUT_S", "60"))
MAX_CANDIDATES = int(os.getenv("MAX_CANDIDATES", "25"))
VERIFY_TOP_N = int(os.getenv("VERIFY_TOP_N", "10"))
