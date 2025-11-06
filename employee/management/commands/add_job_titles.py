from django.core.management.base import BaseCommand
from employee.models import Role

class Command(BaseCommand):
    help = 'Adds default job titles to the database'

    def handle(self, *args, **options):
        # List of job titles to create
        job_titles = [
            {'name': 'Software Engineer', 'description': 'Designs, develops, and maintains software applications'},
            {'name': 'Product Manager', 'description': 'Oversees product development and strategy'},
            {'name': 'Data Analyst', 'description': 'Analyzes and interprets complex data sets'},
            {'name': 'Marketing Specialist', 'description': 'Develops and implements marketing strategies'},
            {'name': 'HR Coordinator', 'description': 'Handles day-to-day HR operations and employee relations'},
            {'name': 'Financial Analyst', 'description': 'Analyzes financial data and prepares reports'},
            {'name': 'Sales Manager', 'description': 'Leads sales team and develops sales strategies'},
            {'name': 'Customer Service Representative', 'description': 'Provides support and assistance to customers'},
            {'name': 'Project Manager', 'description': 'Plans and oversees projects from inception to completion'},
            {'name': 'UX/UI Designer', 'description': 'Designs user-friendly interfaces for digital products'},
            {'name': 'Systems Administrator', 'description': 'Maintains and configures computer systems and networks'},
            {'name': 'Quality Assurance Tester', 'description': 'Tests software for bugs and usability issues'},
            {'name': 'Content Writer', 'description': 'Creates written content for various platforms'},
            {'name': 'Business Analyst', 'description': 'Analyzes business processes and recommends improvements'},
            {'name': 'Operations Manager', 'description': 'Oversees daily business operations'},
            {'name': 'Executive Assistant', 'description': 'Provides administrative support to executives'},
            {'name': 'Legal Counsel', 'description': 'Provides legal advice and representation'},
            {'name': 'Research Scientist', 'description': 'Conducts research and development activities'}
        ]
        
        # Count job titles added and skipped
        added = 0
        skipped = 0
        
        for job in job_titles:
            # Check if job title already exists
            if not Role.objects.filter(name=job['name']).exists():
                Role.objects.create(
                    name=job['name'],
                    description=job['description']
                )
                added += 1
                self.stdout.write(self.style.SUCCESS(f"Added job title: {job['name']}"))
            else:
                skipped += 1
                self.stdout.write(self.style.WARNING(f"Skipped existing job title: {job['name']}"))
        
        self.stdout.write(self.style.SUCCESS(f"Added {added} job titles, skipped {skipped} existing job titles")) 