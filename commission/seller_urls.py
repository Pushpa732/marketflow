from django.urls import path

from . import views

app_name = "my_commission"

urlpatterns = [
    path("", views.my_commission, name="list"),
    path("<int:pk>/", views.my_statement, name="statement"),
]