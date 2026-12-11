from django.contrib.auth import get_user_model

User = get_user_model()

TEST_PASSWORD = "Strong-Pass-2026" 

# Real password hashing is slow on purpose. MD5 is fast, and is used in tests only.
FAST_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


def make_user(email="sakib@example.com", name="Alice", password=TEST_PASSWORD):
    return User.objects.create_user(
        username=email,
        email=email,
        first_name=name,
        password=password,
    )

def make_staff(email="staff@example.com", name="Staff", password=TEST_PASSWORD):
    user = make_user(email, name, password)
    user.is_staff = True
    user.save()
    return user


def make_admin(email="admin@example.com", name="Admin", password=TEST_PASSWORD):
    return User.objects.create_superuser(
        username=email, email=email, password=password, first_name=name
    )