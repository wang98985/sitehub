from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("", views.overview, name="overview"),
    path("sites/", views.site_list, name="site_list"),
    path("sites/new/", views.site_create, name="site_create"),
    path("sites/import/", views.site_import, name="site_import"),
    path(
        "sites/import/template/",
        views.site_import_template,
        name="site_import_template",
    ),
    path("sites/<int:pk>/edit/", views.site_edit, name="site_edit"),
    path("sites/<int:pk>/delete/", views.site_delete, name="site_delete"),
    path("sites/bulk/", views.site_bulk, name="site_bulk"),
    path("categories/", views.category_list, name="category_list"),
    path("categories/new/", views.category_create, name="category_create"),
    path("categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
    path("tags/", views.tag_list, name="tag_list"),
    path("tags/new/", views.tag_create, name="tag_create"),
    path("tags/<int:pk>/edit/", views.tag_edit, name="tag_edit"),
    path("tags/<int:pk>/delete/", views.tag_delete, name="tag_delete"),
    path("announcements/", views.announcement_list, name="announcement_list"),
    path("announcements/new/", views.announcement_create, name="announcement_create"),
    path(
        "announcements/<int:pk>/edit/",
        views.announcement_edit,
        name="announcement_edit",
    ),
    path(
        "announcements/<int:pk>/delete/",
        views.announcement_delete,
        name="announcement_delete",
    ),
    path("analytics/", views.analytics, name="analytics"),
    path("analytics/export/", views.analytics_export, name="analytics_export"),
    path("settings/", views.settings_view, name="settings"),
    path("users/", views.user_list, name="user_list"),
    path("users/new/", views.user_create, name="user_create"),
    path("users/<int:pk>/toggle/", views.user_toggle, name="user_toggle"),
    path("users/<int:pk>/role/", views.user_role, name="user_role"),
    path("logs/", views.logs, name="logs"),
    path("health/", views.health, name="health"),
    path("health/check-all/", views.health_check_all, name="health_check_all"),
    path("health/check/<int:pk>/", views.health_check_one, name="health_check_one"),
]
