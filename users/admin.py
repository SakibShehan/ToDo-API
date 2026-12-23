from django.contrib import admin

# Register your models here.
from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

User = get_user_model()

# Replace Django's default User admin with our version
admin.site.unregister(User)

# Fields that decide who can do what: only superusers may change them
PRIVILEGE_FIELDS = ("is_staff", "is_superuser", "groups", "user_permissions")

@admin.register(User)
class AppUserAdmin(UserAdmin):
    list_display = ("username", "email", "display_name", "date_joined", "is_active", "is_staff")
    list_filter = ("is_active", "is_staff")
    search_fields = ("username", "email")
    ordering = ("-date_joined",)
    readonly_fields = ("last_login", "date_joined")
    actions = ["activate_users", "deactivate_users"]

    @admin.display(description="Name", ordering="first_name")
    def display_name(self, obj):
        # The API stores the user's name in first_name
        return obj.first_name

    @admin.action(description="Activate selected users", permissions=["change"])
    def activate_users(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} user(s) activated.", messages.SUCCESS)

    @admin.action(description="Deactivate selected users", permissions=["change"])
    def deactivate_users(self, request, queryset):
        # Never let an admin lock themselves out
        updated = queryset.exclude(pk=request.user.pk).update(is_active=False)
        if queryset.filter(pk=request.user.pk).exists():
            self.message_user(request, "You cannot deactivate your own account.", messages.WARNING)
        self.message_user(request, f"{updated} user(s) deactivated.", messages.SUCCESS)
        
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if not request.user.is_superuser:
            # Staff cannot see, edit, reset the password of, or deactivate superusers
            queryset = queryset.filter(is_superuser=False)
        return queryset

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            # Staff cannot grant or remove privileges
            readonly += list(PRIVILEGE_FIELDS)
        return readonly