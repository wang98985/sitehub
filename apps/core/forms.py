"""公共表单组件。"""
from django import forms

from .services import get_settings_map, set_settings


class BootstrapFormMixin:
    """统一给表单控件加上 Bootstrap 样式与错误态。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs.setdefault("class", "form-select")
            else:
                widget.attrs.setdefault("class", "form-control")
            if self.is_bound and name in self.errors:
                css = widget.attrs.get("class", "")
                if "is-invalid" not in css:
                    widget.attrs["class"] = f"{css} is-invalid"


class SettingsForm(BootstrapFormMixin, forms.Form):
    site_name = forms.CharField(label="平台名称", max_length=80)
    site_description = forms.CharField(
        label="平台描述", max_length=200, required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    footer_text = forms.CharField(
        label="页脚文案", max_length=300, required=False, widget=forms.Textarea(attrs={"rows": 2})
    )
    icp_number = forms.CharField(label="备案号", max_length=80, required=False)
    seo_keywords = forms.CharField(label="SEO 关键词", max_length=200, required=False)
    click_log_retention_days = forms.IntegerField(
        label="点击日志保留天数", min_value=7, max_value=3650
    )
    announcement_enabled = forms.BooleanField(label="启用前台公告", required=False)

    def __init__(self, *args, **kwargs):
        if "initial" not in kwargs:
            data = get_settings_map()
            kwargs["initial"] = {
                "site_name": data.get("site_name", ""),
                "site_description": data.get("site_description", ""),
                "footer_text": data.get("footer_text", ""),
                "icp_number": data.get("icp_number", ""),
                "seo_keywords": data.get("seo_keywords", ""),
                "click_log_retention_days": int(
                    data.get("click_log_retention_days", "180") or 180
                ),
                "announcement_enabled": data.get("announcement_enabled", "1") == "1",
            }
        super().__init__(*args, **kwargs)

    def save(self):
        data = self.cleaned_data
        set_settings(
            {
                "site_name": data["site_name"],
                "site_description": data["site_description"],
                "footer_text": data["footer_text"],
                "icp_number": data["icp_number"],
                "seo_keywords": data["seo_keywords"],
                "click_log_retention_days": data["click_log_retention_days"],
                "announcement_enabled": "1" if data["announcement_enabled"] else "0",
            }
        )
