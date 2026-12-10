"""根据 DJANGO_ENV 选择开发或生产配置。

优先读取环境变量；若未设置，则从项目根目录的 .env 读取，
避免命令行（migrate/collectstatic/定时任务）误用开发配置。
"""
import os
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

environ.Env.read_env(BASE_DIR / ".env")

_env = os.environ.get("DJANGO_ENV", "dev").strip().lower()
if _env in {"prod", "production"}:
    from .prod import *  # noqa: F401,F403
else:
    from .dev import *  # noqa: F401,F403
