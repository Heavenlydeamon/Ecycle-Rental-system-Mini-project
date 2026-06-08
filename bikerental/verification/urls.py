from django.urls import path
from . import views

urlpatterns = [
    path('aadhar_verify', views.aadhar_verify_view, name='aadhar_verify'),
]
