from django.urls import path
from . import views

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.chat_rooms, name='chat_rooms'),
    path('chat/<str:room_name>/', views.chat_room, name='chat_room'),
    path('chat/<str:room_name>/upload/', views.upload_attachment, name='upload_attachment'),
]
