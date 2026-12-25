
@login_required
def admin_payment_create(request):
    """Admin - Create new payment manually"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        concours_id = request.POST.get('concours')
        amount = request.POST.get('amount')
        payment_method = request.POST.get('payment_method')
        transaction_reference = request.POST.get('transaction_reference', '')
        notes = request.POST.get('notes', '')
        screenshot_url = request.POST.get('screenshot_url', '')
        
        # Log the received data for debugging
        print(f"User ID: {user_id}, Concours ID: {concours_id}, Amount: {amount}")
        
        if not user_id:
            messages.error(request, 'الرجاء اختيار مستخدم.')
            return redirect('admin_payment_list')
        
        if not concours_id:
            messages.error(request, 'الرجاء اختيار مسابقة.')
            return redirect('admin_payment_list')
        
        if not amount or float(amount) <= 0:
            messages.error(request, 'الرجاء إدخال مبلغ صحيح.')
            return redirect('admin_payment_list')
        
        try:
            user = User.objects.get(id=user_id)
            concours = Concours.objects.get(id=concours_id)
        except (User.DoesNotExist, Concours.DoesNotExist) as e:
            messages.error(request, f'المستخدم أو المسابقة غير موجود: {str(e)}')
            return redirect('admin_payment_list')
        
        # Create payment
        payment = Payment.objects.create(
            user=user,
            concours=concours,
            amount=amount,
            status='approved',
            payment_method=payment_method,
            transaction_reference=transaction_reference,
            notes=notes,
            reviewed_by=request.user,
            reviewed_at=timezone.now()
        )
        
        # Grant access immediately
        access, created = ConcoursAccess.objects.update_or_create(
            user=user,
            concours=concours,
            defaults={
                'granted_by': request.user,
                'is_active': True,
                'expires_at': None
            }
        )
        
        # Log what happened
        if created:
            print(f"Created new access for {user.username} to {concours.name}")
        else:
            print(f"Updated access for {user.username} to {concours.name}")
        
        messages.success(request, f'✅ تم منح الوصول إلى {user.get_full_name()} للمسابقة {concours.name}!')
        return redirect('admin_payment_list')
    
    return redirect('admin_payment_list')
@login_required
def admin_dashboard(request):
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول إلى لوحة التحكم الإدارية.')
        return redirect('dashboard')
    
    # Admin dashboard stats
    total_users = User.objects.count()
    total_concours = Concours.objects.count()
    total_payments = Payment.objects.filter(status='approved').count()
    pending_payments = Payment.objects.filter(status='pending').count()
    
    context = {
        'total_users': total_users,
        'total_concours': total_concours,
        'total_payments': total_payments,
        'pending_payments': pending_payments,
        'notification_count': pending_payments,
    }
    
    return render(request, 'core/admin_dashboard.html', context)