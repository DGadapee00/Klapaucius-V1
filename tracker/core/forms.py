from django import forms
from django.db import models
from django.forms.models import modelform_factory


class ReasonForm(forms.ModelForm):
    reason = forms.CharField(required=False, widget=forms.TextInput(attrs={"placeholder": "Why (goes in the change log)"}))


def form_class_for(spec):
    widgets = {}
    for name in spec.form_fields:
        f = spec.model._meta.get_field(name)
        if isinstance(f, models.TextField):
            widgets[name] = forms.Textarea(attrs={"rows": 2})
        elif isinstance(f, models.DateField):
            widgets[name] = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    return modelform_factory(spec.model, form=ReasonForm, fields=spec.form_fields, widgets=widgets,
                             formfield_callback=_formfield)


def _formfield(model_field, **kwargs):
    if isinstance(model_field, models.URLField):
        kwargs.setdefault("assume_scheme", "https")
    return model_field.formfield(**kwargs)
