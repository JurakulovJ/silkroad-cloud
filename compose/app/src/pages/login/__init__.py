"""pages/login"""
from features.auth import LOGIN_FORM


def render(req, user):
    req.page(user, "Log in", LOGIN_FORM, flash=req.flash_from_query())
