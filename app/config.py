"""Application settings, read from environment variables.

Keeping settings in one place means no secret is hard-coded in the routers
and the same code can run on a laptop or on a server with different values.
"""
import os
from pathlib import Path

BASE_DIR: Path = Path(__file__).resolve().parent.parent

# Where the SQLite file lives. Defaults to ./loans.db in the project root.
DATABASE_PATH: str = os.getenv("DATABASE_PATH", str(BASE_DIR / "loans.db"))

# The secret bearer token that clients must send. CHANGE IT in real use:
#   export API_TOKEN="a-long-random-string"
API_TOKEN: str = os.getenv("API_TOKEN", "dev-token-change-me")
