from django.core.management.base import BaseCommand
from employee.models import Department

class Command(BaseCommand):
    help = 'Adds default departments to the database'

    def handle(self, *args, **options):
        # List of departments to create
        departments = [
            {'name': 'Engineering', 'description': 'Software, hardware, and systems engineering'},
            {'name': 'Human Resources', 'description': 'HR management and employee relations'},
            {'name': 'Finance', 'description': 'Financial planning, accounting, and analysis'},
            {'name': 'Marketing', 'description': 'Marketing, advertising, and brand management'},
            {'name': 'Sales', 'description': 'Sales and business development'},
            {'name': 'Customer Support', 'description': 'Customer service and technical support'},
            {'name': 'Research & Development', 'description': 'Product research and innovation'},
            {'name': 'Operations', 'description': 'Day-to-day business operations'},
            {'name': 'Information Technology', 'description': 'IT infrastructure and support'},
            {'name': 'Legal', 'description': 'Legal compliance and affairs'},
            {'name': 'Administration', 'description': 'Office administration and management'},
            {'name': 'Procurement', 'description': 'Supply chain and procurement'},
            {'name': 'Quality Assurance', 'description': 'Quality control and assurance'}
        ]
        
        # Count departments added and skipped
        added = 0
        skipped = 0
        
        for dept in departments:
            # Check if department already exists
            if not Department.objects.filter(name=dept['name']).exists():
                Department.objects.create(
                    name=dept['name'],
                    description=dept['description']
                )
                added += 1
                self.stdout.write(self.style.SUCCESS(f"Added department: {dept['name']}"))
            else:
                skipped += 1
                self.stdout.write(self.style.WARNING(f"Skipped existing department: {dept['name']}"))
        
        self.stdout.write(self.style.SUCCESS(f"Added {added} departments, skipped {skipped} existing departments")) 