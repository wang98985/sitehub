"""CSV 站点导入。"""
import csv
import io

from django.db import transaction
from django.utils.text import slugify

from apps.core.utils import sanitize_html

from .models import Category, Site, Tag
from .validators import validate_site_url, validate_slug

MAX_ROWS = 500

FIELDS = {
    "name": ("name", "站点名称", "名称"),
    "slug": ("slug", "标识"),
    "url": ("url", "站点地址", "地址"),
    "category": ("category", "分类", "分类名称", "分类标识"),
    "tags": ("tags", "标签"),
    "description": ("description", "描述", "一句话描述"),
    "detail": ("detail", "详细介绍"),
    "status": ("status", "状态"),
    "is_featured": ("is_featured", "精选"),
    "sort_order": ("sort_order", "排序"),
    "seo_title": ("seo_title", "SEO标题"),
    "seo_description": ("seo_description", "SEO描述"),
}

STATUS_MAP = {
    "": Site.Status.ACTIVE,
    "0": Site.Status.HIDDEN,
    "1": Site.Status.ACTIVE,
    "2": Site.Status.MAINTENANCE,
    "正常": Site.Status.ACTIVE,
    "active": Site.Status.ACTIVE,
    "隐藏": Site.Status.HIDDEN,
    "hidden": Site.Status.HIDDEN,
    "维护": Site.Status.MAINTENANCE,
    "维护中": Site.Status.MAINTENANCE,
    "maintenance": Site.Status.MAINTENANCE,
}

TRUE_VALUES = {"1", "true", "yes", "y", "是", "选中"}


def _pick(row, keys):
    for key in keys:
        if key in row and row[key] is not None:
            value = str(row[key]).strip()
            if value:
                return value
    return ""


def _unique_tag_slug(name, used):
    base = slugify(name)[:30] or "tag"
    candidate = base
    index = 2
    while candidate in used or Tag.objects.filter(slug=candidate).exists():
        candidate = f"{base[:26]}-{index}"
        index += 1
    used.add(candidate)
    return candidate


def _read_text(uploaded_file):
    raw = uploaded_file.read()
    for encoding in ("utf-8-sig", "gbk", "utf-8"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("无法识别文件编码，请使用 UTF-8 或 GBK 编码的 CSV。")


def import_sites_from_csv(uploaded_file, user) -> tuple[int, list[str]]:
    """解析并导入 CSV。任何一行出错都会中止，返回 (成功数, 错误列表)。"""
    try:
        content = _read_text(uploaded_file)
    except ValueError as exc:
        return 0, [str(exc)]

    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames:
        return 0, ["CSV 缺少表头。"]
    reader.fieldnames = [name.strip() for name in reader.fieldnames if name]

    rows = []
    for index, raw_row in enumerate(reader, start=2):
        row = {
            (key or "").strip(): (value if value is not None else "")
            for key, value in raw_row.items()
        }
        if not any(str(value).strip() for value in row.values()):
            continue
        if len(rows) >= MAX_ROWS:
            return 0, [f"单次最多导入 {MAX_ROWS} 行，请拆分文件。"]
        rows.append((index, row))

    if not rows:
        return 0, ["CSV 中没有可导入的数据行。"]

    errors: list[str] = []
    prepared: list[dict] = []
    seen_slugs: set[str] = set()
    seen_urls: set[str] = set()
    categories = {c.slug: c for c in Category.objects.all()}
    categories.update({c.name: c for c in Category.objects.all()})

    for line_no, row in rows:
        prefix = f"第 {line_no} 行"
        name = _pick(row, FIELDS["name"])
        if not name:
            errors.append(f"{prefix}：缺少站点名称。")
            continue

        url = _pick(row, FIELDS["url"])
        if not url:
            errors.append(f"{prefix}：缺少站点地址。")
            continue
        if "://" not in url:
            url = f"https://{url}"
        try:
            validate_site_url(url)
        except Exception as exc:  # noqa: BLE001 - 汇总为导入错误
            errors.append(f"{prefix}：{exc}")
            continue
        if url in seen_urls or Site.objects.filter(url=url).exists():
            errors.append(f"{prefix}：站点地址重复 {url}")
            continue
        seen_urls.add(url)

        category_value = _pick(row, FIELDS["category"])
        category = categories.get(category_value)
        if not category:
            errors.append(
                f"{prefix}：分类「{category_value}」不存在，请先在后台创建分类。"
            )
            continue

        raw_slug = _pick(row, FIELDS["slug"]).lower()
        if raw_slug:
            try:
                validate_slug(raw_slug)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{prefix}：{exc}")
                continue
            if raw_slug in seen_slugs or Site.objects.filter(slug=raw_slug).exists():
                errors.append(f"{prefix}：标识「{raw_slug}」已被占用。")
                continue
            slug = raw_slug
        else:
            base = slugify(name)[:90] or "site"
            slug = base
            index = 2
            while slug in seen_slugs or Site.objects.filter(slug=slug).exists():
                slug = f"{base}-{index}"
                index += 1
        seen_slugs.add(slug)

        status_value = _pick(row, FIELDS["status"]).lower()
        if status_value not in STATUS_MAP:
            errors.append(f"{prefix}：状态「{status_value}」无效，可用 0/1/2。")
            continue

        sort_value = _pick(row, FIELDS["sort_order"])
        try:
            sort_order = int(sort_value) if sort_value else 0
        except ValueError:
            errors.append(f"{prefix}：排序必须是整数。")
            continue

        description = _pick(row, FIELDS["description"])
        if len(description) > 300:
            errors.append(f"{prefix}：描述不能超过 300 字。")
            continue

        tags_value = _pick(row, FIELDS["tags"])
        tag_names = []
        for part in tags_value.replace("，", ",").replace("|", ",").replace("；", ",").replace(";", ",").split(","):
            tag_name = part.strip()
            if tag_name and tag_name not in tag_names:
                tag_names.append(tag_name[:30])

        prepared.append(
            {
                "name": name[:100],
                "slug": slug,
                "url": url,
                "category": category,
                "description": description,
                "detail": sanitize_html(_pick(row, FIELDS["detail"])),
                "status": STATUS_MAP[status_value],
                "is_featured": _pick(row, FIELDS["is_featured"]).lower()
                in TRUE_VALUES,
                "sort_order": sort_order,
                "seo_title": _pick(row, FIELDS["seo_title"])[:150],
                "seo_description": _pick(row, FIELDS["seo_description"])[:300],
                "tag_names": tag_names,
            }
        )

    if errors:
        return 0, errors

    created = 0
    with transaction.atomic():
        tag_cache = {tag.name: tag for tag in Tag.objects.all()}
        used_tag_slugs: set[str] = set()
        for item in prepared:
            site = Site.objects.create(
                name=item["name"],
                slug=item["slug"],
                url=item["url"],
                category=item["category"],
                description=item["description"],
                detail=item["detail"],
                status=item["status"],
                is_featured=item["is_featured"],
                sort_order=item["sort_order"],
                seo_title=item["seo_title"],
                seo_description=item["seo_description"],
                created_by=user,
            )
            tags = []
            for tag_name in item["tag_names"]:
                tag = tag_cache.get(tag_name)
                if not tag:
                    tag = Tag.objects.create(
                        name=tag_name,
                        slug=_unique_tag_slug(tag_name, used_tag_slugs),
                    )
                    tag_cache[tag_name] = tag
                tags.append(tag)
            if tags:
                site.tags.set(tags)
            created += 1

    return created, []
