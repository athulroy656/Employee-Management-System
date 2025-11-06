from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

class CustomUser(AbstractUser):
    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other'),
    ]
    
    STATUS_CHOICES = [
        ('PROBATION', 'On Probation'),
        ('PERMANENT', 'Permanent'),
        ('ON_LEAVE', 'On Leave'),
    ]

    # User type fields
    is_hr = models.BooleanField(default=False)
    is_employee = models.BooleanField(default=False)
    
    # Common fields for both HR and Employee
    employee_id = models.CharField(max_length=10, unique=True, null=True, blank=True)
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    dob = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=50, blank=True, null=True)
    state = models.CharField(max_length=50, blank=True, null=True)
    country = models.CharField(max_length=50, blank=True, null=True)
    zip_code = models.CharField(max_length=10, blank=True, null=True)
    profile_picture = models.ImageField(upload_to='user_profiles/', null=True, blank=True)
    
    # Employee specific fields
    department = models.ForeignKey('Department', on_delete=models.SET_NULL, null=True, blank=True)
    job_title = models.CharField(max_length=50, default='Not Assigned')
    employment_status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PERMANENT')
    emergency_contact_name = models.CharField(max_length=100, blank=True, null=True)
    emergency_contact_phone = models.CharField(max_length=15, blank=True, null=True)
    emergency_contact_relationship = models.CharField(max_length=50, blank=True, null=True)
    missed_checkouts = models.IntegerField(default=0)
    is_restricted = models.BooleanField(default=False)

    class Meta:
        db_table = 'custom_user'
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self):
        return self.get_full_name() or self.username

    def increment_missed_checkout(self):
        if self.is_employee:
            self.missed_checkouts += 1
            if self.missed_checkouts >= 3:
                self.is_restricted = True
            self.save()

    def reset_restriction(self):
        if self.is_employee:
            self.is_restricted = False
            self.missed_checkouts = 0
            self.save()

class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    roles = models.JSONField(default=list, help_text='List of roles in this department')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class LeaveType(models.Model):
    LEAVE_TYPES = [
        ('Casual', 'Casual Leave'),
        ('Sick', 'Sick Leave'),
        ('Personal', 'Personal Leave'),
        ('Annual', 'Annual Leave'),
    ]
    
    name = models.CharField(max_length=20, choices=LEAVE_TYPES, unique=True)
    description = models.TextField(blank=True)
    default_days = models.IntegerField(default=0)

    def __str__(self):
        return self.name

class LeaveBalance(models.Model):
    employee = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE)
    year = models.IntegerField()
    total_days = models.IntegerField(default=0)
    used_days = models.IntegerField(default=0)
    remaining_days = models.IntegerField(default=0)
    
    class Meta:
        unique_together = ['employee', 'leave_type', 'year']
    
    def __str__(self):
        return f"{self.employee.get_full_name()} - {self.leave_type.name} ({self.year})"
    
    def save(self, *args, **kwargs):
        self.remaining_days = self.total_days - self.used_days
        super().save(*args, **kwargs)

class EmployeeLeave(models.Model):
    employee = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE)
    year = models.IntegerField()
    total_days = models.IntegerField(default=0)
    used_days = models.IntegerField(default=0)
    remaining_days = models.IntegerField(default=0)
    
    class Meta:
        unique_together = ['employee', 'leave_type', 'year']
    
    def __str__(self):
        return f"{self.employee.get_full_name()} - {self.leave_type.name} ({self.year})"
    
    def save(self, *args, **kwargs):
        self.remaining_days = self.total_days - self.used_days
        super().save(*args, **kwargs)

class LeaveRequest(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Cancelled_Pending', 'Cancellation Pending'),
        ('Cancelled', 'Cancelled'),
        ('Early_Return_Pending', 'Early Return Pending'),
        ('Early_Return', 'Early Return')
    ]

    employee = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE)
    start_date = models.DateField()
    end_date = models.DateField()
    actual_return_date = models.DateField(null=True, blank=True)
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    days_requested = models.IntegerField(default=0)
    days_taken = models.IntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    cancellation_reason = models.TextField(blank=True, null=True)
    cancellation_approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='cancellation_approver')
    early_return_approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='early_return_approver')

    def __str__(self):
        return f"{self.employee.get_full_name()} - {self.leave_type.name} ({self.status})"

    def save(self, *args, **kwargs):
        if not self.days_requested:
            self.days_requested = (self.end_date - self.start_date).days + 1
        
        if self.actual_return_date and self.status == 'Early_Return':
            self.days_taken = (self.actual_return_date - self.start_date).days + 1
        else:
            self.days_taken = self.days_requested
            
        super().save(*args, **kwargs)

    def cancel_leave(self, reason):
        """Request leave cancellation - requires HR approval"""
        if self.status in ['Pending', 'Approved']:
            self.status = 'Cancelled_Pending'
            self.cancellation_reason = reason
            self.save()
            return True
        return False

    def approve_cancellation(self, approver):
        """HR approves leave cancellation"""
        if self.status == 'Cancelled_Pending':
            old_status = self.status
            self.status = 'Cancelled'
            self.cancellation_approved_by = approver
            
            # If leave was approved, restore the leave balance
            if old_status == 'Approved':
                year = self.start_date.year
                balance = LeaveBalance.objects.get(
                    employee=self.employee,
                    leave_type=self.leave_type,
                    year=year
                )
                balance.used_days -= self.days_taken
                balance.save()
            
            self.save()
            return True
        return False

    def request_early_return(self, return_date):
        """Request early return from leave - requires HR approval"""
        if self.status == 'Approved' and return_date < self.end_date:
            self.status = 'Early_Return_Pending'
            self.actual_return_date = return_date
            self.save()
            return True
        return False

    def approve_early_return(self, approver):
        """HR approves early return from leave"""
        if self.status == 'Early_Return_Pending':
            self.status = 'Early_Return'
            self.early_return_approved_by = approver
            
            # Recalculate used days and update leave balance
            year = self.start_date.year
            balance = LeaveBalance.objects.get(
                employee=self.employee,
                leave_type=self.leave_type,
                year=year
            )
            
            old_days = self.days_taken
            new_days = (self.actual_return_date - self.start_date).days + 1
            days_difference = old_days - new_days
            
            balance.used_days -= days_difference
            balance.save()
            
            self.save()
            return True
        return False

    def is_on_leave(self, date=None):
        if not date:
            date = timezone.now().date()
        
        if self.status not in ['Approved', 'Early_Return_Pending']:
            return False
            
        if self.status == 'Early_Return_Pending':
            return self.start_date <= date <= self.actual_return_date
        
        return self.start_date <= date <= self.end_date

class Attendance(models.Model):
    employee = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    check_in = models.DateTimeField(default=timezone.now)
    check_out = models.DateTimeField(null=True, blank=True)
    auto_checkout = models.BooleanField(default=False)
    counted_as_missed = models.BooleanField(default=False, help_text="Whether this has been counted as a missed checkout")

    def calculate_working_hours(self):
        if self.check_out:
            duration = self.check_out - self.check_in
            hours = duration.total_seconds() / 3600
            return round(hours, 2)
        return None

    def get_formatted_duration(self):
        if self.check_out:
            duration = self.check_out - self.check_in
            total_seconds = duration.total_seconds()
            
            # Handle edge cases where check-in and check-out are too close or have timezone issues
            if total_seconds <= 0:
                return "< 1m"
                
            hours = int(total_seconds / 3600)
            minutes = int((total_seconds % 3600) / 60)
            
            if hours == 0 and minutes == 0:
                return "< 1m"
            return f"{hours:02d}h {minutes:02d}m"
        elif self.check_in:
            return "Still Working"
        return "--"

    def get_day_name(self):
        return self.check_in.strftime("%A")

    def is_on_leave(self):
        today = self.check_in.date()
        active_leaves = LeaveRequest.objects.filter(
            employee=self.employee,
            status__in=['Approved', 'Early_Return'],
            start_date__lte=today,
        ).exclude(status='Cancelled')

        for leave in active_leaves:
            if leave.is_on_leave(today):
                return True
        return False
        
    def should_auto_checkout(self):
        if not self.check_out and self.check_in:
            # Calculate time difference between check-in and now
            now = timezone.now()
            duration = now - self.check_in
            # If more than 8 hours (28800 seconds) have passed
            if duration.total_seconds() >= 28800:  # 8 hours in seconds
                return True
        return False
        
    def perform_auto_checkout(self):
        if self.should_auto_checkout() and not self.check_out and not self.counted_as_missed:
            # Set check-out time to 8 hours after check-in
            self.check_out = self.check_in + timezone.timedelta(hours=8)
            self.auto_checkout = True
            self.counted_as_missed = True
            self.save()
            # Increment the missed checkouts counter
            self.employee.increment_missed_checkout()
            return True
        return False

    def save(self, *args, **kwargs):
        if not self.pk:  # Only check on creation
            if self.is_on_leave():
                raise ValueError("Cannot check in while on approved leave")
                
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.employee.first_name} - Checked in at {self.check_in}"

class Holiday(models.Model):
    name = models.CharField(max_length=100)
    date = models.DateField()
    description = models.TextField(blank=True)
    
    class Meta:
        ordering = ['date']
        
    def __str__(self):
        return f"{self.name} ({self.date.strftime('%B %d, %Y')})"

class StatusChangeLog(models.Model):
    """Model to track employee status changes"""
    employee = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='status_changes')
    changed_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='status_changes_made')
    old_status = models.BooleanField()
    new_status = models.BooleanField()
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.employee} - {'Activated' if self.new_status else 'Deactivated'} by {self.changed_by}"

class OTPRecord(models.Model):
    email = models.EmailField()
    otp = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)
    expires_at = models.DateTimeField()

    def is_valid(self):
        return (
            not self.is_used and 
            self.expires_at > timezone.now()
        )

class ContactMessage(models.Model):
    """Model to store messages sent by employees to HR"""
    STATUS_CHOICES = [
        ('SENT', 'Sent'),
        ('READ', 'Read'),
        ('REPLIED', 'Replied')
    ]
    
    employee = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='contact_messages')
    subject = models.CharField(max_length=100)
    message = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='SENT')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.subject} - {self.employee.get_full_name()} ({self.created_at.strftime('%Y-%m-%d %H:%M')})"
        return (
            not self.is_used and 
            self.expires_at > timezone.now()
        )

    def __str__(self):
        return f"OTP for {self.email} ({'Used' if self.is_used else 'Active'})"

    class Meta:
        ordering = ['-created_at']
