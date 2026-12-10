"""站点模块表单。"""
from django import forms
from django.utils.text import slugify

from apps.core.forms import BootstrapFormMixin
from apps.core.models import Announcement
from apps.core.utils import sanitize_html

from .models import Category, Site, Tag
from .validators import validate_site_url, validate_slug


def _auto_slug(name: str, model, instance=None, fallback="item") -> str:
    base = slugify(name)[:90] or fallback
    candidate = base
    index = 2
    qs = model.objects.all()
    if instance and instance.pk:
        qs = qs.exclude(pk=instance.pk)
    while qs.filter(slug=candidate).exists():
        candidate = f"{base}-{index}"
        index += 1
    return candidate


class SiteForm(BootstrapFormMixin, forms.ModelForm):
    slug = forms.CharField(
        label="标识",
        required=False,
        max_length=100,
        help_text="用于详情页地址，留空将自动生成。仅小写字母、数字、连字符。",
    )
    url = forms.CharField(
        label="站点地址",
        max_length=500,
        help_text="例如 https://tools.example.com",
    )
    tags = forms.ModelMultipleChoiceField(
        label="标签",
        queryset=Tag.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = Site
        fields = [
            "name",
            "slug",
            "url",
            "logo",
            "description",
            "detail",
            "category",
            "tags",
            "status",
            "is_featured",
            "open_in_new_tab",
            "sort_order",
            "seo_title",
            "seo_description",
        ]
        widgets = {
            "description": forms.TextInput(
                attrs={"placeholder": "一句话介绍这个站点"}
            ),
            "detail": forms.Textarea(
                attrs={"rows": 6, "placeholder": "支持基础 HTML，保存时会自动清洗"}
            ),
            "logo": forms.ClearableFileInput(attrs={"accept": "image/*"}),
        }

    def clean_name(self):
        return self.cleaned_data["name"].strip()

    def clean_url(self):
        value = (self.cleaned_data.get("url") or "").strip()
        if value and "://" not in value:
            value = f"https://{value}"
        validate_site_url(value)
        qs = Site.objects.filter(url=value)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("该站点地址已存在。")
        return value

    def clean_slug(self):
        raw = (self.cleaned_data.get("slug") or "").strip().lower()
        if raw:
            validate_slug(raw)
            qs = Site.objects.filter(slug=raw)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError("该标识已被占用。")
            return raw
        return _auto_slug(self.cleaned_data.get("name", ""), Site, self.instance, "site")

    def clean_detail(self):
        return sanitize_html(self.cleaned_data.get("detail", ""))


class CategoryForm(BootstrapFormMixin, forms.ModelForm):
    slug = forms.CharField(
        label="标识",
        required=False,
        max_length=50,
        help_text="用于分类页地址，留空自动生成。",
    )

    class Meta:
        model = Category
        fields = ["name", "slug", "icon", "description", "sort_order", "is_visible"]
        widgets = {
            "icon": forms.TextInput(attrs={"placeholder": "bi-grid"}),
            "description": forms.TextInput(attrs={"placeholder": "分类说明（可选）"}),
        }

    def clean_name(self):
        return self.cleaned_data["name"].strip()

    def clean_slug(self):
        raw = (self.cleaned_data.get("slug") or "").strip().lower()
        if raw:
            validate_slug(raw)
            qs = Category.objects.filter(slug=raw)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError("该标识已被占用。")
            return raw
        return _auto_slug(
            self.cleaned_data.get("name", ""), Category, self.instance, "category"
        )


class TagForm(BootstrapFormMixin, forms.ModelForm):
    slug = forms.CharField(label="标识", required=False, max_length=30)

    class Meta:
        model = Tag
        fields = ["name", "slug"]

    def clean_name(self):
        return self.cleaned_data["name"].strip()

    def clean_slug(self):
        raw = (self.cleaned_data.get("slug") or "").strip().lower()
        if raw:
            validate_slug(raw)
            qs = Tag.objects.filter(slug=raw)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError("该标识已被占用。")
            return raw
        return _auto_slug(self.cleaned_data.get("name", ""), Tag, self.instance, "tag")


class SiteImportForm(BootstrapFormMixin, forms.Form):
    file = forms.FileField(
        label="CSV 文件",
        help_text="UTF-8 编码，单次最多 500 行。表头支持中英文，可先下载模板。",
        widget=forms.ClearableFileInput(attrs={"accept": ".csv,text/csv"}),
    )

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        if not uploaded.name.lower().endswith(".csv"):
            raise forms.ValidationError("请上传 .csv 文件。")
        if uploaded.size > 2 * 1024 * 1024:
            raise forms.ValidationError("文件不能超过 2MB。")
        return uploaded


class AnnouncementForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Announcement
        fields = [
            "title",
            "content",
            "level",
            "is_active",
            "is_pinned",
            "start_at",
            "end_at",
        ]
        widgets = {
            "content": forms.Textarea(attrs={"rows": 5}),
            "start_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
            "end_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("start_at", "end_at"):
            self.fields[name].input_formats = [
                "%Y-%m-%dT%H:%M",
                "%Y-%m-%d %H:%M",
                "%Y-%m-%dT%H:%M:%S",
            ]

    def clean_content(self):
        return sanitize_html(self.cleaned_data.get("content", ""))

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_at"), cleaned.get("end_at")
        if start and end and end <= start:
            raise forms.ValidationError("失效时间必须晚于生效时间。")
        return cleaned
