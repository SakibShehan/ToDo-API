from django.contrib import admin

from .models import Todo


class CompletionStatusFilter(admin.SimpleListFilter):
    """Sidebar filter with the labels Completed and Pending."""

    title = "status"
    parameter_name = "status"

    def lookups(self, request, model_admin):
        return [("completed", "Completed"), ("pending", "Pending")]

    def queryset(self, request, queryset):
        if self.value() == "completed":
            return queryset.filter(is_completed=True)
        if self.value() == "pending":
            return queryset.filter(is_completed=False)
        return queryset


@admin.register(Todo)
class TodoAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "owner", "is_completed", "created_at")
    list_display_links = ("id", "title")
    list_filter = (CompletionStatusFilter,)
    search_fields = ("title",)
    ordering = ("-created_at",)                  # newest first, and the column header sorts too
    list_select_related = ("user",)              # avoids one extra query per row
    list_per_page = 25
    autocomplete_fields = ("user",)              # a search box instead of a huge dropdown
    fields = (
        "user", "title", "description", "is_completed", "priority", "due_date",
        "tag_list", "created_at", "updated_at",
    )
    readonly_fields = ("tag_list", "created_at", "updated_at")

    @admin.display(description="Owner", ordering="user__username")
    def owner(self, obj):
        return obj.user.username

    @admin.display(description="Tags")
    def tag_list(self, obj):
        if not obj.pk:
            return "-"
        return ", ".join(tag.name for tag in obj.tags.all()) or "-"