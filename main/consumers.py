# main/consumers.py
import json
from channels.generic.websocket import AsyncWebsocketConsumer

class LeadsConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()
        await self.send(text_data=json.dumps({
            'message': 'Leads sahifasiga WebSocket ulandi!'
        }))

    async def receive(self, text_data):
        data = json.loads(text_data)
        await self.send(text_data=json.dumps({
            'message': f"Qabul qilindi: {data.get('message')}"
        }))
