from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import BloodRequest, BloodStock, Donor, Post, StockChange, User


class UserCreationForm(forms.ModelForm):
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Password confirmation", widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ("email", "name", "is_admin", "email_verified")

    def clean_password2(self):
        p1, p2 = self.cleaned_data.get("password1"), self.cleaned_data.get("password2")
        if p1 and p2 and p1 != p2:
            raise ValidationError("Passwords don't match")
        validate_password(p2)
        return p2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class UserChangeForm(forms.ModelForm):
    password = ReadOnlyPasswordHashField()

    class Meta:
        model = User
        fields = ("email", "password", "name", "is_active", "is_admin")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    list_display = ("id", "email", "name", "is_admin", "email_verified", "is_active", "created_at")
    list_filter = ("is_admin", "email_verified", "is_active")
    fieldsets = (
        ("Credentials", {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("name",)}),
        ("Permissions", {"fields": ("is_active", "email_verified", "is_admin")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "name", "is_admin", "email_verified", "password1", "password2")}),
    )
    search_fields = ("email", "name")
    ordering = ("email",)
    filter_horizontal = ()


@admin.register(BloodStock)
class BloodStockAdmin(admin.ModelAdmin):
    list_display = ("blood_group", "units", "updated_at")


@admin.register(StockChange)
class StockChangeAdmin(admin.ModelAdmin):
    """Read-only: the audit trail can't be edited, even by admins."""

    list_display = ("created_at", "stock", "change", "units_after", "reason", "changed_by", "note")
    list_filter = ("reason", "stock__blood_group")
    search_fields = ("note", "changed_by__email")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Donor)
class DonorAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "blood_group", "age", "phone", "times_donated", "last_donation_date", "location")
    list_filter = ("blood_group", "gender")
    search_fields = ("first_name", "last_name", "phone", "email")


@admin.register(BloodRequest)
class BloodRequestAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "blood_group", "units", "hospital", "emergency", "status", "required_by")
    list_filter = ("status", "emergency", "blood_group")
    search_fields = ("first_name", "last_name", "phone", "hospital")
    readonly_fields = ("requested_by", "reviewed_by", "reviewed_at", "created_at")


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "created_at")
    search_fields = ("title",)
