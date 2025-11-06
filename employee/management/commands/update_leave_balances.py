from django.core.management.base import BaseCommand
from employee.models import LeaveBalance, LeaveType, CustomUser
from django.utils import timezone

class Command(BaseCommand):
    help = 'Updates leave balances for all employees based on current leave type default days'

    def handle(self, *args, **kwargs):
        current_year = timezone.now().year
        employee_count = 0
        
        # Get all employees
        employees = CustomUser.objects.filter(is_employee=True)
        
        for employee in employees:
            for leave_type in LeaveType.objects.all():
                try:
                    # Get or create leave balance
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
                    
                    if not created:
                        # Update existing balance
                        balance.total_days = leave_type.default_days
                        balance.remaining_days = balance.total_days - balance.used_days
                        balance.save()
                        
                    self.stdout.write(f"Updated {leave_type.name} leave balance for {employee.get_full_name()}")
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f"Error updating balance for {employee.get_full_name()}: {str(e)}"))
            
            employee_count += 1
            
        self.stdout.write(self.style.SUCCESS(f"Successfully updated leave balances for {employee_count} employees"))
