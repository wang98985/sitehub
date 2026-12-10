"""后台用户表单。"""
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group, User

from apps.core.forms import BootstrapFormMixin

EDITOR_GROUP = "运营"
ADMIN_GROUP = "管理员"


class UserCreateForm(BootstrapFormMixin, UserCreationForm):
    email = forms.EmailField(label="邮箱", required=False)
    role = forms.ChoiceField(
        label="角色",
        choices=[("editor", "运营"), ("admin", "管理员")],
        initial="editor",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "role")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data.get("email", "")
        user.is_staff = True
        if commit:
            user.save()
            role = self.cleaned_data["role"]
            group_name = ADMIN_GROUP if role == "admin" else EDITOR_GROUP
            group, _ = Group.objects.get_or_create(name=group_name)
            user.groups.clear()
            user.groups.add(group)
        return user
