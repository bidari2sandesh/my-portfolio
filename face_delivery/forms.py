from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.files.uploadedfile import UploadedFile

from core.forms import apply_form_control_styles
from studio.forms import LoginForm as SharedLoginForm, SignupForm as SharedSignupForm
from studio.models import Booking, User

from .models import (
    ClientFaceSearch,
    EventGalleryAccess,
)
from .services.utils import content_file_from_data_url, validate_image_upload


class StyledFormMixin:
    def _apply_styles(self):
        apply_form_control_styles(self, select_multiple_size=None)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_styles()


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    widget = MultipleFileInput

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if not data:
            return []
        if not isinstance(data, (list, tuple)):
            data = [data]
        return [single_file_clean(item, initial) for item in data]


class EventPhotoUploadForm(StyledFormMixin, forms.Form):
    event = forms.ModelChoiceField(queryset=Booking.objects.none())
    photos = MultipleFileField()

    def __init__(self, *args, event=None, **kwargs):
        self.bound_event = event
        super().__init__(*args, **kwargs)
        self.fields["event"].queryset = Booking.objects.all()
        self.fields["photos"].widget.attrs.update(
            {
                "accept": ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp",
                "multiple": True,
            }
        )
        if event:
            self.fields["event"].initial = event
            self.fields["event"].widget = forms.HiddenInput()
            self.fields["event"].required = False

    def clean_event(self):
        event = self.cleaned_data.get("event") or self.bound_event
        if not event:
            raise forms.ValidationError("An event must be selected.")
        return event

    def clean_photos(self):
        photos = self.cleaned_data["photos"]
        if not photos:
            raise forms.ValidationError("Please upload at least one image.")
        for photo in photos:
            try:
                validate_image_upload(photo)
            except ValueError as exc:
                raise forms.ValidationError(str(exc)) from exc
        return photos


class EventGalleryAccessForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = EventGalleryAccess
        fields = ["is_active", "expires_at", "allow_camera_scan", "note"]
        widgets = {
            "expires_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "note": forms.Textarea(attrs={"rows": 3}),
        }


class ClientSignupForm(SharedSignupForm):
    pass


class ClientLoginForm(SharedLoginForm):
    pass


class ClientProfileForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "email", "phone", "booking_reference", "profile_photo"]


class ClientFaceRegistrationForm(StyledFormMixin, forms.Form):
    face_image = forms.ImageField(required=False)
    captured_image_data = forms.CharField(required=False, widget=forms.HiddenInput())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["face_image"].widget.attrs.update({"accept": "image/*", "data-selfie-input": "true"})
        self.fields["captured_image_data"].widget.attrs.update({"data-camera-data": "true"})

    def clean(self):
        cleaned_data = super().clean()
        face_image = cleaned_data.get("face_image")
        captured_image = cleaned_data.get("captured_image_data")

        if not face_image and not captured_image:
            raise forms.ValidationError("Please upload a selfie or capture one with the camera.")
        if face_image and captured_image:
            raise forms.ValidationError("Use either file upload or camera capture, not both.")

        if captured_image:
            try:
                cleaned_data["face_image"] = content_file_from_data_url(
                    captured_image,
                    filename_prefix="client-face",
                )
                cleaned_data["capture_method"] = "camera"
            except ValueError as exc:
                raise forms.ValidationError(str(exc)) from exc
        else:
            try:
                validate_image_upload(face_image)
            except ValueError as exc:
                raise forms.ValidationError(str(exc)) from exc
            cleaned_data["capture_method"] = "upload"
        return cleaned_data


class ClientEventClaimForm(StyledFormMixin, forms.Form):
    access_code = forms.CharField(
        label="Event code, booking ID, or invitation link token",
        max_length=120,
    )

    def clean_access_code(self):
        return self.cleaned_data["access_code"].strip()


class ClientFaceSearchForm(StyledFormMixin, forms.ModelForm):
    captured_image_data = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = ClientFaceSearch
        fields = ["selfie_image"]

    def __init__(self, *args, event=None, access=None, user=None, search_source="guest", **kwargs):
        self.event = event
        self.access = access
        self.user = user
        self.search_source = search_source
        super().__init__(*args, **kwargs)
        self.fields["selfie_image"].required = False
        self.fields["selfie_image"].widget.attrs.update({"accept": "image/*", "data-selfie-input": "true"})
        self.fields["captured_image_data"].widget.attrs.update({"data-camera-data": "true"})

    def clean(self):
        cleaned_data = super().clean()
        selfie_image = cleaned_data.get("selfie_image")
        captured_image = cleaned_data.get("captured_image_data")

        if not selfie_image and not captured_image:
            raise forms.ValidationError("Please upload a selfie or capture a photo with the camera.")
        if selfie_image and captured_image:
            raise forms.ValidationError("Use either selfie upload or camera scan, not both.")

        if captured_image:
            try:
                cleaned_data["selfie_image"] = content_file_from_data_url(captured_image)
                cleaned_data["capture_method"] = "camera"
            except ValueError as exc:
                raise forms.ValidationError(str(exc)) from exc
        else:
            try:
                validate_image_upload(selfie_image)
            except ValueError as exc:
                raise forms.ValidationError(str(exc)) from exc
            cleaned_data["capture_method"] = "upload"
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.event = self.event
        instance.gallery_access = self.access
        instance.user = self.user
        instance.search_source = self.search_source
        instance.capture_method = self.cleaned_data["capture_method"]
        if isinstance(self.cleaned_data["selfie_image"], UploadedFile):
            instance.selfie_image = self.cleaned_data["selfie_image"]
        else:
            instance.selfie_image = self.cleaned_data["selfie_image"]
        if commit:
            instance.save()
        return instance


class PhotoSelectionDownloadForm(forms.Form):
    selected_photos = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"data-selected-photos": "true"}),
    )

    def cleaned_photo_ids(self):
        data = (self.cleaned_data.get("selected_photos") or "").strip()
        if not data:
            return []
        values = []
        for value in data.split(","):
            value = value.strip()
            if value.isdigit():
                values.append(int(value))
        return values
