import json
from datetime import date
from urllib.parse import urlencode
from urllib.request import urlopen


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
