from apps.accounts.models import Role, User
from apps.accounts.roles import ensure_roles


def make_user(username, role_slug="employee", password="Password@123", **extra):
    ensure_roles()
    role = Role.objects.get(slug=role_slug)
    user = User(
        username=username,
        first_name=extra.pop("first_name", username.title()),
        last_name=extra.pop("last_name", "User"),
        email=extra.pop("email", f"{username}@example.com"),
        employee_code=extra.pop("employee_code", f"T{abs(hash(username)) % 90000 + 10000}"),
        role=role,
        department=extra.pop("department", "Engineering"),
        designation=extra.pop("designation", "Engineer"),
        **extra,
    )
    user.set_password(password)
    user.save()
    return user
