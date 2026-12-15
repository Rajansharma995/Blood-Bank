from django.db import migrations

BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]


def seed(apps, schema_editor):
    BloodStock = apps.get_model("account", "BloodStock")
    for group in BLOOD_GROUPS:
        BloodStock.objects.get_or_create(blood_group=group, defaults={"units": 0})


class Migration(migrations.Migration):
    dependencies = [("account", "0001_initial")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
