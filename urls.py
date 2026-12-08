from django.contrib.auth import views as auth
from django.urls import path

from stock import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("produits/", views.products, name="products"),
    path("produits/nouveau/", views.product_form, name="product_add"),
    path("produits/<int:pk>/modifier/", views.product_form, name="product_edit"),
    path("mouvements/", views.history, name="history"),
    path("mouvements/nouveau/", views.movement, name="movement"),
    path("mouvements/<int:pk>/paiement/", views.edit_payment_status, name="edit_payment_status"),
    path("ventes/", views.sales, name="sales"),
    path("ventes/nouvelle/", views.sale_add, name="sale_add"),
    path("ventes/<int:pk>/modifier/", views.sale_edit, name="sale_edit"),
    path("clients/", views.customers, name="customers"),
    path("clients/nouveau/", views.customer_form, name="customer_add"),
    path("clients/<int:pk>/modifier/", views.customer_form, name="customer_edit"),
    path("accounts/login/", auth.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth.LogoutView.as_view(), name="logout"),
]
