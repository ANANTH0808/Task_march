from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .models import ChatRoom, Message
from django.contrib.auth.decorators import login_required
from .models import ChatRoom, Message

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        if username:
            # Ultra-easy registration/login: just username!
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_unusable_password()  # No password needed
                user.save()
            
            # Since we don't have a password for this ultra-easy auth, we manually log them in
            # We must specify the backend since Django requires it for manual login
            from django.contrib.auth.backends import ModelBackend
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            return redirect('chat_rooms')

    return render(request, 'chat/login.html')

def register_view(request):
    # Simply redirect to login for this easy auth flow
    return redirect('login')

def logout_view(request):
    logout(request)
    return redirect('login')

@login_required
def chat_rooms(request):
    if request.method == 'POST':
        room_name = request.POST.get('room_name')
        if room_name:
            ChatRoom.objects.get_or_create(name=room_name)
            return redirect('chat_room', room_name=room_name)
    rooms = ChatRoom.objects.all()
    return render(request, 'chat/chat_rooms.html', {'rooms': rooms})

@login_required
def chat_room(request, room_name):
    room, created = ChatRoom.objects.get_or_create(name=room_name)
    rooms = ChatRoom.objects.all()
    messages = room.messages.select_related('sender').all()
    return render(request, 'chat/chat_room.html', {
        'room': room,
        'rooms': rooms,
        'messages': messages,
    })

@login_required
def upload_attachment(request, room_name):
    if request.method == 'POST' and request.FILES.get('file'):
        file_obj = request.FILES['file']
        attachment_type = request.POST.get('attachment_type', 'file')

        room, _ = ChatRoom.objects.get_or_create(name=room_name)
        msg_obj = Message.objects.create(
            sender=request.user,
            room=room,
            message='',
            attachment=file_obj,
            attachment_type=attachment_type
        )

        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f'chat_{room_name}',
            {
                'type': 'chat_message',
                'msg_id': msg_obj.id,
                'message': '',
                'username': request.user.username,
                'timestamp': msg_obj.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                'attachment_url': msg_obj.attachment.url,
                'attachment_type': attachment_type
            }
        )
        return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'}, status=400)
