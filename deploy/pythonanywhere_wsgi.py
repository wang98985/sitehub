"""PythonAnywhere WSGI 配置示例。

把 <username> 替换成你的 PythonAnywhere 用户名，然后粘贴到
Web 标签生成的 WSGI 配置文件中。
"""
import os
import sys

path = "/home/<username>/sitehub"
if path not in sys.path:
    sys.path.insert(0, path)

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ.setdefault("DJANGO_ENV", "prod")

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
