from django.apps import AppConfig


class EmployeeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'employee'

    def ready(self):
        """Run code when the app starts"""
        try:
            # Import is placed here to avoid AppRegistryNotReady exception
            from .views import schedule_auto_checkout_check
            
            # Start the auto-checkout background checker
            schedule_auto_checkout_check()
            print("Started auto-checkout background checker")
        except Exception as e:
            print(f"Error starting auto-checkout checker: {e}")
