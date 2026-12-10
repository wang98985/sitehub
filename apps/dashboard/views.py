"""管理后台视图。"""
import csv
import io
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from apps.core.forms import SettingsForm
from apps.core.models import Announcement, AuditLog
from apps.core.services import log_action
from apps.core.utils import csv_safe
from apps.sites.forms import (
    AnnouncementForm,
    CategoryForm,
    SiteForm,
    SiteImportForm,
    TagForm,
)
from apps.sites.importers import import_sites_from_csv
from apps.sites.models import (
    Category,
    ClickDailyStat,
    ClickLog,
    Site,
    Tag,
)
from apps.sites.services import check_site, invalidate_public_cache

from .decorators import (
    ADMIN_GROUP,
    EDITOR_GROUP,
    admin_required,
    editor_required,
    is_admin,
)
from .forms import UserCreateForm

PAGE_SIZE = 20


def _paginate(request, queryset, per_page=PAGE_SIZE):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get("page"))


def _safe_next(request, fallback):
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(
        target,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return target
    return fallback


@ratelimit(key="ip", rate="10/m", method="POST", block=True)
def login_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("dashboard:overview")

    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        allowed = (
            user.is_superuser
            or user.is_staff
            or user.groups.filter(name=EDITOR_GROUP).exists()
        )
        if not allowed:
            form.add_error(None, "该账号没有后台访问权限。")
        else:
            auth_login(request, user)
            log_action(request, "login", "user", user.pk)
            messages.success(request, f"欢迎回来，{user.get_username()}。")
            return redirect(_safe_next(request, reverse("dashboard:overview")))

    return render(
        request,
        "dashboard/login.html",
        {
            "form": form,
            "next": request.GET.get("next", ""),
        },
    )


@login_required
@require_POST
def logout_view(request):
    log_action(request, "logout", "user", request.user.pk)
    auth_logout(request)
    messages.info(request, "已安全退出。")
    return redirect("dashboard:login")


def _date_series(start_date, days, rows):
    mapping = {row["date"]: row["total"] for row in rows}
    labels, values = [], []
    for offset in range(days):
        day = start_date + timedelta(days=offset)
        labels.append(day.strftime("%m-%d"))
        values.append(mapping.get(day, 0))
    return labels, values


@editor_required
def overview(request):
    today = timezone.localdate()
    week_start = today - timedelta(days=6)

    site_counts = Site.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status=Site.Status.ACTIVE)),
        maintenance=Count("id", filter=Q(status=Site.Status.MAINTENANCE)),
        hidden=Count("id", filter=Q(status=Site.Status.HIDDEN)),
    )
    today_clicks = (
        ClickDailyStat.objects.filter(date=today).aggregate(total=Sum("clicks"))[
            "total"
        ]
        or 0
    )
    week_rows = list(
        ClickDailyStat.objects.filter(date__gte=week_start)
        .values("date")
        .annotate(total=Sum("clicks"))
        .order_by("date")
    )
    labels, values = _date_series(week_start, 7, week_rows)

    context = {
        "site_counts": site_counts,
        "category_count": Category.objects.count(),
        "today_clicks": today_clicks,
        "week_clicks": sum(values),
        "trend_labels": labels,
        "trend_values": values,
        "top_sites": Site.objects.select_related("category").order_by("-click_count")[:8],
        "recent_sites": Site.objects.select_related("category").order_by("-created_at")[:5],
        "recent_logs": AuditLog.objects.select_related("actor")[:8],
    }
    return render(request, "dashboard/overview.html", context)


@editor_required
def site_list(request):
    qs = Site.objects.select_related("category").prefetch_related("tags")
    keyword = (request.GET.get("q") or "").strip()
    status = request.GET.get("status", "")
    category_id = request.GET.get("category", "")

    if keyword:
        qs = qs.filter(
            Q(name__icontains=keyword)
            | Q(url__icontains=keyword)
            | Q(description__icontains=keyword)
        )
    if status in {"0", "1", "2"}:
        qs = qs.filter(status=int(status))
    if category_id.isdigit():
        qs = qs.filter(category_id=int(category_id))

    page_obj = _paginate(request, qs)
    context = {
        "page_obj": page_obj,
        "total_count": qs.count(),
        "keyword": keyword,
        "status": status,
        "category_id": category_id,
        "categories": Category.objects.all(),
        "status_tabs": [
            ("", "全部", Site.objects.count()),
            ("1", "正常", Site.objects.filter(status=Site.Status.ACTIVE).count()),
            (
                "2",
                "维护中",
                Site.objects.filter(status=Site.Status.MAINTENANCE).count(),
            ),
            ("0", "隐藏", Site.objects.filter(status=Site.Status.HIDDEN).count()),
        ],
    }
    return render(request, "dashboard/site_list.html", context)


def _save_site_form(request, instance=None):
    form = SiteForm(
        request.POST or None, request.FILES or None, instance=instance
    )
    if request.method == "POST":
        if form.is_valid():
            site = form.save(commit=False)
            if instance is None:
                site.created_by = request.user
            site.save()
            form.save_m2m()
            invalidate_public_cache()
            log_action(
                request,
                "update" if instance else "create",
                "site",
                site.pk,
                {"name": site.name, "url": site.url},
            )
            messages.success(
                request, f"站点「{site.name}」已{'保存' if instance else '创建'}。"
            )
            return redirect("dashboard:site_list")
        messages.error(request, "请检查表单中的错误。")
    return render(
        request,
        "dashboard/site_form.html",
        {
            "form": form,
            "is_edit": instance is not None,
            "site": instance,
        },
    )


@editor_required
def site_create(request):
    return _save_site_form(request)


@admin_required
def site_import(request):
    form = SiteImportForm(request.POST or None, request.FILES or None)
    errors = []
    if request.method == "POST" and form.is_valid():
        created, errors = import_sites_from_csv(request.FILES["file"], request.user)
        if not errors:
            invalidate_public_cache()
            log_action(
                request,
                "import",
                "site",
                "",
                {"count": created, "source": "csv"},
            )
            messages.success(request, f"成功导入 {created} 个站点。")
            return redirect("dashboard:site_list")
        messages.error(request, "导入失败，未写入任何数据，请修正后重试。")
    return render(
        request,
        "dashboard/site_import.html",
        {"form": form, "errors": errors},
    )


@admin_required
def site_import_template(request):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["站点名称", "标识", "站点地址", "分类", "标签", "描述", "状态", "精选", "排序"]
    )
    writer.writerow(
        [
            "示例站点",
            "example-site",
            "https://example.com",
            "开发工具",
            "常用|效率",
            "一句话描述",
            "1",
            "否",
            "10",
        ]
    )
    response = HttpResponse(
        "\ufeff" + buffer.getvalue(), content_type="text/csv; charset=utf-8"
    )
    response["Content-Disposition"] = 'attachment; filename="sitehub-import-template.csv"'
    return response


@editor_required
def site_edit(request, pk):
    site = get_object_or_404(Site, pk=pk)
    return _save_site_form(request, site)


@admin_required
@require_POST
def site_delete(request, pk):
    site = get_object_or_404(Site, pk=pk)
    name = site.name
    log_action(request, "delete", "site", site.pk, {"name": name})
    site.delete()
    invalidate_public_cache()
    messages.success(request, f"站点「{name}」已删除。")
    return redirect(_safe_next(request, reverse("dashboard:site_list")))


@editor_required
@require_POST
def site_bulk(request):
    ids = [value for value in request.POST.getlist("ids") if value.isdigit()]
    action = request.POST.get("action")
    if not ids:
        messages.warning(request, "请先选择要操作的站点。")
        return redirect(_safe_next(request, reverse("dashboard:site_list")))

    qs = Site.objects.filter(pk__in=ids)
    count = qs.count()
    if action == "activate":
        qs.update(status=Site.Status.ACTIVE)
        text = f"已上架 {count} 个站点"
    elif action == "deactivate":
        qs.update(status=Site.Status.HIDDEN)
        text = f"已下架 {count} 个站点"
    elif action == "feature":
        qs.update(is_featured=True)
        text = f"已设为精选 {count} 个站点"
    elif action == "unfeature":
        qs.update(is_featured=False)
        text = f"已取消精选 {count} 个站点"
    elif action == "delete":
        if not is_admin(request.user):
            raise PermissionDenied("只有管理员可以批量删除站点。")
        log_action(request, "bulk_delete", "site", "", {"ids": ids, "count": count})
        qs.delete()
        invalidate_public_cache()
        messages.success(request, f"已删除 {count} 个站点。")
        return redirect(_safe_next(request, reverse("dashboard:site_list")))
    else:
        messages.error(request, "未知的批量操作。")
        return redirect(_safe_next(request, reverse("dashboard:site_list")))

    invalidate_public_cache()
    log_action(request, "bulk_update", "site", "", {"action": action, "count": count})
    messages.success(request, f"{text}。")
    return redirect(_safe_next(request, reverse("dashboard:site_list")))


# ---------------------------------------------------------------- 分类


@editor_required
def category_list(request):
    categories = Category.objects.annotate(site_count=Count("sites")).order_by(
        "sort_order", "id"
    )
    return render(request, "dashboard/category_list.html", {"categories": categories})


def _save_category_form(request, instance=None):
    form = CategoryForm(request.POST or None, instance=instance)
    if request.method == "POST":
        if form.is_valid():
            category = form.save()
            invalidate_public_cache()
            log_action(
                request,
                "update" if instance else "create",
                "category",
                category.pk,
                {"name": category.name},
            )
            messages.success(request, f"分类「{category.name}」已保存。")
            return redirect("dashboard:category_list")
        messages.error(request, "请检查表单中的错误。")
    return render(
        request,
        "dashboard/category_form.html",
        {"form": form, "is_edit": instance is not None, "category": instance},
    )


@editor_required
def category_create(request):
    return _save_category_form(request)


@editor_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    return _save_category_form(request, category)


@admin_required
@require_POST
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if category.sites.exists():
        messages.error(request, "该分类下仍有站点，请先迁移或删除站点。")
        return redirect("dashboard:category_list")
    name = category.name
    category.delete()
    invalidate_public_cache()
    log_action(request, "delete", "category", pk, {"name": name})
    messages.success(request, f"分类「{name}」已删除。")
    return redirect("dashboard:category_list")


# ---------------------------------------------------------------- 标签


@editor_required
def tag_list(request):
    tags = Tag.objects.annotate(site_count=Count("sites")).order_by("-site_count", "name")
    return render(request, "dashboard/tag_list.html", {"tags": tags})


def _save_tag_form(request, instance=None):
    form = TagForm(request.POST or None, instance=instance)
    if request.method == "POST":
        if form.is_valid():
            tag = form.save()
            invalidate_public_cache()
            log_action(
                request,
                "update" if instance else "create",
                "tag",
                tag.pk,
                {"name": tag.name},
            )
            messages.success(request, f"标签「{tag.name}」已保存。")
            return redirect("dashboard:tag_list")
        messages.error(request, "请检查表单中的错误。")
    return render(
        request,
        "dashboard/tag_form.html",
        {"form": form, "is_edit": instance is not None, "tag": instance},
    )


@editor_required
def tag_create(request):
    return _save_tag_form(request)


@editor_required
def tag_edit(request, pk):
    tag = get_object_or_404(Tag, pk=pk)
    return _save_tag_form(request, tag)


@admin_required
@require_POST
def tag_delete(request, pk):
    tag = get_object_or_404(Tag, pk=pk)
    name = tag.name
    tag.delete()
    invalidate_public_cache()
    log_action(request, "delete", "tag", pk, {"name": name})
    messages.success(request, f"标签「{name}」已删除。")
    return redirect("dashboard:tag_list")


# ---------------------------------------------------------------- 公告


@editor_required
def announcement_list(request):
    return render(
        request,
        "dashboard/announcement_list.html",
        {"announcements": Announcement.objects.all()},
    )


def _save_announcement_form(request, instance=None):
    form = AnnouncementForm(request.POST or None, instance=instance)
    if request.method == "POST":
        if form.is_valid():
            announcement = form.save()
            log_action(
                request,
                "update" if instance else "create",
                "announcement",
                announcement.pk,
                {"title": announcement.title},
            )
            messages.success(request, "公告已保存。")
            return redirect("dashboard:announcement_list")
        messages.error(request, "请检查表单中的错误。")
    return render(
        request,
        "dashboard/announcement_form.html",
        {
            "form": form,
            "is_edit": instance is not None,
            "announcement": instance,
        },
    )


@editor_required
def announcement_create(request):
    return _save_announcement_form(request)


@editor_required
def announcement_edit(request, pk):
    announcement = get_object_or_404(Announcement, pk=pk)
    return _save_announcement_form(request, announcement)


@editor_required
@require_POST
def announcement_delete(request, pk):
    announcement = get_object_or_404(Announcement, pk=pk)
    title = announcement.title
    announcement.delete()
    log_action(request, "delete", "announcement", pk, {"title": title})
    messages.success(request, f"公告「{title}」已删除。")
    return redirect("dashboard:announcement_list")


# ---------------------------------------------------------------- 统计


def _analytics_data(days):
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    rows = list(
        ClickDailyStat.objects.filter(date__gte=start)
        .values("date")
        .annotate(total=Sum("clicks"))
        .order_by("date")
    )
    labels, values = _date_series(start, days, rows)

    device_rows = list(
        ClickLog.objects.filter(created_at__date__gte=start)
        .values("device")
        .annotate(total=Count("id"))
        .order_by("-total")
    )
    device_map = {
        "desktop": "桌面",
        "mobile": "手机",
        "tablet": "平板",
        "bot": "机器人",
        "": "未知",
    }
    device_labels = [device_map.get(row["device"], row["device"] or "未知") for row in device_rows]
    device_values = [row["total"] for row in device_rows]

    top_rows = list(
        ClickDailyStat.objects.filter(date__gte=start)
        .values("site__name")
        .annotate(total=Sum("clicks"))
        .order_by("-total")[:10]
    )
    top_labels = [row["site__name"] for row in top_rows]
    top_values = [row["total"] for row in top_rows]

    referer_rows = list(
        ClickLog.objects.filter(created_at__date__gte=start)
        .exclude(referer="")
        .values("referer")
        .annotate(total=Count("id"))
        .order_by("-total")[:10]
    )

    total_clicks = sum(values)
    unique_visitors = (
        ClickLog.objects.filter(created_at__date__gte=start)
        .values("ip_hash")
        .distinct()
        .count()
    )

    return {
        "start": start,
        "labels": labels,
        "values": values,
        "total_clicks": total_clicks,
        "unique_visitors": unique_visitors,
        "device_labels": device_labels,
        "device_values": device_values,
        "top_labels": top_labels,
        "top_values": top_values,
        "referers": referer_rows,
        "top_rows": top_rows,
    }


@editor_required
def analytics(request):
    try:
        days = int(request.GET.get("range", 7))
    except (TypeError, ValueError):
        days = 7
    if days not in {7, 30, 90}:
        days = 7
    data = _analytics_data(days)
    data["days"] = days
    return render(request, "dashboard/analytics.html", data)


@admin_required
def analytics_export(request):
    try:
        days = int(request.GET.get("range", 7))
    except (TypeError, ValueError):
        days = 7
    if days not in {7, 30, 90}:
        days = 7
    data = _analytics_data(days)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["日期", "点击量"])
    for label, value in zip(data["labels"], data["values"], strict=False):
        writer.writerow([csv_safe(label), value])
    writer.writerow([])
    writer.writerow(["站点", "点击量"])
    for label, value in zip(data["top_labels"], data["top_values"], strict=False):
        writer.writerow([csv_safe(label), value])

    log_action(request, "export", "analytics", "", {"days": days})
    response = HttpResponse(
        "\ufeff" + buffer.getvalue(), content_type="text/csv; charset=utf-8"
    )
    filename = f"sitehub-clicks-{timezone.localdate():%Y%m%d}-{days}d.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


# ---------------------------------------------------------------- 设置


@admin_required
def settings_view(request):
    form = SettingsForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_action(request, "update", "settings", "", {"keys": list(form.cleaned_data)})
        messages.success(request, "系统设置已保存。")
        return redirect("dashboard:settings")
    if request.method == "POST":
        messages.error(request, "请检查表单中的错误。")
    return render(request, "dashboard/settings.html", {"form": form})


# ---------------------------------------------------------------- 用户


@admin_required
def user_list(request):
    users = list(
        User.objects.prefetch_related("groups").order_by("-is_superuser", "username")
    )
    for user in users:
        group_names = {group.name for group in user.groups.all()}
        if user.is_superuser:
            user.display_role = "超级管理员"
            user.role_value = "admin"
        elif ADMIN_GROUP in group_names:
            user.display_role = "管理员"
            user.role_value = "admin"
        elif EDITOR_GROUP in group_names:
            user.display_role = "运营"
            user.role_value = "editor"
        else:
            user.display_role = "未分配"
            user.role_value = "editor"

    page_obj = _paginate(request, users)
    return render(
        request,
        "dashboard/user_list.html",
        {
            "page_obj": page_obj,
            "total_count": len(users),
            "editor_group": EDITOR_GROUP,
            "admin_group": ADMIN_GROUP,
        },
    )


@admin_required
def user_create(request):
    form = UserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        log_action(
            request,
            "create",
            "user",
            user.pk,
            {"username": user.username, "role": form.cleaned_data["role"]},
        )
        messages.success(request, f"用户「{user.username}」已创建。")
        return redirect("dashboard:user_list")
    if request.method == "POST":
        messages.error(request, "请检查表单中的错误。")
    return render(request, "dashboard/user_form.html", {"form": form})


def _guard_user_management(request, target):
    if target.pk == request.user.pk:
        raise PermissionDenied("不能修改自己的账号状态或角色。")
    if target.is_superuser and not request.user.is_superuser:
        raise PermissionDenied("不能修改超级管理员。")


@admin_required
@require_POST
def user_toggle(request, pk):
    target = get_object_or_404(User, pk=pk)
    _guard_user_management(request, target)
    target.is_active = not target.is_active
    target.save(update_fields=["is_active"])
    log_action(
        request,
        "toggle_active",
        "user",
        target.pk,
        {"username": target.username, "is_active": target.is_active},
    )
    messages.success(
        request,
        f"用户「{target.username}」已{'启用' if target.is_active else '禁用'}。",
    )
    return redirect("dashboard:user_list")


@admin_required
@require_POST
def user_role(request, pk):
    target = get_object_or_404(User, pk=pk)
    _guard_user_management(request, target)
    role = request.POST.get("role")
    if role not in {"editor", "admin"}:
        messages.error(request, "未知的角色。")
        return redirect("dashboard:user_list")

    group_name = ADMIN_GROUP if role == "admin" else EDITOR_GROUP
    group, _ = Group.objects.get_or_create(name=group_name)
    target.groups.set([group])
    target.is_staff = True
    target.save(update_fields=["is_staff"])
    log_action(
        request,
        "change_role",
        "user",
        target.pk,
        {"username": target.username, "role": role},
    )
    messages.success(request, f"用户「{target.username}」角色已更新。")
    return redirect("dashboard:user_list")


# ---------------------------------------------------------------- 审计日志


@editor_required
def logs(request):
    qs = AuditLog.objects.select_related("actor")
    if not is_admin(request.user):
        qs = qs.filter(actor=request.user)
    action = (request.GET.get("action") or "").strip()
    if action:
        qs = qs.filter(action=action)
    page_obj = _paginate(request, qs, 30)
    return render(
        request,
        "dashboard/logs.html",
        {
            "page_obj": page_obj,
            "selected_action": action,
            "actions": AuditLog.objects.values_list("action", flat=True)
            .distinct()
            .order_by("action"),
        },
    )


# ---------------------------------------------------------------- 健康检查


@editor_required
def health(request):
    qs = Site.objects.select_related("category").order_by("health_status", "name")
    page_obj = _paginate(request, qs, 30)
    return render(request, "dashboard/health.html", {"page_obj": page_obj})


@editor_required
@require_POST
def health_check_all(request):
    sites = Site.objects.filter(status=Site.Status.ACTIVE)
    ok_count = 0
    fail_count = 0
    for site in sites:
        record = check_site(site, timeout=5)
        if record.is_ok:
            ok_count += 1
        else:
            fail_count += 1
    log_action(
        request,
        "health_check",
        "site",
        "",
        {"ok": ok_count, "fail": fail_count, "scope": "all"},
    )
    messages.success(
        request, f"健康检查完成：正常 {ok_count} 个，异常 {fail_count} 个。"
    )
    return redirect("dashboard:health")


@editor_required
@require_POST
def health_check_one(request, pk):
    site = get_object_or_404(Site, pk=pk)
    record = check_site(site, timeout=5)
    log_action(
        request,
        "health_check",
        "site",
        site.pk,
        {"ok": record.is_ok, "status": record.http_status},
    )
    if record.is_ok:
        messages.success(request, f"「{site.name}」访问正常。")
    else:
        messages.error(request, f"「{site.name}」访问异常：{record.error or '未知错误'}")
    return redirect("dashboard:health")
