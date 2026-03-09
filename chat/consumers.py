import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import ChatRoom, Message
from django.contrib.auth.models import User

class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_name = self.scope['url_route']['kwargs']['room_name']
        self.room_group_name = f'chat_{self.room_name}'
        self.user = self.scope['user']

        if self.user.is_authenticated:
            # Join room group
            await self.channel_layer.group_add(
                self.room_group_name,
                self.channel_name
            )
            await self.accept()
            
            # Broadcast user joined
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'user_status',
                    'username': self.user.username,
                    'status': 'online'
                }
            )
        else:
            await self.close()

    async def disconnect(self, close_code):
        if self.user.is_authenticated:
            # Broadcast user left
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'user_status',
                    'username': self.user.username,
                    'status': 'offline'
                }
            )
            # Leave room group
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name
            )

    # Receive message from WebSocket
    async def receive(self, text_data):
        text_data_json = json.loads(text_data)
        message_type = text_data_json.get('type', 'chat_message')

        if message_type == 'chat_message':
            message = text_data_json['message']
            
            # Save message to database
            msg_obj = await self.save_message(self.user, self.room_name, message)

            # Send message to room group
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'chat_message',
                    'msg_id': msg_obj.id,
                    'message': message,
                    'username': self.user.username,
                    'timestamp': msg_obj.timestamp.strftime('%Y-%m-%d %H:%M:%S')
                }
            )
        elif message_type == 'typing':
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'typing_status',
                    'username': self.user.username,
                    'is_typing': text_data_json['is_typing']
                }
            )
        elif message_type == 'delete_message':
            msg_id = text_data_json['msg_id']
            success = await self.delete_message_db(self.user, msg_id)
            if success:
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'message_deleted',
                        'msg_id': msg_id
                    }
                )
        elif message_type == 'react_message':
            msg_id = text_data_json['msg_id']
            reaction = text_data_json['reaction']
            success = await self.react_message_db(msg_id, reaction)
            if success:
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'message_reacted',
                        'msg_id': msg_id,
                        'reaction': reaction
                    }
                )

    # Receive message from room group
    async def chat_message(self, event):
        payload = {
            'type': 'chat_message',
            'msg_id': event['msg_id'],
            'message': event['message'],
            'username': event['username'],
            'timestamp': event['timestamp']
        }
        if 'attachment_url' in event:
            payload['attachment_url'] = event['attachment_url']
            payload['attachment_type'] = event['attachment_type']

        # Send message to WebSocket
        await self.send(text_data=json.dumps(payload))

    async def typing_status(self, event):
        await self.send(text_data=json.dumps({
            'type': 'typing',
            'username': event['username'],
            'is_typing': event['is_typing']
        }))

    async def user_status(self, event):
        await self.send(text_data=json.dumps({
            'type': 'user_status',
            'username': event['username'],
            'status': event['status']
        }))

    async def message_deleted(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message_deleted',
            'msg_id': event['msg_id']
        }))

    async def message_reacted(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message_reacted',
            'msg_id': event['msg_id'],
            'reaction': event['reaction']
        }))

    @database_sync_to_async
    def save_message(self, user, room_name, message):
        room = ChatRoom.objects.get(name=room_name)
        return Message.objects.create(sender=user, room=room, message=message)

    @database_sync_to_async
    def delete_message_db(self, user, msg_id):
        try:
            msg = Message.objects.get(id=msg_id, sender=user)
            msg.is_deleted = True
            msg.save()
            return True
        except Message.DoesNotExist:
            return False

    @database_sync_to_async
    def react_message_db(self, msg_id, reaction):
        try:
            msg = Message.objects.get(id=msg_id)
            if reaction == msg.reaction:
                msg.reaction = None # Toggle off
            else:
                msg.reaction = reaction
            msg.save()
            return True
        except Message.DoesNotExist:
            return False
