from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.db import models
from django.contrib.auth import logout
from django.core.mail import send_mail
from django.conf import settings
from django.http import JsonResponse
from datetime import datetime
from django.utils import timezone
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .decorators import hr_required, active_employee_required
from .models import CustomUser, Department, Attendance, OTPRecord
import random
from .models import (
    CustomUser,
    Department,
    LeaveRequest,
    Attendance,
    LeaveType,
    EmployeeLeave,
    Holiday,
    OTPRecord,
    LeaveBalance,
    ContactMessage
)
from django.contrib.auth import login, authenticate, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail, EmailMessage
from django.utils import timezone
from django.db.models import Q, Count
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.contrib.auth.tokens import default_token_generator
from django.contrib.sites.shortcuts import get_current_site
from django.views.decorators.csrf import csrf_protect
from django.http import JsonResponse, HttpResponseForbidden
from django.template.loader import render_to_string
from django.conf import settings
from django.db import IntegrityError
from django.urls import reverse
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from datetime import datetime, timedelta
import random
import string
import threading
import json

User = get_user_model()

def is_hr(user):
    return user.is_authenticated and user.is_hr

def hr_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not is_hr(request.user):
            messages.error(request, "You do not have permission to access this page.")
            return redirect('login')
        try:
            return view_func(request, *args, **kwargs)
        except Exception as e:
            print(f"Error in {view_func.__name__}: {str(e)}")
            messages.error(request, "An error occurred. Please contact the administrator.")
            return redirect('hr_dashboard')
    return wrapper

@login_required
@active_employee_required
def employee_dashboard(request):
    """Employee dashboard view showing attendance, leaves, and other relevant information"""
    employee = request.user
    today = timezone.now().date()

    # Get today's attendance
    today_attendance = Attendance.objects.filter(
        employee=employee,
        check_in__date=today
    ).first()

    # Get leave balance for current year
    current_year = timezone.now().year
    leave_balance = LeaveBalance.objects.filter(employee=employee, year=current_year).first()
    
    # If no leave balance exists for current year, create it for all leave types
    if not leave_balance:
        leave_types = LeaveType.objects.all()
        for leave_type in leave_types:
            LeaveBalance.objects.create(
                employee=employee,
                leave_type=leave_type,
                year=current_year,
                total_days=leave_type.default_days
            )

    # Get pending leave requests
    pending_leaves = LeaveRequest.objects.filter(
        employee=employee,
        status='Pending'
    ).order_by('-created_at')
    
    # Get recent leave requests for the dashboard
    recent_leaves = LeaveRequest.objects.filter(
        employee=employee
    ).order_by('-created_at')[:5]

    # Get recent attendance records
    recent_attendance = Attendance.objects.filter(
        employee=employee
    ).order_by('-check_in')[:5]

    # Get upcoming holidays
    upcoming_holidays = Holiday.objects.filter(
        date__gte=today
    ).order_by('date')[:3]

    # Get active leave if any
    active_leave = LeaveRequest.objects.filter(
        employee=employee,
        status='Approved',
        start_date__lte=today,
        end_date__gte=today
    ).first()

    # Get all leave balances for current year
    leave_balances = LeaveBalance.objects.filter(
        employee=employee,
        year=current_year
    )

    # Check if employee is deactivated
    is_deactivated = not employee.is_active

    context = {
        'employee': employee,
        'today_attendance': today_attendance,
        'leave_balances': leave_balances,
        'pending_leaves': pending_leaves,
        'recent_attendance': recent_attendance,
        'upcoming_holidays': upcoming_holidays,
        'active_leave': active_leave,
        'is_deactivated': is_deactivated,
        'previous_status': employee.employment_status,
        'recent_leaves': recent_leaves
    }
    return render(request, 'employee/employee_dashboard.html', context)

def about(request):
    """About page view"""
    context = {
        'company_name': 'Employee Management System',
        'description': 'A comprehensive system for managing employee information, attendance, and leave requests.',
        'features': [
            'Employee Registration and Authentication',
            'Attendance Management',
            'Leave Management',
            'HR Dashboard',
            'Auto Checkout System',
            'Email Notifications'
        ],
        'contact_email': settings.DEFAULT_FROM_EMAIL
    }
    return render(request, 'employee/about.html', context)

@login_required
def logout_view(request):
    """Handle user logout with proper cache control to prevent back button issues"""
    user = request.user
    
    # Perform Django logout which clears the session
    logout(request)
    
    # Create a response with redirect
    response = redirect('home')
    
    # Add cache control headers to prevent browser caching
    response['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
    response['Pragma'] = 'no-cache'  # HTTP 1.0 compatibility
    response['Expires'] = '0'  # For proxies
    
    # Clear any cookies related to the session
    response.delete_cookie('sessionid')
    
    # Clear any existing messages first to prevent multiple messages from appearing
    storage = messages.get_messages(request)
    storage.used = True
    
    # Add success message
    messages.success(request, f'✅ Goodbye, {user.first_name}! You have been logged out.')
    
    return response

def hr_login(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        remember_me = request.POST.get('remember_me') == 'on'
        
        # Basic email validation
        if not email or '@' not in email or '.' not in email:
            messages.error(request, '❌ Please enter a valid email address.')
            return render(request, 'employee/hr_login.html')
        
        # Check for login attempts (simple implementation)
        session_key = f'hr_login_attempts_{email}'
        login_attempts = request.session.get(session_key, 0)
        
        # If too many attempts, show error
        if login_attempts >= 5:
            messages.error(request, '❌ Too many failed login attempts. Please try again later or reset your password.')
            return render(request, 'employee/hr_login.html')
        
        try:
            user = User.objects.get(email=email)
            
            # Check user permissions
            if not user.is_active:
                messages.error(request, '❌ Invalid email or password.')
                request.session[session_key] = login_attempts + 1
                return render(request, 'employee/hr_login.html')
            
            if not user.is_hr:
                messages.error(request, '❌ Invalid email or password.')
                request.session[session_key] = login_attempts + 1
                return render(request, 'employee/hr_login.html')
            
            # Authenticate user
            user_auth = authenticate(username=email, password=password)
            if user_auth is not None:
                # Reset login attempts on successful login
                if session_key in request.session:
                    del request.session[session_key]
                
                # Login user
                login(request, user_auth)
                
                # Handle remember me setting
                if not remember_me:
                    # Session expires when browser closes
                    request.session.set_expiry(0)
                else:
                    # Session expires in 2 weeks (in seconds)
                    request.session.set_expiry(60 * 60 * 24 * 14)
                
                messages.success(request, f'✅ Welcome back, {user.first_name}!')
                return redirect('hr_dashboard')
            else:
                # Use consistent error message for security
                messages.error(request, '❌ Invalid email or password.')
                request.session[session_key] = login_attempts + 1
        except User.DoesNotExist:
            # Use consistent error message for security
            messages.error(request, '❌ Invalid email or password.')
            request.session[session_key] = login_attempts + 1
        
    return render(request, 'employee/hr_login.html')

def home(request):
    # Get total number of employees
    total_employees = CustomUser.objects.filter(is_active=True, is_employee=True).count()
    
    # Calculate today's attendance percentage
    today = timezone.now().date()
    total_present = Attendance.objects.filter(
        check_in__date=today
    ).values('employee').distinct().count()
    
    attendance_percentage = (total_present / total_employees * 100) if total_employees > 0 else 0
    
    # Get recent activities (e.g., recent leave requests, new employees)
    recent_leaves = LeaveRequest.objects.order_by('-created_at')[:5]
    
    context = {
        'total_employees': total_employees,
        'attendance_percentage': round(attendance_percentage, 1),
        'recent_leaves': recent_leaves,
    }
    return render(request, 'employee/home.html', context)

def employee_register(request):
    if request.method == 'POST':
        try:
            first_name = request.POST.get('first_name')
            last_name = request.POST.get('last_name')
            email = request.POST.get('email')
            password1 = request.POST.get('password1')
            password2 = request.POST.get('password2')
            phone = request.POST.get('phone', '')  # Get phone number if provided
            
            # Validate input fields - prevent whitespace-only entries
            if not first_name.strip() or not last_name.strip():
                messages.error(request, '❌ Name fields cannot be empty or contain only whitespace.')
                return redirect('/?register=true')
                
            if not password1.strip() or not password2.strip():
                messages.error(request, '❌ Password fields cannot be empty or contain only whitespace.')
                return redirect('/?register=true')

            # Validate passwords match
            if password1 != password2:
                messages.error(request, '❌ Passwords do not match. Please try again.')
                return redirect('/?register=true')

            # Check if email already exists
            if User.objects.filter(email=email).exists():
                messages.error(request, '❌ Email already registered. Please use a different email.')
                return redirect('/?register=true')

            # Create user
            user = User.objects.create_user(
                username=email,  # Use email as username
                email=email,
                password=password1,
                first_name=first_name,
                last_name=last_name,
                is_employee=True,
                phone_number=phone  # Save phone number if provided
            )

            # Get or create default department
            default_department, _ = Department.objects.get_or_create(
                name='Unassigned',
                defaults={
                    'description': 'Default department for new employees',
                    'roles': ['Unassigned']  # Default role in the roles JSONField
                }
            )

            # Set department and job title for the user
            user.department = default_department
            user.job_title = 'Not Assigned'
            user.save()

            # Generate verification URL
            current_site = get_current_site(request)
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            verification_url = f"http://{current_site.domain}/verify-email/{uid}/{token}/"

            # Send welcome email
            subject = 'Welcome to Employee Management System'
            message = f"""
            Hello {first_name},

            Thank you for registering with our Employee Management System. Please click the link below to verify your email address:

            {verification_url}

            If you didn't create an account, you can safely ignore this email.

            Best regards,
            EMS Team
            """
            
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )

            # Use Django's messaging system for the success message
            # Clear any existing messages first to prevent multiple messages from appearing
            storage = messages.get_messages(request)
            storage.used = True
            
            # Add the registration success message
            messages.success(request, f'✅ Registration successful! Welcome {first_name}! Please check your email to verify your account.')
            return redirect('employee_login')

        except IntegrityError as e:
            messages.error(request, '❌ An error occurred during registration. Please try again.')
            return redirect('/?register=true')
        except Exception as e:
            messages.error(request, f'❌ An unexpected error occurred: {str(e)}')
            return redirect('/?register=true')

    # For GET requests, redirect to home page with register modal parameter
    return redirect('/?register=true')

@login_required
@hr_required
def hr_dashboard(request):
    # Count total employees (users who are employees)
    total_employees = CustomUser.objects.filter(is_employee=True).count()
    
    # Get pending leave requests
    pending_leaves = LeaveRequest.objects.filter(status='Pending').count()
    
    # Get recent leave requests
    recent_leaves = LeaveRequest.objects.order_by('-start_date')[:5]
    
    # Count active and inactive employees
    active_employees = CustomUser.objects.filter(is_employee=True, is_active=True).count()
    inactive_employees = CustomUser.objects.filter(is_employee=True, is_active=False).count()
    
    # Get employees with restrictions
    restricted_employees = CustomUser.objects.filter(
        is_employee=True,
        is_restricted=True
    ).order_by('-missed_checkouts')
    
    # Get employees with missed checkouts
    employees_with_missed_checkouts = CustomUser.objects.filter(
        is_employee=True,
        is_restricted=False, 
        missed_checkouts__gt=0
    ).order_by('-missed_checkouts')
    
    context = {
        'total_employees': total_employees,
        'pending_leaves': pending_leaves,
        'recent_leaves': recent_leaves,
        'active_employees': active_employees,
        'inactive_employees': inactive_employees,
        'restricted_employees': restricted_employees,
        'employees_with_missed_checkouts': employees_with_missed_checkouts,
        'hr_user': request.user  # Since we're using CustomUser, the HR user is the logged-in user
    }
    return render(request, 'employee/hr_dashboard.html', context)

def verify_email(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        messages.success(request, '✅ Thank you for verifying your email. You can now login.')
        return redirect('employee_login')
    else:
        messages.error(request, '❌ The verification link is invalid or has expired.')
        return redirect('home')

def employee_login(request):
    # Always redirect POST requests to GET to prevent form resubmission on refresh
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        remember_me = request.POST.get('remember_me') == 'on'
        
        # Basic email validation
        if not email or '@' not in email or '.' not in email:
            messages.error(request, '❌ Please enter a valid email address.')
            return redirect('employee_login')
            
        # Check for login attempts (simple implementation)
        session_key = f'login_attempts_{email}'
        login_attempts = request.session.get(session_key, 0)
        
        # If too many attempts, show error
        if login_attempts >= 5:
            messages.error(request, '❌ Too many failed login attempts. Please try again later or reset your password.')
            return redirect('employee_login')
        
        try:
            user = User.objects.get(email=email)
            
            # Authenticate the user regardless of active status
            user_auth = authenticate(username=email, password=password)
            
            # If authentication successful and is an employee
            if user_auth is not None and user.is_employee:
                # Reset login attempts on successful login
                if session_key in request.session:
                    del request.session[session_key]
                
                # Check if account is inactive but still allow login
                if not user.is_active:
                    login(request, user_auth)
                    messages.warning(request, '⚠ Your account has been deactivated. You can only contact HR.')
                    return redirect('employee_dashboard')  # Will be redirected to restricted view by decorator
                else:
                    # Normal active user login
                    login(request, user_auth)
                    
                    # Handle remember me setting
                    if not remember_me:
                        # Session expires when browser closes
                        request.session.set_expiry(0)
                    else:
                        # Session expires in 2 weeks (in seconds)
                        request.session.set_expiry(60 * 60 * 24 * 14)
                        
                    messages.success(request, f'✅ Welcome back, {user.first_name}!')
                    return redirect('employee_dashboard')
            else:
                # Use consistent error message for security
                messages.error(request, '❌ Invalid email or password.')
                # Increment login attempts
                request.session[session_key] = login_attempts + 1
                return redirect('employee_login')
        except User.DoesNotExist:
            # Use consistent error message for security
            messages.error(request, '❌ Invalid email or password.')
            # Increment login attempts
            request.session[session_key] = login_attempts + 1
            return redirect('employee_login')
        
    # GET request - render the login page
    return render(request, 'employee/employee_login.html')

def employee_forgot_password(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        try:
            user = User.objects.get(email=email, is_employee=True)
            
            # Generate OTP
            otp = ''.join(random.choices(string.digits, k=6))
            expires_at = timezone.now() + timedelta(minutes=10)
            
            # Save OTP record
            OTPRecord.objects.create(
                email=email,
                otp=otp,
                expires_at=expires_at
            )
            
            # Send OTP email
            subject = 'Password Reset OTP'
            message = f"""
            Hello {user.first_name},

            Your OTP for password reset is: {otp}

            This OTP will expire in 10 minutes.

            If you didn't request this, please ignore this email.

            Best regards,
            EMS Team
            """
            
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            
            messages.success(request, '✅ OTP has been sent to your email.')
            return redirect('employee_password_reset_verify')
            
        except User.DoesNotExist:
            messages.error(request, '❌ No employee account found with this email.')
            
    return render(request, 'employee/forgot_password.html')

def schedule_auto_checkout_check():
    """Schedule regular checks for auto-checkout and status updates"""
    def run_checks():
        while True:
            try:
                print("Auto-checkout and employee status background checker started")
                check_for_auto_checkouts()
                update_employee_statuses()
                # Wait for 5 minutes before next check
                threading.Event().wait(300)
            except Exception as e:
                print(f"Error in auto-checkout checker: {str(e)}")
                # Wait for 1 minute before retrying after error
                threading.Event().wait(60)

    checker_thread = threading.Thread(target=run_checks, daemon=True)
    checker_thread.start()
    print("Started auto-checkout background checker")

def check_for_auto_checkouts():
    """Checks all unclosed attendance records and performs auto-checkout if needed"""
    now = timezone.now()
    unclosed_records = Attendance.objects.filter(
        check_out__isnull=True,
        auto_checkout=False,
        check_in__lt=now - timedelta(hours=12)  # Records older than 12 hours
    )
    
    auto_checkout_count = 0
    for record in unclosed_records:
        if record.should_auto_checkout():
            record.perform_auto_checkout()
            auto_checkout_count += 1
    
    print(f"Auto-checkout performed for {auto_checkout_count} records")

def update_employee_statuses():
    """Update employee statuses based on active leaves and return dates"""
    today = timezone.now().date()
    
    # Find employees currently on leave
    active_leaves = LeaveRequest.objects.filter(
        status='Approved',
        start_date__lte=today,
        end_date__gte=today
    )
    
    # Find employees who should return today
    returning_today = LeaveRequest.objects.filter(
        status='Approved',
        end_date=today - timedelta(days=1)  # Yesterday's end date
    )
    
    leave_count = 0
    return_count = 0
    
    # Update status for employees on leave
    for leave in active_leaves:
        if leave.employee.employment_status != 'ON_LEAVE':
            leave.employee.employment_status = 'ON_LEAVE'
            leave.employee.save()
            leave_count += 1
    
    # Update status for returning employees
    for leave in returning_today:
        if leave.employee.employment_status == 'ON_LEAVE':
            leave.employee.employment_status = 'PERMANENT'  # Or their previous status
            leave.employee.save()
            return_count += 1
    
    print(f"Updated employee statuses: {leave_count} on leave, {return_count} returned")

@login_required
@active_employee_required
def profile(request):
    """Employee profile view and edit functionality"""
    user = request.user
    
    # Get attendance statistics
    current_month = timezone.now().month
    current_year = timezone.now().year
    
    monthly_attendance = Attendance.objects.filter(
        employee=user,
        check_in__month=current_month,
        check_in__year=current_year
    ).count()
    
    # Get leave statistics
    pending_leaves = LeaveRequest.objects.filter(
        employee=user,
        status='Pending'
    ).count()
    
    approved_leaves = LeaveRequest.objects.filter(
        employee=user,
        status='Approved'
    ).count()
    
    # Get leave balance for current year
    leave_balances = LeaveBalance.objects.filter(
        employee=user,
        year=current_year
    )
    
    context = {
        'user': user,
        'monthly_attendance': monthly_attendance,
        'pending_leaves': pending_leaves,
        'approved_leaves': approved_leaves,
        'department': user.department,
        'job_title': user.job_title,
        'leave_balances': leave_balances,
        'employee_id': user.employee_id,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'email': user.email,
        'phone_number': user.phone_number,
        'dob': user.dob,
        'gender': user.gender,
        'address': user.address,
        'city': user.city,
        'state': user.state,
        'country': user.country,
        'zip_code': user.zip_code,
        'emergency_contact_name': user.emergency_contact_name,
        'emergency_contact_phone': user.emergency_contact_phone,
        'emergency_contact_relationship': user.emergency_contact_relationship,
        'profile_picture': user.profile_picture
    }
    
    return render(request, 'employee/profile.html', context)

@login_required
@active_employee_required
def edit_profile(request):
    """Handle employee profile editing"""
    user = request.user
    
    if request.method == 'POST':
        # Get form data
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        email = request.POST.get('email')
        phone_number = request.POST.get('phone_number')
        address = request.POST.get('address')
        city = request.POST.get('city')
        state = request.POST.get('state')
        country = request.POST.get('country')
        zip_code = request.POST.get('zip_code')
        gender = request.POST.get('gender')
        dob = request.POST.get('dob')
        emergency_contact_name = request.POST.get('emergency_contact_name')
        emergency_contact_phone = request.POST.get('emergency_contact_phone')
        emergency_contact_relationship = request.POST.get('emergency_contact_relationship')
        
        # Update profile fields
        try:
            user.first_name = first_name
            user.last_name = last_name
            user.email = email
            user.phone_number = phone_number
            user.address = address
            user.city = city
            user.state = state
            user.country = country
            user.zip_code = zip_code
            
            if gender in dict(CustomUser.GENDER_CHOICES):
                user.gender = gender
                
            if dob:
                try:
                    user.dob = datetime.strptime(dob, '%Y-%m-%d').date()
                except ValueError:
                    messages.error(request, '❌ Invalid date format. Please use YYYY-MM-DD')
                    return redirect('employee_dashboard')
            
            user.emergency_contact_name = emergency_contact_name
            user.emergency_contact_phone = emergency_contact_phone
            user.emergency_contact_relationship = emergency_contact_relationship
            
            user.save()
            messages.success(request, '✅ Profile updated successfully!')
            return redirect('employee_dashboard')
        except Exception as e:
            messages.error(request, f'❌ Error updating profile: {str(e)}')
            return redirect('employee_dashboard')
    
    # For GET request, prepare context with existing data
    context = {
        'employee': user,
        'employee_id': user.employee_id,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'email': user.email,
        'phone_number': user.phone_number or '',
        'dob': user.dob.strftime('%Y-%m-%d') if user.dob else '',
        'gender': user.gender or '',
        'address': user.address or '',
        'city': user.city or '',
        'state': user.state or '',
        'country': user.country or '',
        'zip_code': user.zip_code or '',
        'emergency_contact_name': user.emergency_contact_name or '',
        'emergency_contact_phone': user.emergency_contact_phone or '',
        'emergency_contact_relationship': user.emergency_contact_relationship or '',
        'department': user.department,
        'job_title': user.job_title,
        'profile_picture': user.profile_picture,
        'gender_choices': CustomUser.GENDER_CHOICES
    }
    
    return render(request, 'employee/edit_profile.html', context)
@login_required
@active_employee_required
def leave_management(request):
    """Handle employee leave requests and show leave history"""
    user = request.user
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        # Handle leave cancellation
        if action == 'cancel':
            leave_id = request.POST.get('leave_id')
            cancellation_reason = request.POST.get('cancellation_reason')
            
            try:
                # Validate cancellation reason
                if not cancellation_reason or len(cancellation_reason.strip()) < 10:
                    raise ValueError('Cancellation reason must be at least 10 characters long')
                
                if len(cancellation_reason) > 500:
                    raise ValueError('Cancellation reason cannot exceed 500 characters')
                
                leave_request = LeaveRequest.objects.get(id=leave_id, employee=user)
                if leave_request.status not in ['Pending', 'Approved']:
                    messages.error(request, '❌ Only pending or approved leaves can be cancelled')
                else:
                    # Use the cancel_leave method from the model
                    if leave_request.cancel_leave(cancellation_reason.strip()):
                        messages.success(request, '✅ Leave cancellation request submitted successfully')
                    else:
                        messages.error(request, '❌ Unable to cancel this leave request')
            except LeaveRequest.DoesNotExist:
                messages.error(request, '❌ Leave request not found')
            except Exception as e:
                messages.error(request, f'❌ Error cancelling leave: {str(e)}')
            
            return redirect('leave_management')
        
        # Handle early return
        elif action == 'early_return':
            leave_id = request.POST.get('leave_id')
            return_date = request.POST.get('return_date')
            
            try:
                leave_request = LeaveRequest.objects.get(id=leave_id, employee=user)
                if leave_request.status != 'Approved':
                    messages.error(request, '❌ Only approved leaves can have early returns')
                else:
                    # Convert return date string to date object
                    return_date = datetime.strptime(return_date, '%Y-%m-%d').date()
                    
                    # Validate return date
                    if return_date < leave_request.start_date:
                        messages.error(request, '❌ Return date cannot be before start date')
                    elif return_date >= leave_request.end_date:
                        messages.error(request, '❌ Return date must be before end date')
                    else:
                        # Use the request_early_return method from the model
                        if leave_request.request_early_return(return_date):
                            messages.success(request, '✅ Early return request submitted successfully')
                        else:
                            messages.error(request, '❌ Unable to process early return request')
            except LeaveRequest.DoesNotExist:
                messages.error(request, '❌ Leave request not found')
            except ValueError as e:
                messages.error(request, f'❌ Invalid date format: {str(e)}')
            except Exception as e:
                messages.error(request, f'❌ Error processing early return: {str(e)}')
            
            return redirect('leave_management')
        
        # Handle new leave request
        else:
            leave_type = request.POST.get('leave_type')
            start_date = request.POST.get('start_date')
            end_date = request.POST.get('end_date')
            reason = request.POST.get('reason')
            
            try:
                # Validate reason field
                if not reason or len(reason.strip()) < 10:
                    raise ValueError('Reason must be at least 10 characters long')
                
                if len(reason) > 500:
                    raise ValueError('Reason cannot exceed 500 characters')
                
                if not leave_type:
                    raise ValueError('Please select a leave type')
                    
                # Get the LeaveType instance
                try:
                    leave_type_instance = LeaveType.objects.get(id=leave_type)
                except LeaveType.DoesNotExist:
                    raise ValueError('Invalid leave type selected')
                
                # Validate dates
                try:
                    start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
                    end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
                    today = timezone.now().date()
                    
                    # Validate start date is before end date
                    if start_date > end_date:
                        raise ValueError('End date must be after start date')
                    
                    # Validate start date is not in the past
                    if start_date < today:
                        raise ValueError('Start date cannot be in the past')
                    
                    # Calculate leave duration
                    leave_duration = (end_date - start_date).days + 1
                    
                    # Validate maximum leave duration (30 days per request)
                    if leave_duration > 30:
                        raise ValueError('Leave requests cannot exceed 30 days per request')
                    
                    # Check for overlapping leaves
                    overlapping_leaves = LeaveRequest.objects.filter(
                        employee=user,
                        status__in=['Pending', 'Approved', 'Early_Return_Pending'],
                    ).filter(
                        Q(start_date__lte=end_date) & Q(end_date__gte=start_date)
                    ).exists()
                    
                    if overlapping_leaves:
                        raise ValueError('This leave request overlaps with an existing leave request')
                except (ValueError, TypeError) as e:
                    raise ValueError(f'Invalid date range: {str(e)}')
                
                # Create leave request
                leave_request = LeaveRequest.objects.create(
                    employee=user,
                    leave_type=leave_type_instance,
                    start_date=start_date,
                    end_date=end_date,
                    reason=reason.strip(),
                    status='Pending'
                )
                messages.success(request, '✅ Leave request submitted successfully!')
                return redirect('leave_management')
            except ValueError as e:
                messages.error(request, f'❌ {str(e)}')
            except Exception as e:
                messages.error(request, '❌ An unexpected error occurred. Please try again.')
    
    # Get leave history
    leave_requests = LeaveRequest.objects.filter(employee=user).order_by('-created_at')
    
    # Ensure status values are properly capitalized
    for leave in leave_requests:
        if leave.status == 'approved':
            leave.status = 'Approved'
        elif leave.status == 'pending':
            leave.status = 'Pending'
    
    # Get leave balances for the current year
    current_year = timezone.now().year
    leave_balances = LeaveBalance.objects.filter(employee=user, year=current_year)
    
    context = {
        'leave_requests': leave_requests,
        'leave_balances': leave_balances,
        'leave_types': LeaveType.objects.all()
    }
    
    return render(request, 'employee/leave_management.html', context)

@login_required
def payslip(request):
    """View and download payslip"""
    user = request.user
    
    # Get latest payslip information
    context = {
        'user': user,
        'department': user.department,
        'job_title': user.job_title,
        'basic_salary': user.basic_salary if hasattr(user, 'basic_salary') else 0,
        # Add other payslip details as needed
    }
    
    return render(request, 'employee/payslip.html', context)

@login_required
@active_employee_required
def check_in_out(request):
    """Handle employee check-in and check-out"""
    user = request.user
    now = timezone.now()
    today = now.date()
    
    # Check if employee is on approved leave today
    active_leave = LeaveRequest.objects.filter(
        employee=user,
        status='Approved',
        start_date__lte=today,
        end_date__gte=today
    ).first()
    
    if active_leave:
        messages.error(request, '❌ You cannot check in/out while on approved leave')
        return redirect('employee_dashboard')
    
    # Get today's active attendance record if exists (one without a check-out time)
    today_attendance = Attendance.objects.filter(
        employee=user,
        check_in__date=today,
        check_out__isnull=True
    ).first()
    
    # Count today's check-ins
    today_check_ins_count = Attendance.objects.filter(
        employee=user,
        check_in__date=today
    ).count()
    
    # Get user's missed checkouts and restriction status
    missed_checkouts = user.missed_checkouts
    is_restricted = user.is_restricted
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'check_in':
            # Check if there's an active attendance record (without checkout)
            if today_attendance:
                messages.error(request, '❌ You must check out before checking in again')
            # Check if daily limit reached
            elif today_check_ins_count >= 2:
                messages.error(request, '❌ Daily check-in limit reached (2 per day)')
            elif is_restricted:
                messages.error(request, '❌ Your account is restricted due to missed checkouts')
            else:
                # Create new attendance record with explicit time
                attendance = Attendance(
                    employee=user,
                    check_in=now  # Using the exact time from timezone.now()
                )
                attendance.save()
                messages.success(request, '✅ Successfully checked in!')
        
        elif action == 'check_out' and today_attendance and not today_attendance.check_out:
            # Update existing attendance record with check out time
            today_attendance.check_out = now
            today_attendance.save()
            messages.success(request, '✅ Successfully checked out!')
        
        else:
            messages.error(request, '❌ Invalid action or attendance record already exists')
        
        return redirect('check_in_out')
    
    # Calculate remaining check-ins for today (limit is 2)
    check_ins_remaining = max(0, 2 - today_check_ins_count)
    
    # Get recent attendance records for display
    attendance_records = Attendance.objects.filter(
        employee=user
    ).order_by('-check_in')[:7]  # Show last 7 records
    
    # Create a more descriptive message about check-ins used
    if today_attendance and not today_attendance.check_out:
        # If there's an active check-in, make sure it's counted properly
        check_in_message = f"You have used {today_check_ins_count} of 2 check-ins today (1 active)"
    else:
        check_in_message = f"You have used {today_check_ins_count} of 2 check-ins today"
    
    context = {
        'today_attendance': today_attendance,
        'current_time': now,
        'today_check_ins_count': today_check_ins_count,
        'missed_checkouts': missed_checkouts,
        'is_restricted': is_restricted,
        'check_ins_remaining': check_ins_remaining,
        'attendance_records': attendance_records,
        'check_in_message': check_in_message
    }
    
    return render(request, 'employee/check_in_out.html', context)

@login_required
@hr_required
def search_employees(request):
    """API endpoint to search employees by name, ID, or department"""
    query = request.GET.get('query', '').strip()
    department_id = request.GET.get('department', '')
    
    employees = CustomUser.objects.filter(is_staff=False)
    
    # Apply filters
    if query:
        employees = employees.filter(
            Q(first_name__icontains=query) | 
            Q(last_name__icontains=query) | 
            Q(email__icontains=query) | 
            Q(id__icontains=query)
        )
    
    if department_id:
        try:
            employees = employees.filter(department_id=department_id)
        except ValueError:
            pass
    
    # Limit results
    employees = employees[:20]
    
    # Format response
    employee_data = [{
        'id': employee.id,
        'first_name': employee.first_name,
        'last_name': employee.last_name,
        'email': employee.email,
        'department': employee.department.name if employee.department else None,
        'job_title': employee.job_title,
        'is_active': employee.is_active
    } for employee in employees]
    
    return JsonResponse({'employees': employee_data})

@login_required
@active_employee_required
def attendance_history(request):
    """View attendance history"""
    user = request.user
    
    # Get attendance records for the current month by default
    current_month = timezone.now().month
    current_year = timezone.now().year
    
    attendance_records = Attendance.objects.filter(
        employee=user,
        check_in__month=current_month,
        check_in__year=current_year
    ).order_by('-check_in')
    
    context = {
        'attendance_records': attendance_records,
        'current_month': current_month,
        'current_year': current_year
    }
    
    return render(request, 'employee/attendance_history.html', context)

@login_required
@hr_required
def view_employee_details(request, employee_id):
    """HR view for employee details"""
    employee = get_object_or_404(CustomUser, id=employee_id, is_employee=True)
    
    # Get employee statistics
    attendance_count = Attendance.objects.filter(employee=employee).count()
    leave_count = LeaveRequest.objects.filter(employee=employee).count()
    
    # Get departments for department assignment dropdown
    departments = Department.objects.all()
    
    # Get leave requests and attendance records for the employee
    leave_requests = LeaveRequest.objects.filter(employee=employee).order_by('-created_at')
    attendance_records = Attendance.objects.filter(employee=employee).order_by('-check_in')
    
    context = {
        'employee': employee,
        'attendance_count': attendance_count,
        'leave_count': leave_count,
        'department': employee.department,
        'job_title': employee.job_title,
        'departments': departments,
        'leave_requests': leave_requests,
        'attendance_records': attendance_records
    }
    
    # Fix template path - use the existing employee_details.html template
    return render(request, 'employee/employee_details.html', context)

@login_required
@hr_required
def view_attendance_records(request):
    """HR view for all attendance records"""
    # Get all attendance records, newest first
    attendance_records = Attendance.objects.all().order_by('-check_in')
    
    context = {
        'attendance_records': attendance_records
    }
    
    return render(request, 'employee/hr/attendance_records.html', context)

@login_required
@hr_required
def view_leave_requests(request):
    """HR view for all leave requests"""
    # Get all leave requests, newest first
    leave_requests = LeaveRequest.objects.all().order_by('-created_at')
    
    context = {
        'leave_requests': leave_requests
    }
    
    return render(request, 'employee/hr/leave_requests.html', context)

@login_required
@hr_required
def manage_leave(request, leave_id, action):
    """HR function to approve/reject leave requests"""
    leave_request = get_object_or_404(LeaveRequest, id=leave_id)
    
    if action == 'approve':
        # Update leave balance when approving a leave request
        if leave_request.status != 'Approved':  # Only update if not already approved
            try:
                # Calculate leave duration
                leave_duration = (leave_request.end_date - leave_request.start_date).days + 1
                
                # Get the leave balance for the employee and leave type
                year = leave_request.start_date.year
                leave_balance = LeaveBalance.objects.get(
                    employee=leave_request.employee,
                    leave_type=leave_request.leave_type,
                    year=year
                )
                
                # Check if employee has enough leave balance
                if leave_balance.remaining_days < leave_duration:
                    messages.error(request, f'❌ Employee does not have enough {leave_request.leave_type.name} leave balance')
                    return redirect('view_leave_requests')
                
                # Update leave balance
                leave_balance.used_days += leave_duration
                leave_balance.save()
                
                # Update employee status if needed
                today = timezone.now().date()
                if leave_request.start_date <= today <= leave_request.end_date:
                    employee = leave_request.employee
                    if hasattr(employee, 'employee'):
                        employee.employee.previous_status = employee.employee.employment_status
                        employee.employee.employment_status = 'ON_LEAVE'
                        employee.employee.save()
                
                leave_request.status = 'Approved'
                leave_request.save()  # Save the leave request immediately after status update
                messages.success(request, '✅ Leave request approved successfully!')
            except LeaveBalance.DoesNotExist:
                messages.error(request, '❌ Leave balance not found for this employee')
                return redirect('view_leave_requests')
            except Exception as e:
                messages.error(request, f'❌ Error updating leave balance: {str(e)}')
                return redirect('view_leave_requests')
        else:
            messages.info(request, 'ℹ️ Leave request was already approved')
    elif action == 'reject':
        leave_request.status = 'Rejected'
        messages.success(request, '✅ Leave request rejected successfully!')
    elif action == 'approve_cancellation':
        # Handle cancellation approval
        if leave_request.status == 'Cancelled_Pending':
            if leave_request.approve_cancellation(request.user):
                messages.success(request, '✅ Leave cancellation approved successfully!')
            else:
                messages.error(request, '❌ Unable to approve leave cancellation')
        else:
            messages.error(request, '❌ Invalid leave status for cancellation approval')
    elif action == 'approve_early_return':
        # Handle early return approval
        if leave_request.status == 'Early_Return_Pending':
            if leave_request.approve_early_return(request.user):
                messages.success(request, '✅ Early return approved successfully!')
            else:
                messages.error(request, '❌ Unable to approve early return')
        else:
            messages.error(request, '❌ Invalid leave status for early return approval')
    else:
        messages.error(request, '❌ Invalid action')
        return redirect('view_leave_requests')
    
    leave_request.save()
    
    # Send email notification to employee
    subject = f'Leave Request {leave_request.status}'
    message = f"""
    Hello {leave_request.employee.first_name},

    Your leave request from {leave_request.start_date} to {leave_request.end_date} has been {leave_request.status.lower()}.

    Best regards,
    HR Team
    """
    
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[leave_request.employee.email],
        fail_silently=False,
    )
    
    return redirect('view_leave_requests')

@login_required
@hr_required
def view_employee_list(request):
    """HR view for list of all employees"""
    try:
        # Get search parameters
        search_query = request.GET.get('search', '').strip()
        department_id = request.GET.get('department')
        status = request.GET.get('status')
        
        # Start with all employees
        employees = CustomUser.objects.filter(is_employee=True)
        
        # Apply filters
        if search_query:
            employees = employees.filter(
                Q(first_name__icontains=search_query) |
                Q(last_name__icontains=search_query) |
                Q(email__icontains=search_query)
            )
        
        if department_id:
            employees = employees.filter(department_id=department_id)
        
        if status:
            is_active = status.lower() == 'active'
            employees = employees.filter(is_active=is_active)
        
        # Get all departments for filter dropdown
        departments = Department.objects.all()
        
        context = {
            'employees': employees,
            'departments': departments,
            'search_query': search_query,
            'selected_department': department_id,
            'selected_status': status
        }
        
        return render(request, 'employee/employee_list.html', context)
        
    except Exception as e:
        messages.error(request, f'Error loading employee list: {str(e)}')
        return redirect('hr_dashboard')
    
    if department_id:
        employees = employees.filter(department_id=department_id)
    
    if status:
        if status == 'active':
            employees = employees.filter(is_active=True)
        elif status == 'inactive':
            employees = employees.filter(is_active=False)
    
    # Get all departments for filter dropdown
    departments = Department.objects.all()
    
    context = {
        'employees': employees.order_by('first_name'),
        'departments': departments,
        'search_query': search_query,
        'selected_department': department_id,
        'selected_status': status
    }
    
    return render(request, 'employee/employee_list.html', context)

@login_required
def view_employee_details(request, employee_id):
    """View detailed information about an employee"""
    # Check if user is HR or is viewing their own details
    if not request.user.is_hr and str(request.user.id) != str(employee_id):
        messages.error(request, '❌ You do not have permission to view this employee\'s details')
        return redirect('employee_dashboard')
        
    try:
        employee = CustomUser.objects.get(id=employee_id)
        
        # Get attendance history
        attendance_records = Attendance.objects.filter(employee=employee).order_by('-check_in')[:10]
        
        # Get leave history
        leave_requests = LeaveRequest.objects.filter(employee=employee).order_by('-created_at')[:5]
        
        # Status changes not implemented yet
        status_changes = []
        
        context = {
            'employee': employee,
            'attendance_records': attendance_records,
            'leave_requests': leave_requests,
            'status_changes': status_changes,
            'departments': Department.objects.all(),
        }
        
        return render(request, 'employee/employee_details.html', context)
        
    except CustomUser.DoesNotExist:
        messages.error(request, '❌ Employee not found')
        return redirect('view_employee_list')

@login_required
@hr_required
def change_employee_status(request, employee_id):
    """Change the employment status of an employee"""
    print("\n===== CHANGE EMPLOYEE STATUS DEBUG =====")
    print(f"Request method: {request.method}")
    print(f"Employee ID: {employee_id}")
    print(f"POST data: {request.POST}")
    
    if request.method != 'POST':
        print("Error: Invalid request method - not POST")
        messages.error(request, '❌ Invalid request method')
        return redirect('view_employee_details', employee_id=employee_id)
    
    try:
        # Get the employee object
        employee = get_object_or_404(CustomUser, id=employee_id, is_employee=True)
        print(f"Found employee: {employee.first_name} {employee.last_name}")
        print(f"Current employment status: {employee.employment_status}")
        
        # Extract and validate the employment status from the form
        employment_status = request.POST.get('employment_status', '').strip().upper()
        print(f"Processed employment_status from form: {employment_status}")
        
        # Debug information - log all POST parameters
        print("== All POST parameters ==")
        for key, value in request.POST.items():
            print(f"POST parameter: {key} = {value}")
        print("=======================\n")
        
        # Check if we received a valid status
        if not employment_status:
            print("Error: No status selected")
            messages.error(request, '❌ No status selected')
            return redirect('view_employee_details', employee_id=employee_id)
        
        # Validate the status (only HR can set PROBATION or PERMANENT)
        # ON_LEAVE is handled automatically and should not be set manually here
        allowed_manual_statuses = [s[0] for s in CustomUser.STATUS_CHOICES if s[0] not in ['ON_LEAVE']]
        print(f"Allowed manual statuses: {allowed_manual_statuses}")
        
        if employment_status not in allowed_manual_statuses:
            print(f"Error: Invalid status '{employment_status}' not in {allowed_manual_statuses}")
            messages.error(request, '❌ Invalid action')
            return redirect('view_employee_details', employee_id=employee_id)
        
        # Don't allow changing status if employee is on leave
        if employee.employment_status == 'ON_LEAVE':
            print("Error: Cannot change status while employee is on leave")
            messages.warning(request, '⚠ Cannot change status while employee is on approved leave')
            return redirect('view_employee_details', employee_id=employee_id)
        
        # Check if the status is the same as current status
        if employee.employment_status == employment_status:
            print(f"No change needed: status is already {employment_status}")
            messages.info(request, f'Employee is already set to {dict(CustomUser.STATUS_CHOICES).get(employment_status)} status')
            return redirect('view_employee_details', employee_id=employee_id)
        
        # Store the old status for logging
        old_status = employee.employment_status
        old_status_display = dict(CustomUser.STATUS_CHOICES).get(old_status, old_status)
        new_status_display = dict(CustomUser.STATUS_CHOICES).get(employment_status, employment_status)
        
        print(f"Changing status from {old_status} to {employment_status}")
        
        # Update employee status
        employee.employment_status = employment_status
        employee.save()
        
        # Log the status change
        try:
            # Log the status change with the active status and reason containing employment status details
            StatusChangeLog.objects.create(
                employee=employee,
                changed_by=request.user,
                old_status=employee.is_active,  # Current active status
                new_status=employee.is_active,  # Status remains the same
                reason=f"Employment status changed from {old_status_display} to {new_status_display}"
            )
            print(f"Status change logged successfully")
        except Exception as log_error:
            # If logging fails, just continue but print error
            print(f"Error logging status change: {str(log_error)}")
        
        # Success message
        messages.success(request, f'✅ Employee status updated to {new_status_display}')
        print(f"Status updated successfully to {employment_status}")
        print("====================================\n")
        return redirect('view_employee_details', employee_id=employee_id)
        
    except CustomUser.DoesNotExist:
        print("Error: Employee not found")
        messages.error(request, '❌ Employee not found')
        return redirect('view_employee_list')
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        messages.error(request, '❌ Invalid action')
        return redirect('view_employee_details', employee_id=employee_id)

@login_required
@hr_required
def update_employee_status_simple(request, employee_id):
    """A simplified function to update employment status"""
    print("\n===== SIMPLIFIED STATUS UPDATE FUNCTION =====")
    if request.method != 'POST':
        messages.error(request, '❌ Invalid request method')
        return redirect('view_employee_details', employee_id=employee_id)
    
    try:
        # Get the employee
        employee = get_object_or_404(CustomUser, id=employee_id, is_employee=True)
        print(f"Found employee: {employee.first_name} {employee.last_name}")
        
        # Get the new status value directly from POST
        new_status = request.POST.get('status')
        print(f"Received status update request: {new_status} for employee {employee.id}")
        
        # Basic validation
        if not new_status or new_status not in ['PROBATION', 'PERMANENT']:
            print(f"Invalid status value: {new_status}")
            messages.error(request, '❌ Invalid status value')
            return redirect('view_employee_details', employee_id=employee_id)
            
        # Check if employee is on leave
        if employee.employment_status == 'ON_LEAVE':
            messages.warning(request, '⚠ Cannot change status while employee is on approved leave')
            return redirect('view_employee_details', employee_id=employee_id)
        
        # Save old status for logging
        old_status = employee.employment_status
        
        # Update the status
        employee.employment_status = new_status
        employee.save()
        
        # Log the change
        try:
            status_change = StatusChangeLog(
                employee=employee,
                changed_by=request.user,
                old_status=employee.is_active,
                new_status=employee.is_active,
                reason=f"Employment status changed from {dict(CustomUser.STATUS_CHOICES).get(old_status)} to {dict(CustomUser.STATUS_CHOICES).get(new_status)}"
            )
            status_change.save()
            print("Status change logged successfully")
        except Exception as e:
            print(f"Error logging status change: {str(e)}")
        
        messages.success(request, f'✅ Status updated to {dict(CustomUser.STATUS_CHOICES).get(new_status)}')
        print("Status updated successfully")
        return redirect('view_employee_details', employee_id=employee_id)
    
    except Exception as e:
        print(f"Error updating status: {str(e)}")
        messages.error(request, '❌ Error updating status')
        return redirect('view_employee_details', employee_id=employee_id)

@login_required
@hr_required
def toggle_employee_status(request, employee_id):
    """Toggle the active status of an employee (activate/deactivate)"""
    if request.method != 'POST':
        messages.error(request, '❌ Invalid request method')
        return redirect('view_employee_list')
        
    try:
        # Get the employee
        employee = CustomUser.objects.get(id=employee_id)
        
        # Toggle is_active status
        employee.is_active = not employee.is_active
        employee.save()
        
        # We would normally log this change with StatusChangeLog, but it's not defined
        status_text = 'activated' if employee.is_active else 'deactivated'
        
        # Show success message and redirect back to employee list
        messages.success(request, f'✅ Employee {status_text} successfully')
        return redirect('view_employee_list')
        
    except CustomUser.DoesNotExist:
        messages.error(request, '❌ Employee not found')
        return redirect('view_employee_list')
    except Exception as e:
        messages.error(request, f'❌ Error toggling status: {str(e)}')
        return redirect('view_employee_list')

@login_required
@hr_required
def view_leave_requests(request):
    """View all leave requests for HR to approve/reject"""
    # Get all leave requests, ordered by newest first
    leave_requests = LeaveRequest.objects.all().order_by('-created_at')
    
    # Filter by status if requested
    status_filter = request.GET.get('status')
    if status_filter and status_filter != 'all':
        leave_requests = leave_requests.filter(status=status_filter)
    
    # Prepare context for template
    context = {
        'leave_requests': leave_requests,
        'status_filter': status_filter or 'all',
        'title': 'Leave Requests',
    }
    
    return render(request, 'employee/leave_requests.html', context)

@login_required
@hr_required
def manage_leave(request, leave_id, action):
    """Approve or reject leave requests, cancellations, and early returns"""
    try:
        leave_request = LeaveRequest.objects.get(id=leave_id)
        
        if action == 'approve':
            # Validate date range before approving
            today = timezone.now().date()
            
            # Validate dates are in valid range
            if leave_request.start_date > leave_request.end_date:
                messages.error(request, '❌ Cannot approve leave: End date must be after start date')
                return redirect('view_leave_requests')
                
            # Check if leave is backdated (start date is in the past)
            if leave_request.start_date < today:
                # Allow HR to approve backdated leaves but show a warning
                messages.warning(request, '⚠️ Approving a backdated leave request')
            
            # Check leave duration
            leave_duration = (leave_request.end_date - leave_request.start_date).days + 1
            if leave_duration > 30:
                messages.warning(request, f'⚠️ Approving a long leave request ({leave_duration} days)')
            
            # Approve the leave request
            leave_request.status = 'Approved'
            leave_request.save()
            
            # Update employee status if needed
            if leave_request.start_date <= today <= leave_request.end_date:
                employee = leave_request.employee
                employee.employment_status = 'ON_LEAVE'
                employee.save()
            
            messages.success(request, f'✅ Leave request for {leave_request.employee.get_full_name()} has been approved')
            
        elif action == 'reject':
            # Reject the leave request
            leave_request.status = 'Rejected'
            leave_request.save()
            messages.success(request, f'✅ Leave request for {leave_request.employee.get_full_name()} has been rejected')
        
        elif action == 'approve_cancellation':
            # Approve cancellation request
            if leave_request.status != 'Cancelled_Pending':
                messages.error(request, '❌ This leave request is not pending cancellation')
            else:
                # Use the model method to handle cancellation approval
                if leave_request.approve_cancellation(request.user):
                    messages.success(request, f'✅ Leave cancellation for {leave_request.employee.get_full_name()} has been approved')
                    
                    # Update employee status if they were on leave
                    if leave_request.employee.employment_status == 'ON_LEAVE':
                        today = timezone.now().date()
                        # Check if this was the only active leave
                        active_leaves = LeaveRequest.objects.filter(
                            employee=leave_request.employee,
                            status='Approved',
                            start_date__lte=today,
                            end_date__gte=today
                        ).exclude(id=leave_request.id)
                        
                        if not active_leaves.exists():
                            leave_request.employee.employment_status = 'PERMANENT'
                            leave_request.employee.save()
                else:
                    messages.error(request, '❌ Failed to approve leave cancellation')
        
        elif action == 'reject_cancellation':
            # Reject cancellation request
            if leave_request.status != 'Cancelled_Pending':
                messages.error(request, '❌ This leave request is not pending cancellation')
            else:
                # Set status to Cancellation_Rejected so employee can see it was rejected
                leave_request.status = 'Cancellation_Rejected'
                leave_request.save()
                
                # Send notification to employee
                subject = 'Leave Cancellation Request Rejected'
                message = f'Your cancellation request for leave from {leave_request.start_date} to {leave_request.end_date} has been rejected.'
                send_mail(
                    subject,
                    message,
                    settings.DEFAULT_FROM_EMAIL,
                    [leave_request.employee.email],
                    fail_silently=True,
                )
                
                messages.success(request, f'✅ Leave cancellation for {leave_request.employee.get_full_name()} has been rejected')
        
        elif action == 'approve_early_return':
            # Approve early return request
            if leave_request.status != 'Early_Return_Pending':
                messages.error(request, '❌ This leave request is not pending early return')
            else:
                # Use the model method to handle early return approval
                if leave_request.approve_early_return(request.user):
                    messages.success(request, f'✅ Early return for {leave_request.employee.get_full_name()} has been approved')
                    
                    # Update employee status if the return date is today or in the past
                    if leave_request.actual_return_date <= timezone.now().date():
                        leave_request.employee.employment_status = 'PERMANENT'
                        leave_request.employee.save()
                else:
                    messages.error(request, '❌ Failed to approve early return')
        
        elif action == 'reject_early_return':
            # Reject early return request
            if leave_request.status != 'Early_Return_Pending':
                messages.error(request, '❌ This leave request is not pending early return')
            else:
                # Set status to Early_Return_Rejected so employee can see it was rejected
                leave_request.status = 'Early_Return_Rejected'
                leave_request.actual_return_date = None  # Clear the early return date
                leave_request.save()
                
                # Send notification to employee
                subject = 'Early Return Request Rejected'
                message = f'Your request for early return from leave (originally scheduled from {leave_request.start_date} to {leave_request.end_date}) has been rejected.'
                send_mail(
                    subject,
                    message,
                    settings.DEFAULT_FROM_EMAIL,
                    [leave_request.employee.email],
                    fail_silently=True,
                )
                
                messages.success(request, f'✅ Early return for {leave_request.employee.get_full_name()} has been rejected')
            
        else:
            messages.error(request, '❌ Invalid action')
            
    except LeaveRequest.DoesNotExist:
        messages.error(request, '❌ Leave request not found')
    except Exception as e:
        messages.error(request, f'❌ Error: {str(e)}')
        
    return redirect('view_leave_requests')

@login_required
@hr_required
def view_attendance_records(request):
    """View all attendance records for HR to monitor"""
    try:
        # Get all attendance records, ordered by newest first
        attendance_records = Attendance.objects.all().order_by('-check_in')
        
        # Filter by date if requested
        date_filter = request.GET.get('date')
        if date_filter:
            try:
                filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
                # Filter by the date part of check_in
                attendance_records = attendance_records.filter(check_in__date=filter_date)
            except ValueError:
                messages.error(request, '❌ Invalid date format')
        
        # Filter by employee if requested
        employee_filter = request.GET.get('employee')
        if employee_filter:
            attendance_records = attendance_records.filter(employee__id=employee_filter)
        
        # Get all employees for the filter dropdown
        employees = CustomUser.objects.filter(is_employee=True).order_by('first_name')
        
        # Process each record to add additional information
        for record in attendance_records:
            # Add date for display
            record.attendance_date = record.check_in.date()
            
            # Calculate work hours if checked out
            if record.check_out:
                delta = record.check_out - record.check_in
                total_minutes = delta.total_seconds() / 60
                hours = int(total_minutes // 60)
                minutes = int(total_minutes % 60)
                record.work_hours = (hours, minutes)
                
                # Check if late (assuming 9:00 AM is start time)
                start_time = datetime.strptime('09:00:00', '%H:%M:%S').time()
                record.is_late = record.check_in.time() > start_time
            else:
                record.work_hours = (0, 0)
                record.is_late = False
        
        # Prepare context for template
        context = {
            'attendance_records': attendance_records,
            'employees': employees,
            'date_filter': date_filter or '',
            'employee_filter': employee_filter or '',
            'title': 'Attendance Records',
        }
        
        return render(request, 'employee/attendance_records.html', context)
    except Exception as e:
        # Handle any errors gracefully
        messages.error(request, f'❌ Error loading attendance records: {str(e)}')
        return redirect('hr_dashboard')

@login_required
@hr_required
def assign_department(request, employee_id):
    """HR view to assign department and job title to employee"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'})
        
    try:
        employee = CustomUser.objects.get(id=employee_id)
        department_id = request.POST.get('department')
        job_title = request.POST.get('job_title')
        
        # For debugging
        print(f"POST data: {request.POST}")
        print(f"Department ID: {department_id}, Job Title: {job_title}")
        
        if not department_id:
            return JsonResponse({'success': False, 'error': 'Department is required'})
            
        if not job_title:
            return JsonResponse({'success': False, 'error': 'Job title is required'})
        
        try:
            department = Department.objects.get(id=department_id)
        except Department.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Invalid department'})
        
        # Update employee
        employee.department = department
        employee.job_title = job_title
        employee.save()
        
        return JsonResponse({
            'success': True,
            'message': f'Successfully updated {employee.get_full_name()}\'s department and role'
        })
        
    except CustomUser.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Employee not found'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

    # Get all departments for dropdown
    departments = Department.objects.all()
    
    context = {
        'employee': employee,
        'departments': departments,
        'current_department': employee.department,
        'current_role': employee.role
    }
    
    return render(request, 'employee/hr/assign_department.html', context)

@login_required
@hr_required
def change_employee_status(request, employee_id):
    """HR function to change employee's active status"""
    employee = get_object_or_404(CustomUser, id=employee_id, is_employee=True)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        reason = request.POST.get('reason', '')
        
        if action == 'activate':
            employee.is_active = True
            status_message = 'activated'
        elif action == 'deactivate':
            employee.is_active = False
            status_message = 'deactivated'
        else:
            messages.error(request, '❌ Invalid action')
            return redirect('view_employee_details', employee_id=employee_id)
        
        try:
            employee.save()
            
            # Log the status change
            StatusChangeLog.objects.create(
                employee=employee,
                changed_by=request.user,
                old_status=not employee.is_active,
                new_status=employee.is_active,
                reason=reason
            )
            
            messages.success(request, f'✅ Successfully {status_message} {employee.get_full_name()}')
        except Exception as e:
            messages.error(request, f'❌ Error changing status: {str(e)}')
        
        return redirect('view_employee_details', employee_id=employee_id)
    
    context = {
        'employee': employee
    }
    
    return render(request, 'employee/hr/change_status.html', context)

@login_required
@hr_required
def toggle_employee_status(request, employee_id):
    """Quick toggle for employee's active status"""
    employee = get_object_or_404(CustomUser, id=employee_id, is_employee=True)
    
    try:
        employee.is_active = not employee.is_active
        employee.save()
        
        # Log the status change
        StatusChangeLog.objects.create(
            employee=employee,
            changed_by=request.user,
            old_status=not employee.is_active,
            new_status=employee.is_active,
            reason='Quick toggle from employee list'
        )
        
        status = 'activated' if employee.is_active else 'deactivated'
        messages.success(request, f'✅ Successfully {status} {employee.get_full_name()}')
    except Exception as e:
        messages.error(request, f'❌ Error toggling status: {str(e)}')
    
    return redirect('view_employee_list')

@login_required
@hr_required
def add_employee(request):
    """HR function to add a new employee"""
    if request.method == 'POST':
        # Get form data
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        department_id = request.POST.get('department')
        role = request.POST.get('role')
        
        try:
            # Create user with random password
            password = CustomUser.objects.make_random_password()
            user = CustomUser.objects.create_user(
                username=email,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
                is_employee=True
            )
            
            # Assign department if provided
            if department_id:
                department = Department.objects.get(id=department_id)
                user.department = department
                user.role = role
                user.save()
            
            # Send welcome email with password
            subject = 'Welcome to Our Company!'
            message = f"""
            Hello {user.get_full_name()},

            Welcome to our company! Your account has been created with the following credentials:

            Email: {email}
            Password: {password}

            Please change your password after your first login.

            Best regards,
            HR Team
            """
            
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            
            messages.success(request, f'✅ Successfully added employee {user.get_full_name()}')
            return redirect('view_employee_details', employee_id=user.id)
            
        except Exception as e:
            messages.error(request, f'❌ Error adding employee: {str(e)}')
    
    # Get all departments for dropdown
    departments = Department.objects.all()
    
    context = {
        'departments': departments
    }
    
    return render(request, 'employee/hr/add_employee.html', context)

@login_required
@hr_required
def remove_employee(request, employee_id):
    """HR function to remove an employee"""
    employee = get_object_or_404(CustomUser, id=employee_id, is_employee=True)
    
    if request.method == 'POST':
        reason = request.POST.get('reason', '')
        
        try:
            # Archive employee data or perform soft delete
            employee.is_active = False
            employee.save()
            
            # Log the removal
            StatusChangeLog.objects.create(
                employee=employee,
                changed_by=request.user,
                old_status=True,
                new_status=False,
                reason=f'Employee removed. Reason: {reason}'
            )
            
            messages.success(request, f'✅ Successfully removed employee {employee.get_full_name()}')
            return redirect('view_employee_list')
            
        except Exception as e:
            messages.error(request, f'❌ Error removing employee: {str(e)}')
    
    context = {
        'employee': employee
    }
    
    return render(request, 'employee/hr/remove_employee.html', context)

@login_required
def contact_hr(request):
    """Employee function to contact HR with message history"""
    user = request.user
    
    if request.method == 'POST':
        subject = request.POST.get('subject')
        message = request.POST.get('message')
        
        try:
            # Validate subject field
            if not subject or len(subject.strip()) < 5:
                messages.error(request, '❌ Subject must be at least 5 characters long')
                return redirect('contact_hr')
            
            if len(subject) > 100:
                messages.error(request, '❌ Subject cannot exceed 100 characters')
                return redirect('contact_hr')
            
            # Validate message field
            if not message or len(message.strip()) < 10:
                messages.error(request, '❌ Message must be at least 10 characters long')
                return redirect('contact_hr')
            
            if len(message) > 500:
                messages.error(request, '❌ Message cannot exceed 500 characters')
                return redirect('contact_hr')
            
            # Get HR email addresses
            hr_emails = CustomUser.objects.filter(is_hr=True, is_active=True).values_list('email', flat=True)
            
            if not hr_emails:
                messages.error(request, '❌ No active HR personnel found')
                return redirect('contact_hr')
            
            # Send email to HR
            send_mail(
                subject=f'Employee Contact: {subject}',
                message=f"From: {user.get_full_name()} ({user.email})\n\n{message}",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=list(hr_emails),
                fail_silently=False,
            )
            
            # Store the message in the database
            ContactMessage.objects.create(
                employee=user,
                subject=subject,
                message=message,
                status='SENT'
            )
            
            messages.success(request, '✅ Message sent to HR successfully')
            
            # If user is inactive, redirect to contact_hr page instead of dashboard
            if not user.is_active:
                return redirect('contact_hr')
            return redirect('employee_dashboard')
            
        except Exception as e:
            messages.error(request, f'❌ Error sending message: {str(e)}')
    
    # Get message history for this employee
    message_history = ContactMessage.objects.filter(employee=user).order_by('-created_at')
    
    context = {
        'message_history': message_history
    }
    
    return render(request, 'employee/contact_hr.html', context)

@login_required
def view_message(request, message_id):
    """View a specific contact message"""
    user = request.user
    
    try:
        # Get the message and ensure it belongs to the current user
        message = ContactMessage.objects.get(id=message_id, employee=user)
        
        # Mark the message as read if it's in SENT status
        if message.status == 'SENT':
            message.status = 'READ'
            message.save()
        
        context = {
            'message': message
        }
        
        return render(request, 'employee/view_message.html', context)
    
    except ContactMessage.DoesNotExist:
        messages.error(request, '❌ Message not found or you do not have permission to view it')
        return redirect('contact_hr')

@login_required
@hr_required
def hr_logout(request):
    """HR logout view with secure cache control to prevent back button access"""
    # Perform logout
    logout(request)
    
    # Create response with redirect
    response = redirect('hr_login')
    
    # Add strong cache control headers to prevent browser caching
    response['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
    response['Pragma'] = 'no-cache'
    response['Expires'] = '0'
    
    # Clear session cookies
    response.delete_cookie('sessionid')
    
    # Add success message
    messages.success(request, '✅ Successfully logged out from HR portal')
    
    return response

def hr_password_reset(request):
    """HR password reset request view"""
    if request.method == 'POST':
        email = request.POST.get('email')
        
        try:
            user = CustomUser.objects.get(email=email, is_hr=True)
            
            # Generate OTP
            otp = ''.join(random.choices('0123456789', k=6))
            expires_at = timezone.now() + timezone.timedelta(minutes=10)
            
            # Save OTP record
            OTPRecord.objects.create(
                email=email,
                otp=otp,
                expires_at=expires_at
            )
            
            # Send OTP email
            subject = 'HR Password Reset OTP'
            message = f"""
            Hello {user.get_full_name()},

            Your OTP for password reset is: {otp}

            This OTP will expire in 10 minutes.

            Best regards,
            HR Team
            """
            
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            
            messages.success(request, '✅ OTP sent to your email')
            return redirect('hr_password_reset_verify')
            
        except CustomUser.DoesNotExist:
            messages.error(request, '❌ No HR account found with this email')
        except Exception as e:
            messages.error(request, f'❌ Error sending OTP: {str(e)}')
    
    return render(request, 'employee/hr/password_reset.html')

def hr_password_reset_verify(request):
    """HR password reset OTP verification view"""
    if request.method == 'POST':
        email = request.POST.get('email')
        otp = request.POST.get('otp')
        new_password = request.POST.get('new_password')
        
        try:
            # Verify OTP
            otp_record = OTPRecord.objects.filter(
                email=email,
                otp=otp,
                is_used=False,
                expires_at__gt=timezone.now()
            ).first()
            
            if not otp_record:
                messages.error(request, '❌ Invalid or expired OTP')
                return redirect('hr_password_reset_verify')
            
            # Update password
            user = CustomUser.objects.get(email=email, is_hr=True)
            user.set_password(new_password)
            user.save()
            
            # Mark OTP as used
            otp_record.is_used = True
            otp_record.save()
            
            messages.success(request, '✅ Password reset successful')
            return redirect('hr_login')
            
        except CustomUser.DoesNotExist:
            messages.error(request, '❌ No HR account found with this email')
        except Exception as e:
            messages.error(request, f'❌ Error resetting password: {str(e)}')
    
    return render(request, 'employee/hr/password_reset_verify.html')

def hr_password_reset_done(request):
    """HR password reset done view"""
    return render(request, 'employee/hr/password_reset_done.html')

@login_required
@hr_required
def hr_password_reset_complete(request):
    """HR password reset complete view"""
    return render(request, 'employee/hr/password_reset_complete.html')

@login_required
def update_profile_picture(request):
    """Update user's profile picture"""
    if request.method == 'POST' and request.FILES.get('profile_picture'):
        try:
            profile_picture = request.FILES['profile_picture']
            request.user.profile_picture = profile_picture
            request.user.save()
            messages.success(request, '✅ Profile picture updated successfully')
        except Exception as e:
            messages.error(request, f'❌ Error updating profile picture: {str(e)}')
    
    return redirect('profile')

@login_required
def view_attendance(request):
    """View attendance records with filters"""
    # Get filter parameters
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    
    # Start with user's attendance records
    attendance_records = Attendance.objects.filter(employee=request.user)
    
    # Apply date filters if provided
    if start_date:
        attendance_records = attendance_records.filter(check_in__date__gte=start_date)
    if end_date:
        attendance_records = attendance_records.filter(check_in__date__lte=end_date)
    
    # Order by check-in time, newest first
    attendance_records = attendance_records.order_by('-check_in')
    
    context = {
        'attendance_records': attendance_records,
        'start_date': start_date,
        'end_date': end_date
    }
    
    return render(request, 'employee/view_attendance.html', context)

@login_required
def upload_profile_picture(request):
    """Upload profile picture"""
    if request.method == 'POST' and request.FILES.get('profile_picture'):
        try:
            profile_picture = request.FILES['profile_picture']
            
            # Validate file type and size
            if not profile_picture.content_type.startswith('image/'):
                return JsonResponse({
                    'success': False,
                    'message': 'Please upload an image file'
                })
            
            if profile_picture.size > 5 * 1024 * 1024:  # 5MB limit
                return JsonResponse({
                    'success': False,
                    'message': 'File size should be less than 5MB'
                })
            
            request.user.profile_picture = profile_picture
            request.user.save()
            
            return JsonResponse({
                'success': True,
                'message': 'Profile picture uploaded successfully',
                'image_url': request.user.profile_picture.url
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Error uploading profile picture: {str(e)}'
            })
    
    return JsonResponse({
        'success': False,
        'message': 'No file was uploaded'
    })

def employee_password_reset(request):
    """Employee password reset request view"""
    if request.method == 'POST':
        email = request.POST.get('email')
        
        try:
            user = CustomUser.objects.get(email=email, is_employee=True)
            
            # Generate OTP
            otp = ''.join(random.choices('0123456789', k=6))
            expires_at = timezone.now() + timezone.timedelta(minutes=10)
            
            # Save OTP record
            OTPRecord.objects.create(
                email=email,
                otp=otp,
                expires_at=expires_at
            )
            
            # Send OTP email
            subject = 'Password Reset OTP'
            message = f"""
            Hello {user.get_full_name()},

            Your OTP for password reset is: {otp}

            This OTP will expire in 10 minutes.

            Best regards,
            HR Team
            """
            
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            
            messages.success(request, '✅ OTP sent to your email')
            return redirect('employee_password_reset_verify')
            
        except CustomUser.DoesNotExist:
            messages.error(request, '❌ No employee account found with this email')
        except Exception as e:
            messages.error(request, f'❌ Error sending OTP: {str(e)}')
    
    return render(request, 'employee/password_reset.html')

def employee_password_reset_verify(request):
    """Employee password reset OTP verification view"""
    if request.method == 'POST':
        email = request.POST.get('email')
        otp = request.POST.get('otp')
        new_password = request.POST.get('new_password')
        
        try:
            # Verify OTP
            otp_record = OTPRecord.objects.filter(
                email=email,
                otp=otp,
                is_used=False,
                expires_at__gt=timezone.now()
            ).first()
            
            if not otp_record:
                messages.error(request, '❌ Invalid or expired OTP')
                return redirect('employee_password_reset_verify')
            
            # Update password
            user = CustomUser.objects.get(email=email, is_employee=True)
            user.set_password(new_password)
            user.save()
            
            # Mark OTP as used
            otp_record.is_used = True
            otp_record.save()
            
            messages.success(request, '✅ Password reset successful')
            return redirect('employee_login')
            
        except CustomUser.DoesNotExist:
            messages.error(request, '❌ No employee account found with this email')
        except Exception as e:
            messages.error(request, f'❌ Error resetting password: {str(e)}')
    
    return render(request, 'employee/password_reset_verify.html')

@login_required
@hr_required
def reset_employee_restriction(request, employee_id):
    """Reset employee's restriction status"""
    employee = get_object_or_404(CustomUser, id=employee_id, is_employee=True)
    
    try:
        employee.is_restricted = False
        employee.missed_checkouts = 0
        employee.save()
        
        messages.success(request, f'✅ Successfully reset restrictions for {employee.get_full_name()}')
    except Exception as e:
        messages.error(request, f'❌ Error resetting restrictions: {str(e)}')
    
    return redirect('view_employee_details', employee_id=employee_id)

@login_required
@hr_required
def reset_all_missed_checkouts(request):
    """Reset missed checkouts for all employees"""
    try:
        CustomUser.objects.filter(is_employee=True).update(
            missed_checkouts=0,
            is_restricted=False
        )
        messages.success(request, '✅ Successfully reset missed checkouts for all employees')
    except Exception as e:
        messages.error(request, f'❌ Error resetting missed checkouts: {str(e)}')
    
    return redirect('hr_dashboard')

@login_required
@hr_required
def upload_hr_profile_picture(request):
    """Upload HR profile picture"""
    if request.method == 'POST':
        try:
            profile_picture = request.FILES['profile_picture']
            
            # Validate file type and size
            if not profile_picture.content_type.startswith('image/'):
                return JsonResponse({
                    'success': False,
                    'error': 'Please upload an image file'
                })
            
            if profile_picture.size > 5 * 1024 * 1024:  # 5MB limit
                return JsonResponse({
                    'success': False,
                    'error': 'File size should be less than 5MB'
                })
            
            request.user.profile_picture = profile_picture
            request.user.save()
            
            # Return success response with the new image URL
            return JsonResponse({
                'success': True,
                'image_url': request.user.profile_picture.url
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'Error uploading profile picture: {str(e)}'
            })
    
    return JsonResponse({
        'success': False,
        'error': 'Invalid request method'
    })

@login_required
@hr_required
def hr_profile(request):
    """HR profile view"""
    context = {
        'user': request.user
    }
    
    return render(request, 'employee/hr/profile.html', context)

@login_required
@hr_required
@login_required
@hr_required
def reset_employee_restriction(request, employee_id):
    """Reset check-in/checkout restrictions for a specific employee"""
    try:
        employee = get_object_or_404(CustomUser, id=employee_id, is_employee=True)
        employee.reset_restriction()
        messages.success(request, f'✅ Successfully reset check-in/checkout restrictions for {employee.get_full_name()}')
    except Exception as e:
        messages.error(request, f'❌ Error resetting restrictions: {str(e)}')
    
    # Return to the employee details page
    return redirect('view_employee_details', employee_id=employee_id)

@login_required
@hr_required
def reset_all_missed_checkouts(request):
    """Reset missed checkouts for all employees"""
    try:
        employees = CustomUser.objects.filter(is_employee=True, missed_checkouts__gt=0)
        count = employees.count()
        
        # Update all employees with missed checkouts
        CustomUser.objects.filter(is_employee=True).update(
            missed_checkouts=0
        )
        
        if count > 0:
            messages.success(request, f'✅ Successfully reset missed checkouts for {count} employees')
        else:
            messages.info(request, 'ℹ️ No employees with missed checkouts found')
    except Exception as e:
        messages.error(request, f'❌ Error resetting missed checkouts: {str(e)}')
    
    return redirect('hr_dashboard')

@login_required
@hr_required
def reset_all_restrictions(request):
    """Reset check-in/checkout restrictions for all employees"""
    try:
        employees = CustomUser.objects.filter(is_employee=True, is_restricted=True)
        count = employees.count()
        
        # Update all restricted employees
        CustomUser.objects.filter(is_employee=True, is_restricted=True).update(
            is_restricted=False,
            missed_checkouts=0
        )
        
        if count > 0:
            messages.success(request, f'✅ Successfully reset check-in/checkout restrictions for {count} employees')
        else:
            messages.info(request, 'ℹ️ No employees with restrictions found')
    except Exception as e:
        messages.error(request, f'❌ Error resetting restrictions: {str(e)}')
    
    return redirect('hr_dashboard')

@login_required
@hr_required
def manage_restrictions(request):
    """View to manage employee restrictions with selection capability"""
    # Get all employees
    all_employees = CustomUser.objects.filter(is_employee=True).order_by('-missed_checkouts')
    
    # Get employees with restrictions
    restricted_employees = CustomUser.objects.filter(
        is_employee=True,
        is_restricted=True
    ).order_by('-missed_checkouts')
    
    # Get employees with missed checkouts but not restricted
    employees_with_missed_checkouts = CustomUser.objects.filter(
        is_employee=True,
        is_restricted=False, 
        missed_checkouts__gt=0
    ).order_by('-missed_checkouts')
    
    # Get all employees with their check-in counts for today
    today = timezone.now().date()
    employees_with_checkins = []
    employees_at_limit = []
    
    for employee in all_employees:
        # Get all attendance records for today for this employee
        today_records = Attendance.objects.filter(
            employee=employee,
            check_in__date=today
        )
        
        # Count check-ins
        check_ins_count = today_records.count()
        
        # Check if employee is currently checked in
        currently_checked_in = today_records.filter(check_out__isnull=True).exists()
        
        # Calculate remaining check-ins
        check_ins_remaining = max(0, 2 - check_ins_count)
        
        # Create employee data dictionary
        employee_data = {
            'employee': employee,
            'check_ins_count': check_ins_count,
            'check_ins_remaining': check_ins_remaining,
            'currently_checked_in': currently_checked_in
        }
        
        # Include all employees with their check-in data
        employees_with_checkins.append(employee_data)
        
        # Add to limit-reached list if they've used all their check-ins
        if check_ins_count >= 2:
            employees_at_limit.append(employee_data)
    
    # For debugging - check if any employee has missed checkouts or check-ins
    has_any_missed_checkouts = CustomUser.objects.filter(missed_checkouts__gt=0).exists()
    has_any_checkins = len(employees_with_checkins) > 0
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'reset_selected':
            # Get list of selected employee IDs
            selected_employees = request.POST.getlist('selected_employees')
            
            if not selected_employees:
                messages.warning(request, '⚠️ No employees selected')
                return redirect('manage_restrictions')
            
            try:
                # Reset restrictions for selected employees
                reset_count = CustomUser.objects.filter(id__in=selected_employees).update(
                    is_restricted=False,
                    missed_checkouts=0
                )
                
                messages.success(request, f'✅ Successfully reset restrictions for {reset_count} employees')
                return redirect('manage_restrictions')
            except Exception as e:
                messages.error(request, f'❌ Error resetting restrictions: {str(e)}')
        
        elif action == 'reset_checkins':
            # Reset check-ins for selected employees
            selected_employees = request.POST.getlist('selected_employees')
            
            if not selected_employees:
                messages.warning(request, '⚠️ No employees selected')
                return redirect('manage_restrictions')
            
            try:
                reset_count = 0
                for employee_id in selected_employees:
                    # Delete today's attendance records for the employee
                    deleted_count = Attendance.objects.filter(
                        employee_id=employee_id,
                        check_in__date=today
                    ).delete()[0]
                    
                    if deleted_count > 0:
                        reset_count += 1
                
                messages.success(request, f'✅ Successfully reset check-ins for {reset_count} employees')
                return redirect('manage_restrictions')
            except Exception as e:
                messages.error(request, f'❌ Error resetting check-ins: {str(e)}')
        
        elif action == 'set_test_data':
            # Set test data for demonstration
            try:
                # Get a few random employees
                test_employees = CustomUser.objects.filter(is_employee=True)[:3]
                
                # Set different missed checkout values
                for i, employee in enumerate(test_employees):
                    employee.missed_checkouts = i + 1
                    if i == 2:  # Make the third employee restricted
                        employee.is_restricted = True
                    employee.save()
                    
                    # Create a check-in record for today
                    if not Attendance.objects.filter(employee=employee, check_in__date=today).exists():
                        Attendance.objects.create(
                            employee=employee,
                            check_in=timezone.now() - timedelta(hours=i+1)
                        )
                
                messages.success(request, '✅ Test data created successfully')
                return redirect('manage_restrictions')
            except Exception as e:
                messages.error(request, f'❌ Error creating test data: {str(e)}')
    
    context = {
        # 'all_employees' removed as the section has been removed from the template
        'restricted_employees': restricted_employees,
        'employees_with_missed_checkouts': employees_with_missed_checkouts,
        'employees_with_checkins': employees_with_checkins,
        'employees_at_limit': employees_at_limit,
        'has_any_missed_checkouts': has_any_missed_checkouts,
        'has_any_checkins': has_any_checkins,
        'has_any_limit_reached': len(employees_at_limit) > 0,
        'today': today,
    }
    
    return render(request, 'employee/hr/manage_restrictions.html', context)

@login_required
@hr_required
def edit_hr_profile(request):
    """Edit HR profile"""
    if request.method == 'POST':
        # Get form data
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        phone_number = request.POST.get('phone_number')
        address = request.POST.get('address')
        city = request.POST.get('city')
        state = request.POST.get('state')
        country = request.POST.get('country')
        zip_code = request.POST.get('zip_code')
        department_id = request.POST.get('department')
        job_title = request.POST.get('job_title')
        
        try:
            # Update user profile
            user = request.user
            user.first_name = first_name
            user.last_name = last_name
            user.phone_number = phone_number
            user.address = address
            user.city = city
            user.state = state
            user.country = country
            user.zip_code = zip_code
            
            # Update department and job title
            if department_id:
                department = Department.objects.get(id=department_id)
                user.department = department
            
            if job_title:
                user.job_title = job_title
                
            user.save()
            
            messages.success(request, '✅ Profile updated successfully')
            return redirect('hr_profile')
            
        except Exception as e:
            messages.error(request, f'❌ Error updating profile: {str(e)}')
    
    # Get all departments for dropdown
    departments = Department.objects.all().order_by('name')
    
    # Get all unique job roles from departments
    all_roles = []
    for dept in departments:
        if dept.roles:
            all_roles.extend(dept.roles)
    unique_roles = sorted(set(all_roles))
    
    context = {
        'user': request.user,
        'departments': departments,
        'job_roles': unique_roles
    }
    
    return render(request, 'employee/hr/edit_profile.html', context)
