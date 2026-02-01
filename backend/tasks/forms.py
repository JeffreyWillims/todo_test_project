from django import forms

from .models import Category, Task


# --- БАЗОВАЯ ФОРМА (ДЛЯ СОЗДАНИЯ) ---
class TaskCreateForm(forms.ModelForm):
    deadline_at = forms.DateTimeField(
        required=False,
        input_formats=["%Y-%m-%d %H:%M"],
        widget=forms.TextInput(
            attrs={
                "class": "form-control bg-light border-0",
                "placeholder": "Выберите дату и время...",
            }
        ),
    )

    class Meta:
        model = Task
        # ВАЖНО: Здесь НЕТ поля status. Вообще.
        fields = ["title", "description", "category", "deadline_at"]

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        if user:
            self.fields["category"].queryset = Category.objects.filter(user=user)
        self.fields["category"].required = False

        # Стилизация
        for field_name, field in self.fields.items():
            if field_name == "deadline_at":
                continue
            field.widget.attrs["class"] = "form-control bg-light border-0"


# --- ФОРМА ДЛЯ РЕДАКТИРОВАНИЯ (НАСЛЕДУЕТСЯ ОТ БАЗОВОЙ) ---
class TaskUpdateForm(TaskCreateForm):
    class Meta(TaskCreateForm.Meta):
        # Добавляем status к полям родителя
        fields = TaskCreateForm.Meta.fields + ["status"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Добавляем стиль для поля status, так как оно появилось только тут
        self.fields["status"].widget.attrs["class"] = "form-control bg-light border-0"
