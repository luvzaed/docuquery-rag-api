"""Create local configuration without overwriting existing database settings."""
import secrets
import shutil
from pathlib import Path

from dotenv import dotenv_values, set_key

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def setup_env(project_root: Path = PROJECT_ROOT) -> bool:
    env_file = project_root / ".env"
    if not env_file.exists():
        shutil.copyfile(project_root / ".env.example", env_file)
    values = dotenv_values(env_file)
    current_key = values.get("API_KEY") or ""
    if len(current_key) < 32 or current_key.startswith("replace-"):
        set_key(str(env_file), "API_KEY", secrets.token_urlsafe(32))
        return True
    return False


if __name__ == "__main__":
    created = setup_env()
    print("A random API_KEY was saved in .env." if created else "An existing API_KEY was preserved.")
    print("Existing database settings were preserved. Check DATABASE_URL in .env before starting.")
