#!/usr/bin/env bash
# Render 构建脚本
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate
python manage.py createcachetable
python manage.py ensure_admin
