from shared.lib import esc
from shared.ui import SCENE

LOGIN_FORM = """<div class='auth'><p class='crumb'>Account / Log in</p><h1>Welcome back</h1>
<p>Log in to share project files with your tutors and download course materials.</p>
<form method='post' action='/login'><label for='username'>Username</label><input id='username' name='username' placeholder='e.g. anna.b' required autocomplete='username'>
<label for='password'>Password</label><input id='password' name='password' type='password' placeholder='Your password' required autocomplete='current-password'>
<p><button>Log in</button></p></form><p class='muted'>No account? <a href='/signup'>Sign up</a>.
Five wrong passwords lock the account for 15 minutes.</p></div>""" + SCENE

SIGNUP_FORM = """<div class='auth'><p class='crumb'>Account / Sign up</p><h1>Create your account</h1>
<p>Join as a student, or ask for staff access and an administrator will review it.</p>
<form method='post' action='/signup'><label for='username'>Username</label>
<input id='username' name='username' placeholder='e.g. anna.b' required pattern='[a-z0-9][a-z0-9._\\-]{2,31}' title='3-32 lowercase letters, digits, dot, dash or underscore' autocomplete='username'>
<div class='row'><div><label for='password'>Password</label><input id='password' name='password' type='password' placeholder='12+ characters' required minlength='12' autocomplete='new-password'></div>
<div><label for='password2'>Repeat password</label><input id='password2' name='password2' type='password' placeholder='Same again' required minlength='12' autocomplete='new-password'></div></div>
<label for='role'>I am</label><select id='role' name='role'><option value='student'>a student</option>
<option value='staff'>staff (needs administrator approval)</option></select>
<p><button>Create account</button></p></form>
<p class='muted'>Password: at least 12 characters with 3 of lowercase, uppercase, digit and symbol, not containing your username.</p></div>""" + SCENE


def logout_button(csrf):
    return (f'<form method="post" action="/logout"><input type="hidden" name="csrf" value="{esc(csrf)}">'
            '<button class="light">Log out</button></form>')
