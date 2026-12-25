# core/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('login/', views.login_view, name='login'),
    path('signup/', views.signup_view, name='signup'),
    path('logout/', views.logout_view, name='logout'),
    path('payment/', views.payment, name='payment'),
    path('payment/<int:concours_id>/', views.payment, name='payment_with_concours'),
    path('qcm/', views.qcm, name='qcm'),
    path('qcm-feedback/', views.qcm_feedback, name='qcm_feedback'),
    path('competition/<int:id>/', views.competition_detail, name='competition_detail'),
    path('ai-helper/', views.ai_helper, name='ai_helper'),
    
    # =========================================================
    # CUSTOM ADMIN URLS (using /manage/ prefix to avoid conflict)
    # =========================================================
    
    # Admin - Dashboard & Overview
    path('manage/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    
    # Admin - User Management
    path('manage/users/', views.admin_user_list, name='admin_user_list'),
    path('manage/users/create/', views.admin_user_create, name='admin_user_create'),
    path('manage/users/<int:user_id>/edit/', views.admin_user_edit, name='admin_user_edit'),
    path('manage/users/<int:user_id>/delete/', views.admin_user_delete, name='admin_user_delete'),
    path('manage/users/<int:user_id>/toggle-status/', views.admin_user_toggle_status, name='admin_user_toggle_status'),
    path('manage/users/<int:user_id>/toggle-role/', views.admin_user_toggle_role, name='admin_user_toggle_role'),
    path('manage/users/<int:user_id>/', views.admin_user_detail, name='admin_user_detail'),
    
    # Admin - Concours Management
    path('manage/concours/', views.admin_concours_list, name='admin_concours_list'),
    path('manage/concours/create/', views.admin_concours_create, name='admin_concours_create'),
    path('manage/concours/<int:concours_id>/edit/', views.admin_concours_edit, name='admin_concours_edit'),
    path('manage/concours/<int:concours_id>/delete/', views.admin_concours_delete, name='admin_concours_delete'),
    path('manage/concours/<int:concours_id>/toggle-status/', views.admin_concours_toggle_status, name='admin_concours_toggle_status'),
    path('manage/concours/<int:concours_id>/stats/', views.admin_concours_stats, name='admin_concours_stats'),
    
    # Admin - Questions Management
    path('manage/concours/<int:concours_id>/questions/', views.admin_concours_questions, name='admin_concours_questions'),
    path('manage/concours/<int:concours_id>/questions/create/', views.admin_question_create, name='admin_question_create'),
    path('manage/questions/<int:question_id>/edit/', views.admin_question_edit, name='admin_question_edit'),
    path('manage/questions/<int:question_id>/delete/', views.admin_question_delete, name='admin_question_delete'),
    
    # Admin - Resources Management
    path('manage/concours/<int:concours_id>/resources/', views.admin_concours_resources, name='admin_concours_resources'),
    path('manage/concours/<int:concours_id>/resources/create/', views.admin_resource_create, name='admin_resource_create'),
    path('manage/resources/<int:resource_id>/edit/', views.admin_resource_edit, name='admin_resource_edit'),
    path('manage/resources/<int:resource_id>/delete/', views.admin_resource_delete, name='admin_resource_delete'),
    
    # Admin - Payment Management
  path('manage/payments/', views.admin_payment_list, name='admin_payment_list'),
path('manage/payments/', views.admin_payment_list, name='admin_payments'),  # ← alias for redirects
    path('manage/payments/create/', views.admin_payment_create, name='admin_payment_create'),
    path('manage/payments/<int:payment_id>/edit/', views.admin_payment_edit, name='admin_payment_edit'),
    path('manage/payments/<int:payment_id>/delete/', views.admin_payment_delete, name='admin_payment_delete'),
    path('manage/payments/<int:payment_id>/approve/', views.admin_payment_approve, name='admin_payment_approve'),
    path('manage/payments/<int:payment_id>/reject/', views.admin_payment_reject, name='admin_payment_reject'),
    path('manage/payments/upload/', views.admin_payment_upload, name='admin_payment_upload'),
    path('manage/payments/stats/', views.admin_payment_stats, name='admin_payment_stats'),
    # core/urls.py (append to urlpatterns)
    # Add this line
    # Add to core/urls.py
 path('manage/statistics/', views.admin_statistics, name='admin_statistics'),   # ✅ NEW LINE
# User Referral Pages
path('referrals/', views.referral_dashboard, name='referral_dashboard'),
# Admin - Paid Resource Payments
path('manage/paid-resources/', views.admin_paid_resource_list, name='admin_paid_resource_list'),
path('manage/paid-resources/create/', views.admin_paid_resource_create, name='admin_paid_resource_create'),
path('manage/paid-resources/<int:payment_id>/delete/', views.admin_paid_resource_delete, name='admin_paid_resource_delete'),
path('referrals/redeem/', views.referral_redeem, name='referral_redeem'),
# Add this to urlpatterns
    # Admin - Profile & Logout
     # ... existing patterns ...
     # Notifications
path('api/notifications/',                              views.notifications_api,           name='notifications_api'),
path('api/notifications/<int:notification_id>/read/',   views.mark_notification_read,      name='mark_notification_read'),
path('api/notifications/read-all/',                     views.mark_all_notifications_read, name='mark_all_notifications_read'),
     path('explore/concours/', views.explore_concours, name='explore_concours'),
path('explore/resources/', views.explore_resources, name='explore_resources'),
    path('resource/<int:resource_id>/', views.resource_detail, name='resource_detail'),
    path('c/<slug:slug>/', views.public_concours_detail, name='public_concours_detail'),
    path('my-resources/', views.my_resources, name='my_resources'),
    path('manage/profile/', views.admin_profile, name='admin_profile'),
    path('manage/logout/', views.admin_logout, name='admin_logout'),
path('logout/', views.logout_view, name='logout'),
path('manage/users/<int:user_id>/concours/', views.admin_user_concours, name='admin_user_concours'),
# Admin Referral Pages
path('manage/referrals/', views.admin_referral_list, name='admin_referral_list'),
path('manage/referrals/rewards/', views.admin_referral_rewards, name='admin_referral_rewards'),
# Admin - Notifications Management
path('manage/notifications/', views.admin_notification_list, name='admin_notification_list'),
path('manage/notifications/create/', views.admin_notification_create, name='admin_notification_create'),
path('manage/notifications/<int:notification_id>/edit/', views.admin_notification_edit, name='admin_notification_edit'),
path('manage/notifications/<int:notification_id>/delete/', views.admin_notification_delete, name='admin_notification_delete'),
path('manage/notifications/<int:notification_id>/toggle/', views.admin_notification_toggle, name='admin_notification_toggle'),
path('manage/notifications/<int:notification_id>/relaunch/', views.admin_notification_relaunch, name='admin_notification_relaunch'),
path('manage/referrals/<int:user_id>/', views.admin_referral_detail, name='admin_referral_detail'),
path('explore/', views.explore_concours_view, name='explore_concours_studentdashbaord'),
    path('ai-helper/', views.ai_helper, name='ai_helper'),
    path('paidressoure/', views.paid_resources, name='paid_resources'),
path('profile/', views.profile_view, name='profile'),
path('my-concours/', views.my_concours_view, name='my_concours'),
    # Admin - API Endpoints
    path('api/users/search/', views.api_user_search, name='api_user_search'),
]