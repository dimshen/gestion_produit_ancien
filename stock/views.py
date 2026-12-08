from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    CustomerForm, HistoryFilter, MovementForm, PaymentStatusForm, ProductForm,
    SaleEditForm, SaleFilter, SaleForm,
)
from .models import Customer, Movement, Product


@login_required
def dashboard(request):
    today = timezone.localdate()
    movements = Movement.objects.filter(recorded_at__date=today)
    sales = movements.filter(sale_unit_price__isnull=False).select_related("product", "customer")
    recent_sales = []
    sale_count = 0
    paid_total = unpaid_total = Decimal("0.00")
    for sale in sales.iterator():
        sale_count += 1
        if sale.payment_status == Movement.PaymentStatus.PAID:
            paid_total += sale.sale_total
        else:
            unpaid_total += sale.sale_total
        if len(recent_sales) < 5:
            recent_sales.append(sale)
    alerts = Product.objects.filter(quantity__lte=F("threshold")).order_by("quantity", "name")
    return render(request, "dashboard.html", {
        "today": today,
        "sale_count": sale_count,
        "sales_total": paid_total + unpaid_total,
        "paid_total": paid_total,
        "unpaid_total": unpaid_total,
        "recent_sales": recent_sales,
        "product_count": Product.objects.count(),
        "alert_count": alerts.count(),
        "movement_count": movements.count(),
        "alerts": alerts[:8],
        "movements": movements.select_related("product", "recorded_by")[:8],
    })


@login_required
def products(request):
    query = request.GET.get("q", "").strip()
    low = request.GET.get("low") == "1"
    items = Product.objects.all()
    if query:
        items = items.filter(
            Q(name__icontains=query) | Q(reference__icontains=query) | Q(category__icontains=query)
        )
    if low:
        items = items.filter(quantity__lte=F("threshold"))
    page = Paginator(items, 25).get_page(request.GET.get("page"))
    return render(request, "products.html", {"page": page, "query": query, "low": low})


@login_required
def product_form(request, pk=None):
    product = get_object_or_404(Product, pk=pk) if pk is not None else None
    form = ProductForm(request.POST if request.method == "POST" else None, instance=product)
    if form.is_valid():
        if product is None:
            form.save()
        else:
            # Update metadata only, even if a stock movement occurs during this request.
            form.save(commit=False).save(update_fields=ProductForm.Meta.fields)
        messages.success(request, "Produit enregistré.")
        return redirect("products")
    title = "Modifier le produit" if product else "Nouveau produit"
    return render(request, "form.html", {"form": form, "title": title, "back": "products"})


@login_required
def history(request):
    form = HistoryFilter(request.GET or None)
    items = Movement.objects.select_related("product", "recorded_by")
    if form.is_valid() and form.cleaned_data["day"]:
        items = items.filter(recorded_at__date=form.cleaned_data["day"])
    page = Paginator(items, 25).get_page(request.GET.get("page"))
    return render(request, "history.html", {"form": form, "page": page})


@login_required
def movement(request):
    form = MovementForm(
        request.POST if request.method == "POST" else None,
        initial={"product": request.GET.get("produit")},
    )
    if form.is_valid():
        entry = form.save(commit=False)
        error = record_movement(entry, request.user)
        if error is None:
            messages.success(request, "Mouvement enregistré.")
            return redirect("history")
        form.add_error("quantity", error)
    return render(request, "form.html", {"form": form, "title": "Nouveau mouvement", "back": "history"})


@login_required
def edit_payment_status(request, pk):
    item = get_object_or_404(Movement, pk=pk, direction=Movement.Direction.OUT)
    back = "sales" if request.GET.get("source") == "ventes" and item.sale_unit_price is not None else "history"
    form = PaymentStatusForm(
        request.POST if request.method == "POST" else None,
        initial={"payment_status": item.payment_status},
    )
    if form.is_valid():
        item.payment_status = form.cleaned_data["payment_status"]
        item.save(update_fields=["payment_status"])
        messages.success(request, "Statut de paiement mis à jour.")
        return redirect(back)
    return render(request, "form.html", {
        "form": form,
        "title": "Statut de paiement",
        "description": f"{item.product} · Sortie de {item.quantity}",
        "back": back,
    })


def adjust_stock(product_id, delta):
    products = Product.objects.filter(pk=product_id)
    if delta < 0:
        products = products.filter(quantity__gte=-delta)
        error = "Stock insuffisant pour cette sortie."
    else:
        products = products.filter(quantity__lte=2_147_483_647 - delta)
        error = "Cette opération dépasserait la capacité du stock."
    if not products.update(quantity=F("quantity") + delta):
        return error
    return None


def record_movement(entry, user):
    delta = -entry.quantity if entry.direction == Movement.Direction.OUT else entry.quantity
    with transaction.atomic():
        error = adjust_stock(entry.product_id, delta)
        if error is None:
            entry.recorded_by = user
            entry.save()
    return error


@login_required
def sales(request):
    form = SaleFilter(request.GET or None)
    items = Movement.objects.filter(sale_unit_price__isnull=False).select_related("product", "customer")
    if form.is_valid():
        day = form.cleaned_data["day"]
        status = form.cleaned_data["status"]
        customer = form.cleaned_data["customer"]
        if day:
            items = items.filter(recorded_at__date=day)
        if status:
            items = items.filter(payment_status=status)
        if customer:
            items = items.filter(customer=customer)
    page = Paginator(items, 25).get_page(request.GET.get("page"))
    return render(request, "sales.html", {"form": form, "page": page})


@login_required
def sale_add(request):
    form = SaleForm(
        request.POST if request.method == "POST" else None,
        initial={"product": request.GET.get("produit"), "customer": request.GET.get("customer")},
    )
    if form.is_valid():
        entry = Movement(direction=Movement.Direction.OUT, reason="Vente", **form.cleaned_data)
        error = record_movement(entry, request.user)
        if error is None:
            messages.success(request, "Vente enregistrée et stock mis à jour.")
            return redirect("sales")
        form.add_error("quantity", error)
    return render(request, "form.html", {"form": form, "title": "Nouvelle vente", "back": "sales"})


@login_required
def sale_edit(request, pk):
    sales = Movement.objects.filter(sale_unit_price__isnull=False)
    sale = get_object_or_404(sales.select_related("product", "customer"), pk=pk)
    form = SaleEditForm(
        request.POST if request.method == "POST" else None,
        initial={name: getattr(sale, name) for name in SaleEditForm.base_fields},
    )
    if form.is_valid():
        delta = sale.quantity - form.cleaned_data["quantity"]
        with transaction.atomic():
            # Compare the previous quantity before calculating any stock adjustment.
            updated = sales.filter(pk=pk, quantity=sale.quantity).update(**form.cleaned_data)
            if updated and delta:
                error = adjust_stock(sale.product_id, delta)
                if error:
                    transaction.set_rollback(True)
                    form.add_error("quantity", error)
        if not updated:
            form.add_error(None, "Cette vente a été modifiée entre-temps. Réessayez après avoir vérifié les nouvelles valeurs.")
        if not form.errors:
            messages.success(request, "Vente mise à jour.")
            return redirect("sales")
    return render(request, "form.html", {
        "form": form,
        "title": "Modifier la vente",
        "description": str(sale.product),
        "back": "sales",
    })


@login_required
def customers(request):
    query = request.GET.get("q", "").strip()
    items = Customer.objects.all()
    if query:
        items = items.filter(Q(name__icontains=query) | Q(phone__icontains=query))
    page = Paginator(items, 25).get_page(request.GET.get("page"))
    return render(request, "customers.html", {"page": page, "query": query})


@login_required
def customer_form(request, pk=None):
    customer = get_object_or_404(Customer, pk=pk) if pk is not None else None
    form = CustomerForm(request.POST if request.method == "POST" else None, instance=customer)
    if form.is_valid():
        form.save()
        messages.success(request, "Client enregistré.")
        return redirect("customers")
    return render(request, "form.html", {
        "form": form,
        "title": "Modifier le client" if customer else "Nouveau client",
        "back": "customers",
    })
