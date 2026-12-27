"""Run on the AICollection host with separate read and push credentials."""
import json
import os
from urllib.request import Request, urlopen


def request(url, token, body=None):
    req = Request(url, data=body, headers={
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "User-Agent": "Kanban-Kick-Reporter/1.0",
    })
    with urlopen(req, timeout=12) as response:
        return json.load(response)


if __name__ == "__main__":
    data = request("http://127.0.0.1:8000/v1/public/kick/balances",
                   os.environ["EF__KICK_BALANCE_TOKEN"])["data"]
    points = {key: data[key] for key in ("instant", "next_day") if key in data}
    request("https://kanban.zhipinerp.com/api/kick-report",
            os.environ["KANBAN_KICK_PUSH"], json.dumps(points).encode())
