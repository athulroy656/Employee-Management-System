from django.db import migrations

def update_employee_statuses(apps, schema_editor):
    Employee = apps.get_model('employee', 'Employee')
    for employee in Employee.objects.filter(employment_status='NEW'):
        employee.employment_status = 'PERMANENT'
        employee.save()

class Migration(migrations.Migration):

    dependencies = [
        ('employee', '0011_employee_employment_status'),
    ]

    operations = [
        migrations.RunPython(update_employee_statuses),
    ] 