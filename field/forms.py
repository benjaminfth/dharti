from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import re

from django import forms
from django.core.exceptions import ValidationError
from PIL import Image, ImageOps

from shared.errors import Problem

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 12_000_000


def reading():
    return forms.DecimalField(max_digits=16, decimal_places=6, min_value=Decimal("0"))


class FieldForm(forms.Form):
    error_message = "Check the visit details."

    def validated(self):
        unknown = (set(self.data) | set(self.files)) - self.fields.keys()
        repeated = any(
            len(values) != 1
            for source in (self.data, self.files) if hasattr(source, "lists")
            for _, values in source.lists()
        )
        if unknown or repeated or self.data.keys() & self.files.keys():
            raise Problem(400, "malformed", "Check the submitted fields.")
        for key, field in self.fields.items():
            value = self.data.get(key)
            if isinstance(field, forms.DecimalField) and value is not None:
                pattern = (r"[0-9]{1,14}\.[0-9]{2}" if field.decimal_places == 2
                           else r"[0-9]{1,10}(\.[0-9]{1,6})?")
                if not isinstance(value, str) or not re.fullmatch(pattern, value):
                    raise Problem(400, "malformed", "Use decimal strings.", {key: "Invalid quantity."})
        if not self.is_valid():
            errors = {key: messages[0] for key, messages in self.errors.items()}
            raise Problem(422, "invalid_measurement", self.error_message, errors)
        return self.cleaned_data


class StartForm(FieldForm):
    version = forms.IntegerField(min_value=1)
    initial = reading()

    def __init__(self, data, *, meter):
        super().__init__(data)
        self.meter = meter

    def clean_initial(self):
        initial = self.cleaned_data["initial"]
        if initial < self.meter:
            raise ValidationError("Reading is below the machine meter.")
        return initial


class FuelForm(FieldForm):
    litres = forms.DecimalField(max_digits=16, decimal_places=6, min_value=Decimal("0.000001"))
    cost = forms.DecimalField(max_digits=16, decimal_places=2, min_value=Decimal("0"))


class QuoteForm(FieldForm):
    final = reading()
    idle = reading()
    acres = reading()

    def __init__(self, data, *, initial, files=None):
        super().__init__(data, files)
        self.initial_meter = initial

    def clean(self):
        data = super().clean()
        if self.initial_meter is not None and "final" in data:
            elapsed = data["final"] - self.initial_meter
            if elapsed <= 0:
                self.add_error("final", "Final reading must exceed the initial reading.")
            elif "idle" in data and data["idle"] >= elapsed:
                self.add_error("idle", "Idle must be less than elapsed hours.")
        if data.get("acres") == 0:
            self.add_error("acres", "Enter a positive area.")
        return data


class FinishForm(QuoteForm):
    assent = forms.ChoiceField(choices=[("true", "Confirmed")])
    photo = forms.FileField()

    def clean_assent(self):
        return True

    def clean_photo(self):
        upload = self.cleaned_data["photo"]
        raw = upload.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise Problem(413, "image_too_large", "Choose a photo up to 5 MiB.")
        self.photo_digest = sha256(raw).hexdigest()
        try:
            with Image.open(BytesIO(raw), formats=["JPEG", "PNG"]) as image:
                if image.width * image.height > MAX_PIXELS:
                    raise Problem(413, "image_too_large", "Choose a photo up to 12 MP.")
                image.load()
                clean = ImageOps.exif_transpose(image).convert("RGB")
                clean.info.clear()
                output = BytesIO()
                clean.save(output, format="JPEG", quality=85)
                return output.getvalue()
        except Image.DecompressionBombError as exc:
            raise Problem(413, "image_too_large", "Choose a smaller photo.") from exc
        except (OSError, ValueError, SyntaxError) as exc:
            raise Problem(415, "invalid_image", "Use a valid JPEG or PNG.") from exc
