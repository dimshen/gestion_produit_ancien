import django.db.models.deletion
from django.db import migrations, models


def import_customers(apps, schema_editor):
    Customer = apps.get_model("stock", "Customer").objects.using(schema_editor.connection.alias)
    Movement = apps.get_model("stock", "Movement").objects.using(schema_editor.connection.alias)
    sales = Movement.filter(sale_unit_price__isnull=False).exclude(customer_name="")
    names = list(sales.order_by().values_list("customer_name", flat=True).distinct())
    customers = {}
    for original in names:
        name = original.strip()
        if name:
            if name not in customers:
                customers[name] = Customer.create(name=name).pk
            sales.filter(customer_name=original).update(customer_id=customers[name])


def restore_customer_names(apps, schema_editor):
    Customer = apps.get_model("stock", "Customer").objects.using(schema_editor.connection.alias)
    Movement = apps.get_model("stock", "Movement").objects.using(schema_editor.connection.alias)
    for customer in Customer.iterator():
        Movement.filter(customer_id=customer.pk).update(customer_name=customer.name)


class Migration(migrations.Migration):
    dependencies = [("stock", "0004_movement_observations")]

    operations = [
        migrations.CreateModel(
            name="Customer",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=160, verbose_name="nom")),
                ("phone", models.CharField(blank=True, max_length=40, verbose_name="téléphone")),
            ],
            options={"ordering": ["name", "pk"]},
        ),
        migrations.RenameField(model_name="movement", old_name="customer", new_name="customer_name"),
        migrations.AddField(
            model_name="movement",
            name="customer",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name="sales", to="stock.customer", verbose_name="client",
            ),
        ),
        migrations.RunPython(import_customers, restore_customer_names),
        migrations.RemoveField(model_name="movement", name="customer_name"),
    ]
