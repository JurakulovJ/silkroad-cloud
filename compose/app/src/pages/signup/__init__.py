"""pages/signup"""
from features.auth import SIGNUP_FORM


def render(req, user):
    req.page(user, "Sign up", SIGNUP_FORM, flash=req.flash_from_query())
