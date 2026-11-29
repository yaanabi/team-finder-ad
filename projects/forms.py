from django import forms

from projects.models import Project
from team_finder.constants import SKILL_NAME_MAX_LENGTH


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ("name", "description", "github_url", "status")
        widgets = {"description": forms.Textarea(attrs={"rows": 6})}


class SkillAddForm(forms.Form):
    skill_id = forms.IntegerField(required=False)
    name = forms.CharField(required=False, max_length=SKILL_NAME_MAX_LENGTH)

    def clean_name(self):
        if self.data.get("name") is not None and not isinstance(self.data["name"], str):
            raise forms.ValidationError("Название навыка должно быть строкой.")
        return self.cleaned_data["name"]

    def clean(self):
        data = super().clean()
        has_skill_id = bool(data.get("skill_id"))
        has_name = bool(data.get("name"))
        if has_skill_id == has_name:
            raise forms.ValidationError("Передайте либо skill_id, либо название навыка.")
        return data
