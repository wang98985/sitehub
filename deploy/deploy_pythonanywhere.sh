#!/usr/bin/env bash
# PythonAnywhere 部署脚本
# 用法：在 PythonAnywhere Bash 控制台、项目根目录执行
#   source /home/<username>/.virtualenvs/sitehub/bin/activate
#   bash deploy/deploy_pythonanywhere.sh
set -euo pipefail

PROJECT_DIR="${1:-$(pwd)}"
cd "$PROJECT_DIR"

fail() {
  echo "ERROR: $1" >&2
  exit 1
}

[ -f .env ] || fail "缺少 .env，请先执行 cp .env.prod .env 并填写数据库密码"
grep -q "YOUR_DB_PASSWORD" .env && fail ".env 中仍存在 YOUR_DB_PASSWORD，请先替换为真实数据库密码"
grep -q "^DJANGO_ENV=prod" .env || fail ".env 中 DJANGO_ENV 必须为 prod"
[ -n "${VIRTUAL_ENV:-}" ] || fail "请先激活虚拟环境：source /home/<username>/.virtualenvs/sitehub/bin/activate"

export DJANGO_ENV=prod

echo "==> 1/5 安装依赖"
pip install -r requirements.txt

echo "==> 2/5 生产配置检查"
python manage.py check --deploy

echo "==> 3/5 数据库迁移与缓存表"
python manage.py migrate
python manage.py createcachetable

echo "==> 4/5 收集静态文件"
python manage.py collectstatic --noinput

echo "==> 5/5 完成"
python manage.py showmigrations sites
echo ""
echo "接下来："
echo "  1. 在 Web 标签点击 Reload"
echo "  2. 在 Static files 添加映射：/media/ -> /home/<username>/sitehub/media"
echo "  3. 开启 Force HTTPS，访问 /dashboard/login/ 验证后台"
