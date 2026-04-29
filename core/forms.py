from django import forms


def apply_form_control_styles(form, *, select_multiple_size: int | None = 8) -> None:
    for field in form.fields.values():
        if isinstance(field.widget, forms.CheckboxInput):
            field.widget.attrs.update({"class": "form-check-input"})
        elif isinstance(field.widget, forms.SelectMultiple):
            attrs = {"class": "form-select"}
            if select_multiple_size:
                attrs["size"] = select_multiple_size
            field.widget.attrs.update(attrs)
        elif isinstance(field.widget, forms.Select):
            field.widget.attrs.update({"class": "form-select"})
        else:
            field.widget.attrs.update({"class": "form-control"})
