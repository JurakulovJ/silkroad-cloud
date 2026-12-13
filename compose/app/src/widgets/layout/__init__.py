"""widgets/layout: the page shell - header navigation and flash message."""
from features.auth import logout_button
from shared.lib import esc


def render(user, title, body, flash=None):
    def link(href, label):
        current = ' aria-current="page"' if label == title else ""
        return f'<a href="{href}"{current}>{label}</a>'

    nav = ['<a class="brand" href="/">Silk Road Academy</a>']
    if user:
        nav.append(link("/files", "Files"))
        if user["role"] == "admin":
            nav.append(link("/admin", "Admin"))
        nav.append(f'<span>{esc(user["username"])} <span class="tag {esc(user["role"])}">{esc(user["role"])}</span></span>')
        nav.append(logout_button(user["csrf"]))
    else:
        nav.append(link("/login", "Log in") + link("/signup", "Sign up"))
    msg = ""
    if flash:
        kind, text = flash
        msg = f'<div class="msg {kind}" role="{"alert" if kind == "err" else "status"}">{esc(text)}</div>'
    return ("<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<title>{esc(title)} - Silk Road Academy Portal</title>"
            "<link rel='stylesheet' href='/static/style.css'><script src='/static/app.js'></script></head>"
            f"<body><header>{''.join(nav)}</header><main>{msg}{body}</main></body></html>")
