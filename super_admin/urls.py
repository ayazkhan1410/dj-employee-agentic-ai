from django.contrib import admin
from django.urls import path

from . import views

app_name = "super_admin"
staff = admin.site.admin_view

urlpatterns = [
    path("chroma/", staff(views.chroma), name="chroma"),
    path("workspace/", staff(views.workspace), name="workspace"),
    path("workspace/filters/<int:pk>/remove/", staff(views.remove_filter), name="remove_filter"),
    path("workspace/bookmarks/<int:pk>/", staff(views.bookmark), name="bookmark"),
    path("customers/<int:pk>/", staff(views.customer), name="customer"),
    path("recycle/", staff(views.recycle), name="recycle"),
    path("recycle/<uuid:pk>/restore/", staff(views.restore_batch), name="restore"),
    path("activity/", staff(views.activity), name="activity"),
]
