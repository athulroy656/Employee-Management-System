@login_required
@hr_required
def view_employee_list(request):
    """HR view for list of all employees"""
    # Get search parameters
    search_query = request.GET.get('search', '')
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
    
    return render(request, 'employee/hr/employee_list.html', context)
