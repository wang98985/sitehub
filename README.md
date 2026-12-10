# SiteHub · 多站点统一门户

把分散在不同域名下的自有网站，收进一个统一入口。包含**前台门户**与**管理后台**，定位是“跳板”：不迁移站点内容、不接管各站点账号，只做导航、搜索与点击统计。

## 功能

**前台**
- 首页门户、分类筛选、关键词搜索、精选推荐、公告
- 站点详情、安全跳转 `/go/<slug>/`、点击统计
- 深色模式、移动端适配、SEO（meta / sitemap / robots）

**后台**
- 概览：站点数、今日/7 日点击、Top 站点、最近操作
- 站点管理：增删改查、上下架、精选、排序、Logo、批量操作、CSV 批量导入
- 分类 / 标签 / 公告管理
- 统计分析：点击趋势、站点排行、设备分布、来源、CSV 导出
- 用户与角色：运营 / 管理员，菜单与权限隔离
- 系统设置、审计日志
- 健康检查：单站/批量检测，带 SSRF 防护

## 技术栈

Django 5.2 · Django REST Framework · MySQL / SQLite · Bootstrap 5.3 · HTMX/Alpine 预留 · Chart.js · WhiteNoise

## 本地启动

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

cp .env.example .env               # 本地默认 SQLite，可直接使用
python manage.py migrate
python manage.py seed_demo         # 可选：生成演示数据
python manage.py runserver
```

访问：

- 前台：<http://127.0.0.1:8000/>
- 后台：<http://127.0.0.1:8000/dashboard/login/>

演示账号（`seed_demo` 生成，请上线前修改）：

| 角色 | 账号 | 密码 |
| --- | --- | --- |
| 管理员 | `admin` | `admin12345` |
| 运营 | `editor` | `editor12345` |

## 常用命令

```bash
python manage.py test tests            # 运行测试
python manage.py createsuperuser       # 创建超级管理员
python manage.py seed_demo --reset-passwords
python manage.py check_sites           # 批量健康检查
python manage.py purge_click_logs      # 清理过期点击日志
python manage.py backup_db             # 备份数据库到 backups/
python manage.py collectstatic         # 生产收集静态文件
```

## PythonAnywhere 部署

详细步骤见 [开发文档](docs/开发文档.md) 第 11 章，核心流程：

1. 创建 **Manual configuration** 的 Python Web App。
2. 拉取代码，创建 virtualenv，安装 `requirements.txt`（含 `mysqlclient`）。
3. 在 Databases 标签创建 MySQL，配置 `.env` 的 `DATABASE_URL`。
4. 执行：

```bash
python manage.py migrate
python manage.py createcachetable
python manage.py collectstatic --noinput
python manage.py seed_demo
```

5. 粘贴 [deploy/pythonanywhere_wsgi.py](deploy/pythonanywhere_wsgi.py) 并替换用户名。
6. 配置静态映射：`/static/ -> staticfiles`，`/media/ -> media`。
7. Reload，开启 Force HTTPS。

> 免费账号出站网络受白名单限制，健康检查可能失败；正式上线建议 Hacker 套餐并绑定自定义域名。

## 目录结构

```text
config/            配置、路由、WSGI
apps/
  core/            设置、公告、审计、公共工具
  sites/           站点、分类、标签、点击、健康检查
  public/          前台页面与 sitemap
  dashboard/       后台页面、权限、用户管理
  api/             DRF 接口与分页
templates/         前台/后台/组件模板
static/            CSS、JS、图标
tests/             单元、页面、权限、API 测试
deploy/            PythonAnywhere WSGI 示例
docs/              开发文档
```

## 安全说明

- 站点 URL 仅允许 `http`/`https`，拒绝内网、回环、保留地址与带凭据地址。
- 跳转只使用数据库中已校验的地址，避免开放重定向。
- 健康检查解析 DNS 并拦截私网 IP，重定向目标也会再次校验。
- 富文本使用 bleach 白名单清洗；后台写操作记审计日志。
- 点击日志只保存 IP 哈希，保留期可在后台配置。
- 生产环境启用 HTTPS、安全响应头、CSP、CSRF 与登录限流。

## 说明

演示数据中的站点是公开示例网站，仅用于展示效果。请在后台删除或替换成你自己的站点。
