from django import forms

from journal.models import DecisionEntry


class DecisionEntryForm(forms.ModelForm):
    class Meta:
        model = DecisionEntry
        fields = [
            "rationale",
            "expected_outcome",
            "expected_rating",
            "actual_experience",
            "satisfaction_rating",
        ]
        labels = {
            "rationale": "Why did you choose this product?",
            "expected_outcome": "Expected Outcome (Before Purchase)",
            "expected_rating": "Expected Satisfaction (1-10)",
            "actual_experience": "Actual Experience (After Purchase)",
            "satisfaction_rating": "Actual Satisfaction Rating (1-10)",
        }
        widgets = {
            "rationale": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Explain the main reasons behind your choice..."}
            ),
            "expected_outcome": forms.Textarea(
                attrs={"rows": 2, "placeholder": "What do you expect from using this product?"}
            ),
            "expected_rating": forms.NumberInput(attrs={"min": 1, "max": 10, "placeholder": "1 - 10"}),
            "actual_experience": forms.Textarea(
                attrs={"rows": 2, "placeholder": "Optional: fill this in after using the product."}
            ),
            "satisfaction_rating": forms.NumberInput(attrs={"min": 1, "max": 10, "placeholder": "1 - 10"}),
        }

    def clean_rationale(self) -> str:
        rationale = (self.cleaned_data.get("rationale") or "").strip()
        if not rationale:
            raise forms.ValidationError("Please provide a rationale for your decision.")
        return rationale


