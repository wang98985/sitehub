"""备份数据库：SQLite 直接复制，MySQL 使用 mysqldump。"""
import gzip
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "备份当前数据库到 backups/ 目录"

    def handle(self, *args, **options):
        db = settings.DATABASES["default"]
        engine = db["ENGINE"]
        backup_dir = Path(settings.BASE_DIR) / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

        if engine.endswith("sqlite3"):
            source = Path(db["NAME"])
            if not source.exists():
                raise CommandError(f"SQLite 数据库不存在：{source}")
            target = backup_dir / f"db-{stamp}.sqlite3"
            shutil.copy2(source, target)
            self.stdout.write(self.style.SUCCESS(f"已备份到 {target}"))
            return

        if engine.endswith("mysql"):
            name = db["NAME"]
            user = db["USER"]
            password = db["PASSWORD"]
            host = db["HOST"] or "localhost"
            port = str(db.get("PORT") or "3306")
            target = backup_dir / f"db-{stamp}.sql.gz"

            env = os.environ.copy()
            if password:
                env["MYSQL_PWD"] = password
            cmd = [
                "mysqldump",
                "--host",
                host,
                "--port",
                port,
                "--user",
                user,
                "--single-transaction",
                "--default-character-set=utf8mb4",
                name,
            ]
            result = subprocess.run(cmd, capture_output=True, env=env)
            if result.returncode != 0:
                raise CommandError(
                    "mysqldump 失败：" + result.stderr.decode("utf-8", "ignore")[:500]
                )
            with gzip.open(target, "wb") as fh:
                fh.write(result.stdout)
            self.stdout.write(self.style.SUCCESS(f"已备份到 {target}"))
            return

        raise CommandError(f"不支持的数据库引擎：{engine}")
