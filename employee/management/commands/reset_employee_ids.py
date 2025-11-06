from django.core.management.base import BaseCommand
from employee.models import CustomUser
from django.utils import timezone
import random
import string

class Command(BaseCommand):
    help = 'Reset employee IDs without deleting any data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--prefix',
            type=str,
            default='EMP',
            help='Prefix for the employee IDs (default: EMP)'
        )
        parser.add_argument(
            '--start',
            type=int,
            default=1001,
            help='Starting number for employee IDs (default: 1001)'
        )
        parser.add_argument(
            '--year',
            type=str,
            default=str(timezone.now().year),
            help='Year to include in employee ID (default: current year)'
        )

    def handle(self, *args, **options):
        prefix = options['prefix']
        start_num = options['start']
        year = options['year']
        
        # Get all employees (excluding HR and superusers if needed)
        employees = CustomUser.objects.filter(is_employee=True).order_by('date_joined')
        
        self.stdout.write(self.style.SUCCESS(f'Found {employees.count()} employees to update'))
        
        # Update each employee's ID
        for index, employee in enumerate(employees):
            old_id = employee.employee_id or 'None'
            new_id = f"{prefix}{year}{start_num + index:04d}"
            
            employee.employee_id = new_id
            employee.save(update_fields=['employee_id'])
            
            self.stdout.write(
                self.style.SUCCESS(f'Updated employee {employee.get_full_name()}: {old_id} → {new_id}')
            )
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully reset {employees.count()} employee IDs')
        )
