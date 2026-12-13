from django.db import migrations


def forwards(apps, schema_editor):
    Order = apps.get_model('payment', 'Order')
    OrderItem = apps.get_model('payment', 'OrderItem')

    # COD orders used to be stored as 'COD' / 'Pending', which are not valid choices.
    Order.objects.filter(payment_method='COD').update(payment_method='cod')
    Order.objects.filter(payment_status='Pending').update(payment_status='pending')

    # Fill the new snapshot fields for existing order lines.
    for item in OrderItem.objects.select_related('product_variant__product'):
        variant = item.product_variant
        item.product_name = variant.product.product_name
        item.size = variant.size
        item.color = variant.color
        item.save(update_fields=['product_name', 'size', 'color'])


class Migration(migrations.Migration):

    dependencies = [
        ('payment', '0006_order_stripe_payment_intent_orderitem_color_and_more'),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
