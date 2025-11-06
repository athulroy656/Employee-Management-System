from django.core.management.base import BaseCommand
from employee.models import LeaveType, LeaveBalance, CustomUser
from datetime import datetime

class Command(BaseCommand):
    help = 'Sets up initial leave types and balances'

    def handle(self, *args, **kwargs):
        # Create leave types
        leave_types = [
            {
                'name': 'Casual',
                'description': 'For personal errands and short breaks',
                'default_days': 7
            },
            {
                'name': 'Sick',
                'description': 'For medical reasons and health issues',
                'default_days': 7
            },
            {
                'name': 'Personal',
                'description': 'For important personal matters',
                'default_days': 3
            },
            {
                'name': 'Annual',
                'description': 'Yearly vacation leave',
                'default_days': 3
            }
        ]

        for leave_type_data in leave_types:
            leave_type, created = LeaveType.objects.get_or_create(
                name=leave_type_data['name'],
                defaults={
                    'description': leave_type_data['description'],
                    'default_days': leave_type_data['default_days']
                }
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'Created leave type: {leave_type.name}'))
            else:
                self.stdout.write(f'Leave type already exists: {leave_type.name}')

        # Set up initial balances for all employees
        current_year = datetime.now().year
        employees = CustomUser.objects.filter(is_employee=True)
        leave_types = LeaveType.objects.all()

        for employee in employees:
            for leave_type in leave_types:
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
                            f'Created leave balance for {employee.username}: {leave_type.name}'
                        )
                    )
                else:
                    self.stdout.write(
                        f'Leave balance already exists for {employee.username}: {leave_type.name}'
                    ) 