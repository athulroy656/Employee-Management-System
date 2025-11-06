from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import redirect
from django.contrib import messages
from functools import wraps

def hr_required(function):
    """Decorator to check if the user is HR"""
    @wraps(function)
    def wrap(request, *args, **kwargs):
        if request.user.is_hr:
            return function(request, *args, **kwargs)
        else:
            messages.error(request, '❌ You do not have permission to access this page.')
            return redirect('employee_dashboard')
    return wrap

def active_employee_required(function):
    """Decorator to check if the employee is active
    
    If employee is inactive, they can only access the contact_hr page
    """
    @wraps(function)
    def wrap(request, *args, **kwargs):
        # Allow access if user is active
        if request.user.is_active:
            return function(request, *args, **kwargs)
        # If user is inactive but trying to access contact_hr, allow it
        elif request.path.endswith('/contact_hr/') or 'contact_hr' in request.path:
            return function(request, *args, **kwargs)
        # For all other pages, redirect to contact_hr with a message
        else:
            messages.warning(request, '⚠️ Your account has been deactivated. You can only contact HR.')
            return redirect('contact_hr')
    return wrap
