import unicodedata

from django import forms

from .models import PAGE_MAX, ErrorReport, clean_local_path

MESSAGE_MIN, MESSAGE_MAX = 15, 4000
TRAP = "extra_note_2"  # a name no browser autofill or password manager has a category for


def clean_text(text: str) -> str:
    """The reader's words without characters that can hide or reorder text. Every kind of space becomes a plain space
    (French punctuation and numbers use no-break spaces); line and paragraph separators become line breaks; control,
    format (zero-width, direction overrides), private-use and unassigned characters are dropped."""
    out = []
    for ch in text.replace("\r\n", "\n").replace("\r", "\n"):
        category = unicodedata.category(ch)
        if ch in "\n\t":
            out.append(ch)
        elif category == "Zs":
            out.append(" ")
        elif category in ("Zl", "Zp"):
            out.append("\n")
        elif category[0] != "C":
            out.append(ch)
    return "".join(out).strip()


class ReportForm(forms.ModelForm):
    class Meta:
        model = ErrorReport
        fields = ["page", "message", "contact"]
        labels = {"page": "Page the report is about", "message": "What is wrong, and where can the right information be found?",
                  "contact": "Your e-mail address (optional)"}
        help_texts = {"page": "The address of the page on this site, starting with “/”. Leave empty if the report is about the site as a whole.",
                      "message": "", "contact": "Only used to answer this report. It is never published."}
        widgets = {"page": forms.TextInput(attrs={"maxlength": PAGE_MAX, "autocomplete": "off"}),
                   "message": forms.Textarea(attrs={"rows": 8, "maxlength": MESSAGE_MAX, "required": True}),
                   "contact": forms.EmailInput(attrs={"autocomplete": "email"})}

    def clean_page(self):
        return clean_local_path(self.cleaned_data.get("page", ""))

    def clean_message(self):
        message = clean_text(self.cleaned_data.get("message", ""))
        if len(message) < MESSAGE_MIN:
            raise forms.ValidationError(f"Please describe the error in at least {MESSAGE_MIN} characters.")
        if len(message) > MESSAGE_MAX:
            raise forms.ValidationError(f"Please keep the report under {MESSAGE_MAX} characters.")
        return message
