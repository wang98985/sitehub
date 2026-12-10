#!/usr/bin/env bash
# PythonAnywhere 部署脚本（SQLite 模式）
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

[ -n "${VIRTUAL_ENV:-}" ] || fail "请先激活虚拟环境：source /home/<username>/.virtualenvs/sitehub/bin/activate"
if [ -f .env ] && grep -q "YOUR_DB_PASSWORD" .env; then
  fail ".env 中仍存在 YOUR_DB_PASSWORD，请先替换"
fi

export DJANGO_ENV=prod

if [ ! -f .env ]; then
  USERNAME="$(whoami)"
  DOMAIN="${USERNAME}.pythonanywhere.com"
  SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')"
  CLICK_SALT="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
  cat > .env <<EOF
DJANGO_ENV=prod
DEBUG=False
SECRET_KEY=${SECRET_KEY}
ALLOWED_HOSTS=${DOMAIN}
CSRF_TRUSTED_ORIGINS=https://${DOMAIN}
CLICK_IP_SALT=${CLICK_SALT}
SITE_BASE_URL=https://${DOMAIN}
TRUST_X_FORWARDED_FOR=True
CLICK_DEDUPE_SECONDS=10
CLICK_LOG_RETENTION_DAYS=180
EOF
  chmod 600 .env
  echo "已生成 .env（SQLite 模式，域名 ${DOMAIN}）"
fi

grep -q "^DJANGO_ENV=prod" .env || fail ".env 中 DJANGO_ENV 必须为 prod"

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
echo "  1. 运行 python manage.py createsuperuser 创建后台账号"
echo "  2. Web 标签选择 Manual configuration / Python 3.10+"
echo "  3. WSGI 文件替换为 deploy/pythonanywhere_wsgi.py 内容，用户名改为 $(whoami)"
echo "  4. Static files 添加 /media/ -> /home/$(whoami)/sitehub/media"
echo "  5. 点击 Reload，访问 /dashboard/login/"
