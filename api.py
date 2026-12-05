import json
from datetime import date
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def read_json(request, timeout):
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


class LetiApi:
    base_url = "https://digital.etu.ru/api/mobile/"

    def schedule(self, group):
        params = urlencode({"groupNumber": group, "joinWeeks": "true"})
        data = read_json(self.base_url + "schedule?" + params, 10)
        if not isinstance(data, dict):
            raise ValueError("Ожидался объект JSON с группами.")
        if group not in data:
            return None
        return data[group]["days"]

    def semester(self):
        data = read_json(self.base_url + "semester?scheduleId=publicated", 10)
        first = date.fromisoformat(data["startDate"][:10])
        last = date.fromisoformat(data["endDate"][:10])
        return first, last


class TelegramApi:
    def __init__(self, token):
        self.base_url = f"https://api.telegram.org/bot{token}/"

    def call(self, method, params):
        form = urlencode(params).encode("utf-8")
        request = Request(self.base_url + method, data=form)
        data = read_json(request, 35)
        if not isinstance(data, dict):
            raise ValueError("Ожидался объект JSON от Telegram.")
        if data.get("ok") is not True:
            raise ValueError("Telegram отклонил запрос.")
        return data["result"]

    def updates(self, offset):
        updates = self.call("getUpdates", {
            "offset": offset, "timeout": 25, "allowed_updates": '["message"]',
        })
        if not isinstance(updates, list):
            raise ValueError("Ожидался список обновлений Telegram.")
        return updates

    def send(self, chat_id, text):
        while len(text) > 4000:
            end = text.rfind("\n", 0, 4000)
            if end <= 0:
                end = 4000
            self.call("sendMessage", {"chat_id": chat_id, "text": text[:end]})
            text = text[end:].lstrip("\n")
        if text:
            self.call("sendMessage", {"chat_id": chat_id, "text": text})
