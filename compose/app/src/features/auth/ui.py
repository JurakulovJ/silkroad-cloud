from shared.lib import esc

LOGIN_FORM = """<div class='card auth'><h1>Log in</h1>
<form method='post' action='/login'><label for='username'>Username</label><input id='username' name='username' required autocomplete='username'>
<label for='password'>Password</label><input id='password' name='password' type='password' required autocomplete='current-password'>
<p><button>Log in</button></p></form><p class='muted'>No account? <a href='/signup'>Sign up</a>.
Five wrong passwords lock the account for 15 minutes.</p></div>"""

SIGNUP_FORM = """<div class='card auth'><h1>Sign up</h1>
<form method='post' action='/signup'><label for='username'>Username</label>
<input id='username' name='username' required pattern='[a-z0-9][a-z0-9._\\-]{2,31}' title='3-32 lowercase letters, digits, dot, dash or underscore' autocomplete='username'>
<label for='password'>Password</label><input id='password' name='password' type='password' required minlength='12' autocomplete='new-password'>
<label for='password2'>Repeat password</label><input id='password2' name='password2' type='password' required minlength='12' autocomplete='new-password'>
<label for='role'>I am</label><select id='role' name='role'><option value='student'>a student</option>
<option value='staff'>staff (needs administrator approval)</option></select>
<p><button>Create account</button></p></form>
<p class='muted'>Password: at least 12 characters with 3 of lowercase, uppercase, digit and symbol, not containing your username.</p></div>"""


def logout_button(csrf):
    return (f'<form method="post" action="/logout"><input type="hidden" name="csrf" value="{esc(csrf)}">'
            '<button class="light">Log out</button></form>')
