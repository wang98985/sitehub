from django.urls import path

from . import views

app_name = "public"

urlpatterns = [
    path("", views.home, name="home"),
    path("category/<slug:slug>/", views.category_detail, name="category"),
    path("site/<slug:slug>/", views.site_detail, name="site_detail"),
    path("search/", views.search, name="search"),
    path("announcements/", views.announcements, name="announcement_list"),
    path("about/", views.about, name="about"),
    path("go/<slug:slug>/", views.go, name="go"),
]
