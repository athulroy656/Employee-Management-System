from django.core.management.base import BaseCommand
from employee.models import Employee, LeaveType, LeaveBalance
from datetime import datetime

class Command(BaseCommand):
    help = 'Sets up leave balances for all employees'

    def handle(self, *args, **kwargs):
        current_year = datetime.now().year
        employees = Employee.objects.all()
        leave_types = LeaveType.objects.all()

        for employee in employees:
            for leave_type in leave_types:
                # Check if balance already exists
                balance, created = LeaveBalance.objects.get_or_create(
                    employee=employee,
                    leave_type=leave_type,
                    year=current_year,
                    defaults={
                        'total_days': leave_type.default_days,
                        'used_days': 0,
                        'remaining_days': leave_type.default_days
                    }
                )
                if created:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'Created leave balance for {employee.first_name} {employee.last_name} - {leave_type.name}'
                        )
                    )
                else:
                    self.stdout.write(
                        f'Leave balance already exists for {employee.first_name} {employee.last_name} - {leave_type.name}'
                    ) 