from django.db import migrations
from django.utils import timezone

def create_leave_types(apps, schema_editor):
    LeaveType = apps.get_model('employee', 'LeaveType')
    Employee = apps.get_model('employee', 'Employee')
    LeaveBalance = apps.get_model('employee', 'LeaveBalance')
    
    # Create default leave types
    leave_types_data = [
        ('Casual', 'Casual leave for personal matters', 12),
        ('Sick', 'Leave for health issues', 15),
        ('Personal', 'Leave for personal reasons', 10),
        ('Annual', 'Annual vacation leave', 20),
    ]
    
    for name, desc, days in leave_types_data:
        leave_type, created = LeaveType.objects.get_or_create(
            name=name,
            defaults={
                'description': desc,
                'default_days': days
            }
        )

    # Create leave balances for all existing employees
    current_year = timezone.now().year
    for employee in Employee.objects.all():
        for leave_type in LeaveType.objects.all():
            LeaveBalance.objects.get_or_create(
                employee=employee,
                leave_type=leave_type,
                year=current_year,
                defaults={
                    'total_days': leave_type.default_days,
                    'used_days': 0,
                    'remaining_days': leave_type.default_days
                }
            )

def remove_leave_types(apps, schema_editor):
    LeaveType = apps.get_model('employee', 'LeaveType')
    LeaveType.objects.all().delete()

class Migration(migrations.Migration):
    dependencies = [
        ('employee', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(create_leave_types, remove_leave_types),
    ] 