from django.urls import path, include
from django.contrib.admin.views.decorators import staff_member_required
from . import views
from django.contrib.auth import views as auth_views
from django.urls import reverse_lazy

urlpatterns = [
    path('', views.home, name='home'),  # ✅ Home Page
    path('employee_register/', views.employee_register, name='employee_register'),  # ✅ Employee Registration
    path('employee_login/', views.employee_login, name='employee_login'),  # ✅ Employee Login
    path('forgot_password/', views.employee_forgot_password, name='forgot_password'),  # ✅ Forgot Password
    path('hr_login/', views.hr_login, name='hr_login'), 
    path('logout/', views.logout_view, name='logout'),  # ✅ Logout
    path('about/', views.about, name='about'),
    path('dashboard/', views.employee_dashboard, name='employee_dashboard'),
    path('profile/', views.profile, name='profile'),
    path('edit_profile/', views.edit_profile, name='edit_profile'),
    path('leave_management/', views.leave_management, name='leave_management'),
    path('payslip/', views.payslip, name='payslip'),  # ✅ Payslip View

    path('check_in_out/', views.check_in_out, name='check_in_out'),  # ✅ Check-In / Check-Out
    path('attendance_history/', views.attendance_history, name='attendance_history'), # ✅ Show History  
    
    # HR Dashboard and Management URLs
    path('hr_dashboard/', views.hr_dashboard, name='hr_dashboard'),
    path('hr/attendance/', views.view_attendance_records, name='view_attendance_records'),
    
    # Leave Management URLs
    path('leave_requests/', views.view_leave_requests, name='view_leave_requests'),
    path('manage_leave/<int:leave_id>/<str:action>/', views.manage_leave, name='manage_leave'),

    # Employee Management URLs
    path('employees/', views.view_employee_list, name='view_employee_list'),
    path('employees/<int:employee_id>/', views.view_employee_details, name='view_employee_details'),
    path('employees/<int:employee_id>/assign-department/', views.assign_department, name='assign_department'),
    path('employees/<int:employee_id>/change-status/', views.change_employee_status, name='change_employee_status'),
    path('employees/<int:employee_id>/update-status/', views.update_employee_status_simple, name='update_employee_status_simple'),
    path('employees/toggle-status/<int:employee_id>/', views.toggle_employee_status, name='toggle_employee_status'),
    path('add_employee/', views.add_employee, name='add_employee'),
    path('remove_employee/<int:employee_id>/', views.remove_employee, name='remove_employee'),
    path('contact_hr/', views.contact_hr, name='contact_hr'),
    path('message/<int:message_id>/', views.view_message, name='view_message'),

    # HR Authentication URLs
    path('hr_logout/', views.hr_logout, name='hr_logout'),
    
    # API Endpoints
    path('api/search-employees/', views.search_employees, name='search_employees'),

    # Email Verification URLs
    path('verify-email/<str:uidb64>/<str:token>/', views.verify_email, name='verify_email'),

    # HR Password Reset URLs
    path('hr/password-reset/', views.hr_password_reset, name='hr_password_reset'),
    path('hr/password-reset/verify/', views.hr_password_reset_verify, name='hr_password_reset_verify'),
    path('hr/password-reset/done/', views.hr_password_reset_done, name='hr_password_reset_done'),
    path('hr/password-reset/complete/', views.hr_password_reset_complete, name='hr_password_reset_complete'),

    path('update-profile-picture/', views.update_profile_picture, name='update_profile_picture'),
    path('view_attendance/', views.view_attendance, name='view_attendance'),
    path('upload-profile-picture/', views.upload_profile_picture, name='upload_profile_picture'),

    # Employee Password Reset URLs
    path('password-reset/', views.employee_password_reset, name='employee_password_reset'),
    path('password-reset/verify/', views.employee_password_reset_verify, name='employee_password_reset_verify'),

    # ✅ HR Dashboard & Related Views
    path('hr/reset-restriction/<int:employee_id>/', views.reset_employee_restriction, name='reset_employee_restriction'),
    path('hr/reset-all-missed-checkouts/', views.reset_all_missed_checkouts, name='reset_all_missed_checkouts'),
    path('hr/reset-all-restrictions/', views.reset_all_restrictions, name='reset_all_restrictions'),
    path('hr/manage-restrictions/', views.manage_restrictions, name='manage_restrictions'),
    
    # ✅ Admin URLs for custom actions
    path('admin/reset-employee-restriction/<int:employee_id>/', staff_member_required(views.reset_employee_restriction), name='admin_reset_employee_restriction'),

    # ✅ Upload Profile Pictures
    path('upload_profile_picture/', views.upload_profile_picture, name='upload_profile_picture'),
    path('upload_hr_profile_picture/', views.upload_hr_profile_picture, name='upload_hr_profile_picture'),
    
    # HR Profile Management
    path('hr_profile/', views.hr_profile, name='hr_profile'),
    path('edit_hr_profile/', views.edit_hr_profile, name='edit_hr_profile'),
]