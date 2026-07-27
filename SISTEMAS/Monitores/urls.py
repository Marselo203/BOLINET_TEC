from django.urls import path
from . import views

urlpatterns = [
    path("", views.status, name="index"),
    path("health/", views.health_all),
    path("health/<str:stream_name>/", views.health_one),
    path("status/", views.status),
]
