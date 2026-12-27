"""Run via stdin on first deployment. Redirect stdout to root-only agent env."""

import main, secrets

rows = main.read("rows", [])
assert not rows and main.read("admin")["initial"]
token = secrets.token_urlsafe(32)
main.save(
    "rows",
    [
        dict(
            id=secrets.token_hex(10),
            name="Kanban · 云服务器",
            kind="服务器",
            category="自托管",
            account="kanban.zhipinerp.com",
            currency="CNY",
            token=main.digest(token),
        )
    ],
)
print("KANBAN_TOKEN=" + token)
