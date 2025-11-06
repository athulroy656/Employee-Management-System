from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from .models import CustomUser, LeaveType, EmployeeLeave

@receiver(post_save, sender=CustomUser)
def create_leave_balances(sender, instance, created, **kwargs):
    if created and instance.is_employee:  # Only when a new employee user is created
        current_year = timezone.now().year
        for leave_type in LeaveType.objects.all():
            EmployeeLeave.objects.get_or_create(
                employee=instance,
                leave_type=leave_type,
                year=current_year,
                defaults={
                    'total_days': leave_type.default_days,
                    'used_days': 0,
                    'remaining_days': leave_type.default_days
                }
            )