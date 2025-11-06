from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html
from .models import CustomUser, Department, LeaveType, EmployeeLeave, LeaveRequest, Attendance, Holiday
from django.urls import reverse

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'full_name', 'email', 'user_type', 'department', 'missed_checkouts_display', 'restriction_status', 'hr_actions')
    list_filter = ('is_hr', 'is_employee', 'is_staff', 'is_active', 'department', 'employment_status')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'employee_id')
    
    def full_name(self, obj):
        return obj.get_full_name()
    
    def user_type(self, obj):
        if obj.is_hr:
            return 'HR'
        elif obj.is_employee:
            return 'Employee'
        return 'Admin'
    
    def missed_checkouts_display(self, obj):
        if not obj.is_employee:
            return '-'
        if obj.missed_checkouts > 0:
            return format_html('<span style="color: {};">{}', 
                               'red' if obj.missed_checkouts >= 3 else 'orange',
                               obj.missed_checkouts)
        return '0'
    
    def restriction_status(self, obj):
        if not obj.is_employee:
            return '-'
        if obj.is_restricted:
            return format_html('<span style="color: red;">Restricted</span>')
        return format_html('<span style="color: green;">Active</span>')
    
    def hr_actions(self, obj):
        if obj.is_superuser:
            return '-'  # Don't show actions for superusers
        
        if obj.is_hr:
            button_class = 'button default'
            action = 'remove-hr'
            label = 'Remove HR'
            color = 'red'
        else:
            button_class = 'button default'
            action = 'make-hr'
            label = 'Make HR'
            color = 'green'
        
        url = reverse('admin:toggle-hr-status', args=[obj.pk])
        return format_html(
            '<a class="{}" href="{}" style="background-color: {}; color: white; padding: 5px 10px; '
            'border-radius: 4px; text-decoration: none;">{}</a>',
            button_class, url, color, label
        )
    
    hr_actions.short_description = 'HR Actions'
    hr_actions.allow_tags = True
    
    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path(
                '<path:object_id>/toggle-hr-status/',
                self.admin_site.admin_view(self.toggle_hr_status),
                name='toggle-hr-status',
            ),
        ]
        return custom_urls + urls
    
    def toggle_hr_status(self, request, object_id):
        from django.contrib import messages
        from django.http import HttpResponseRedirect
        from django.urls import reverse
        
        user = self.get_object(request, object_id)
        if user is None:
            messages.error(request, 'User not found.')
            return HttpResponseRedirect(reverse('admin:employee_customuser_changelist'))
        
        if user.is_superuser:
            messages.error(request, 'Cannot modify superuser HR status.')
            return HttpResponseRedirect(reverse('admin:employee_customuser_changelist'))
        
        # Toggle HR status
        was_hr = user.is_hr
        user.is_hr = not was_hr
        
        # If making HR, ensure they are staff
        if user.is_hr:
            user.is_staff = True
        
        user.save()
        
        action = 'removed from' if was_hr else 'added to'
        messages.success(request, f'{user.get_full_name()} has been {action} HR role successfully.')
        
        return HttpResponseRedirect(reverse('admin:employee_customuser_changelist'))
    
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal info', {
            'fields': (
                'first_name', 'last_name', 'email', 'phone_number', 'dob',
                'gender', 'profile_picture'
            )
        }),
        ('Address', {
            'fields': (
                'address', 'city', 'state', 'country', 'zip_code'
            )
        }),
        ('Roles & Permissions', {
            'fields': (
                'is_active', 'is_staff', 'is_hr', 'is_employee', 'is_superuser',
                'groups', 'user_permissions'
            )
        }),
        ('Employment Details', {
            'fields': (
                'employee_id', 'department', 'job_title',
                'employment_status'
            )
        }),
        ('Emergency Contact', {
            'fields': (
                'emergency_contact_name', 'emergency_contact_phone',
                'emergency_contact_relationship'
            )
        }),
        ('Status', {
            'fields': (
                'missed_checkouts', 'is_restricted'
            )
        }),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2', 'is_hr', 'is_employee'),
        }),
    )
    
    readonly_fields = ('missed_checkouts', 'is_restricted')
    
    missed_checkouts_display.short_description = 'Missed Checkouts'
    restriction_status.short_description = 'Status'
    user_type.short_description = 'Type'

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'role_count')
    search_fields = ('name',)
    
    def role_count(self, obj):
        return len(obj.roles)
    
    role_count.short_description = 'Number of Roles'

@admin.register(LeaveType)
class LeaveTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'default_days')
    search_fields = ('name',)

@admin.register(EmployeeLeave)
class EmployeeLeaveAdmin(admin.ModelAdmin):
    list_display = ('employee', 'leave_type', 'year', 'total_days', 'used_days', 'remaining_days')
    list_filter = ('year', 'leave_type')
    search_fields = ('employee__first_name', 'employee__last_name', 'leave_type__name')

@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ('employee', 'leave_type', 'start_date', 'end_date', 'status', 'days_requested', 'days_taken')
    list_filter = ('status', 'leave_type', 'start_date')
    search_fields = ('employee__first_name', 'employee__last_name', 'leave_type__name')
    raw_id_fields = ('employee', 'cancellation_approved_by', 'early_return_approved_by')

@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('employee', 'check_in_date', 'check_in_time', 'check_out_time', 'duration', 'auto_checkout')
    list_filter = ('auto_checkout', 'check_in', 'employee__department')
    search_fields = ('employee__first_name', 'employee__last_name', 'employee__employee_id')
    date_hierarchy = 'check_in'
    
    def check_in_date(self, obj):
        return obj.check_in.date()
    
    def check_in_time(self, obj):
        return obj.check_in.time()
    
    def check_out_time(self, obj):
        return obj.check_out.time() if obj.check_out else '-'
    
    def duration(self, obj):
        if not obj.check_out:
            return 'In Progress'
        delta = obj.check_out - obj.check_in
        hours = delta.seconds // 3600
        minutes = (delta.seconds % 3600) // 60
        return f'{hours}h {minutes}m'
    
    check_in_date.short_description = 'Date'
    check_in_time.short_description = 'Check In'
    check_out_time.short_description = 'Check Out'

@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ('name', 'date', 'description')
    list_filter = ('date',)
    search_fields = ('name', 'description')

# Customize admin site header and title
admin.site.site_header = 'EMS Administration'
admin.site.site_title = 'EMS Admin Portal'
admin.site.index_title = 'Welcome to EMS Administration Portal'
