from django.urls import path

from .views import chat_list, get_chat

urlpatterns = [
    path("", get_chat),
    path("list/", chat_list),
]
