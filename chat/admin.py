from django.contrib import admin
from .models import ChatRoom, Message

@admin.register(ChatRoom)
class ChatRoomAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_at')
    search_fields = ('name',)

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'room', 'short_message', 'timestamp', 'is_read')
    list_filter = ('room', 'sender', 'is_read', 'timestamp')
    search_fields = ('message', 'sender__username')
    
    def short_message(self, obj):
        return obj.message[:50]
    short_message.short_description = 'Message'
