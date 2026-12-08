from decimal import Decimal

from django import forms

from .models import Customer, Movement, Product


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["reference", "name", "category", "threshold"]


class MovementForm(forms.ModelForm):
    quantity = forms.IntegerField(label="Quantité", min_value=1, max_value=2_147_483_647)

    class Meta:
        model = Movement
        fields = ["product", "direction", "quantity", "payment_status", "reason"]
        help_texts = {"payment_status": "À renseigner pour une sortie uniquement."}

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("direction") == Movement.Direction.IN:
            cleaned["payment_status"] = ""
        elif cleaned.get("direction") == Movement.Direction.OUT:
            if "payment_status" in cleaned and not cleaned["payment_status"]:
                self.add_error("payment_status", "Choisissez Payé ou Non payé.")
        return cleaned


class PaymentStatusForm(forms.Form):
    payment_status = forms.ChoiceField(
        label="Statut de paiement", choices=[("", "Choisir un statut"), *Movement.PaymentStatus.choices]
    )


class HistoryFilter(forms.Form):
    day = forms.DateField(label="Date", required=False, input_formats=["%Y-%m-%d"],
                          widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))


class SaleEditForm(PaymentStatusForm):
    quantity = MovementForm.base_fields["quantity"]
    customer = forms.ModelChoiceField(
        label="Client", queryset=Customer.objects.all(), required=False, empty_label="Sans client"
    )
    observations = forms.CharField(
        label="Observations", required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    field_order = ["quantity", "payment_status", "customer", "observations"]


class SaleForm(SaleEditForm):
    product = forms.ModelChoiceField(label="Produit", queryset=Product.objects.all())
    sale_unit_price = forms.DecimalField(
        label="Prix unitaire (Ar)", min_value=Decimal("0.01"), max_digits=12, decimal_places=2
    )
    field_order = ["product", "quantity", "sale_unit_price", "customer", "payment_status", "observations"]


class SaleFilter(HistoryFilter):
    status = forms.ChoiceField(
        label="Statut de paiement", required=False,
        choices=[("", "Tous les statuts"), *Movement.PaymentStatus.choices],
    )
    customer = forms.ModelChoiceField(
        label="Client", queryset=Customer.objects.all(), required=False, empty_label="Tous les clients"
    )


class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ["name", "phone"]
