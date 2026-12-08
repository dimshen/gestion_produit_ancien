from django.conf import settings
from django.db import models


class Product(models.Model):
    reference = models.CharField("référence", max_length=40, unique=True)
    name = models.CharField("nom", max_length=160)
    category = models.CharField("catégorie", max_length=80, blank=True)
    quantity = models.PositiveIntegerField("stock", default=0, editable=False)
    threshold = models.PositiveIntegerField("seuil d’alerte", default=5)

    class Meta:
        ordering = ["name", "reference"]

    def __str__(self):
        return f"{self.name} · {self.reference}"

    @property
    def low_stock(self):
        return self.quantity <= self.threshold


class Customer(models.Model):
    name = models.CharField("nom", max_length=160)
    phone = models.CharField("téléphone", max_length=40, blank=True)

    class Meta:
        ordering = ["name", "pk"]

    def __str__(self):
        return f"{self.name} · {self.phone}" if self.phone else self.name


class Movement(models.Model):
    class Direction(models.TextChoices):
        IN = "IN", "Entrée"
        OUT = "OUT", "Sortie"

    class PaymentStatus(models.TextChoices):
        PAID = "PAID", "Payé"
        UNPAID = "UNPAID", "Non payé"

    product = models.ForeignKey(Product, on_delete=models.PROTECT, verbose_name="produit")
    direction = models.CharField("type", max_length=3, choices=Direction.choices)
    quantity = models.PositiveIntegerField("quantité")
    payment_status = models.CharField(
        "statut de paiement", max_length=6, choices=PaymentStatus.choices, blank=True, default=""
    )
    sale_unit_price = models.DecimalField(
        "prix de vente unitaire (Ar)", max_digits=12, decimal_places=2, null=True, blank=True
    )
    customer = models.ForeignKey(
        Customer, verbose_name="client", related_name="sales",
        on_delete=models.PROTECT, null=True, blank=True,
    )
    observations = models.TextField("observations", blank=True, default="")
    reason = models.CharField("motif", max_length=200, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True, db_index=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-recorded_at", "-pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="movement_positive_quantity"),
            models.CheckConstraint(
                condition=models.Q(sale_unit_price__isnull=True) | models.Q(
                    direction="OUT", sale_unit_price__gt=0, payment_status__in=["PAID", "UNPAID"]
                ),
                name="sale_requires_price_and_payment_status",
            ),
        ]

    @property
    def sale_total(self):
        if self.sale_unit_price is not None:
            return self.sale_unit_price * self.quantity
        return None
