# core/views.py
import re
import json
import random
import string
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Q, Sum
from django.http import JsonResponse
from django.utils import timezone
from django.utils.timesince import timesince
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST
from django.core.paginator import Paginator

from core.cloudinary_config import upload_to_cloudinary
from .forms import (
    AdminUserForm, CustomUserCreationForm, CustomAuthenticationForm,
    PaymentForm, ConcoursForm, QuestionForm, ChoiceForm, ResourceForm,
)
from .models import (
    User, Concours, ConcoursAccess, QcmAttempt, Payment,
    Question, Choice, Resource, UserAnswer, QcmFeedback,
    ReferralCode, Referral, Naje7Credit, CreditTransaction, RewardRequest,
    StandaloneResource, PaidResourcePayment,
    Notification, UserNotificationState,
)
# ============================================================
# ✅ Helper: Get live MRU → USD exchange rate
# ============================================================
def get_mru_to_usd_rate():
    """
    Fetch the current MRU → USD exchange rate from a free API.
    Falls back to a stable default if the API is unreachable.
    Cached for 1 hour to avoid hammering the API.
    """
    from django.core.cache import cache
    import requests

    cache_key = "mru_usd_rate"
    cached = cache.get(cache_key)
    if cached:
        return cached

    DEFAULT_RATE = 0.025  # 1 MRU ≈ 0.025 USD  (i.e. 1 USD ≈ 40 MRU)
    rate = DEFAULT_RATE

    try:
        # Free, no-key API — returns rates relative to MRU base
        # Example response: {"rates": {"USD": 0.0249, ...}}
        resp = requests.get(
            "https://open.er-api.com/v6/latest/MRU",
            timeout=4
        )
        if resp.status_code == 200:
            data = resp.json()
            usd = data.get("rates", {}).get("USD")
            if usd and usd > 0:
                rate = float(usd)
    except Exception:
        # Silently fall back on any error
        pass

    # Cache for 1 hour
    cache.set(cache_key, rate, 60 * 60)
    return rate
def home(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    # Get ONLY the first 6 open concours for the homepage preview (cards grid)
    concours_list = Concours.objects.filter(status='open').order_by('-created_at')[:6]

    # ✅ NEW: Get ALL open concours names — for the offer modals' <select>
    all_concours = Concours.objects.filter(status='open').order_by('name')

    # Get total counts (for "Show All" buttons)
    total_concours = Concours.objects.filter(status='open').count()

    # Get ONLY the first 6 standalone resources for the homepage
    standalone_resources = StandaloneResource.objects.filter(
        is_active=True
    ).order_by('-created_at')[:6]

    total_resources = StandaloneResource.objects.filter(is_active=True).count()

    context = {
        'concours_list': concours_list,
        'all_concours': all_concours,          # ✅ NEW
        'total_concours': total_concours,
        'show_all_concours': total_concours > 6,
        'standalone_resources': standalone_resources,
        'total_resources': total_resources,
        'show_all_resources': total_resources > 6,
    }

    return render(request, 'core/home.html', context)

# ============================================================
# EXPLORE ALL CONCOURS PAGE
# ============================================================
# ============================================================
# PAID RESOURCES — Simple select form, public, no login
# ============================================================
PAID_RESOURCE_PRICE = Decimal('50.00')  # 50 MRU per resource


def paid_resources(request):
    """
    Public page — no login, no admin, no base template.
    A single <select> with all resource names.
    Picking one shows its info + payment instantly (JS).
    """
    resources = StandaloneResource.objects.filter(is_active=True).order_by('title')

    payment_methods = [
        {
            'id': 'bankily',
            'name': 'بنكيلي / Bankily',
            'logo': 'https://res.cloudinary.com/dobbzalqp/image/upload/v1784469744/rdhnjzqxyp4qmqsm40ck.png',
            'account_number': '31708835',
        },
        {
            'id': 'masrivi',
            'name': 'مصرفي / Masrivi',
            'logo': 'https://res.cloudinary.com/dobbzalqp/image/upload/v1784469739/wftfghzhkm16ndfcpuud.avif',
            'account_number': '31708835',
        },
        {
            'id': 'bim',
            'name': 'بيم بانك / BIM',
            'logo': 'https://res.cloudinary.com/dobbzalqp/image/upload/v1784469733/ay8ln66pk15asfkvp28h.jpg',
            'account_number': '31708835',
        },
        {
            'id': 'sedad',
            'name': 'سداد / Sedad',
            'logo': 'https://res.cloudinary.com/dobbzalqp/image/upload/v1789464497/yau8yruich0sebr18qax.jpg',
            'account_number': '41882214',
        },
    ]

    resources_data = [
        {
            'id': r.id,
            'title': r.title,
            'category': r.category or 'عام',
            'type_display': r.get_resource_type_display(),
            'type': r.resource_type,
            'description': r.description or 'لا يوجد وصف متاح.',
        }
        for r in resources
    ]

    context = {
        'resources_data': resources_data,
        'payment_methods': payment_methods,
        'whatsapp_number': '22231708835',
        'price': PAID_RESOURCE_PRICE,
    }
    return render(request, 'core/paidressourses.html', context)
def explore_concours(request):
    """Public page showing ALL open competitions."""
    concours_list = Concours.objects.filter(status='open').order_by('-created_at')
    total_concours = concours_list.count()
    
    context = {
        'concours_list': concours_list,
        'total_concours': total_concours,
    }
    return render(request, 'core/explore_concours.html', context)


# ============================================================
# EXPLORE ALL RESOURCES PAGE
# ============================================================
def explore_resources(request):
    """Public page showing ALL standalone resources."""
    resources = StandaloneResource.objects.filter(
        is_active=True
    ).order_by('-created_at')
    total_resources = resources.count()
    
    context = {
        'resources': resources,
        'total_resources': total_resources,
    }
    return render(request, 'core/explore_resources.html', context)


# NEW: Placeholder view for resource detail
def resource_detail(request, resource_id):
    """
    Placeholder view for viewing a standalone resource.
    Since access is locked behind course purchase, we redirect to home
    with a message.
    """
    if not request.user.is_authenticated:
        messages.warning(request, 'يجب عليك تسجيل الدخول أولاً.')
        return redirect('login')
    
    messages.warning(request, 'يجب عليك شراء مسابقة واحدة على الأقل للوصول إلى الموارد.')
    return redirect('home')
# ============================================================
# PUBLIC CONCOURS DETAIL — no login required
# ============================================================
def public_concours_detail(request, slug):
    """
    Public concours page accessible to anyone (no login needed).
    Shows concours details + a form to send a WhatsApp message
    to +22231708835 with the visitor's name, phone and chosen concours.
    """
    concours = get_object_or_404(Concours, slug=slug, status='open')

    # Real subscriber count
    real_subscribers = ConcoursAccess.objects.filter(
        concours=concours,
        is_active=True
    ).count()

    # Deterministic "social proof" number so the page looks alive
    random.seed(concours.id)
    fake_subscribers = random.randint(120, 850)
    total_subscribers = max(real_subscribers, fake_subscribers)

    # Fake but stable rating per concours
    random.seed(concours.id + 2)
    rating = round(random.uniform(3.9, 5.0), 1)

    whatsapp_number = '22231708835'

    # If POST → build a WhatsApp link with the visitor's info
    whatsapp_message = None
    visitor_name = ''
    visitor_phone = ''
    visitor_note = ''

    if request.method == 'POST':
        visitor_name = (request.POST.get('name') or '').strip()
        visitor_phone = (request.POST.get('phone') or '').strip()
        visitor_note = (request.POST.get('note') or '').strip()

        if visitor_name and visitor_phone:
            whatsapp_message = (
                f'مرحباً، أريد الاشتراك في مسابقة "{concours.name}".\n'
                f'👤 الاسم: {visitor_name}\n'
                f'📞 رقم الهاتف: {visitor_phone}\n'
                f'📚 المسابقة: {concours.name}\n'
                f'💰 السعر: {concours.price} أوقية جديدة'
            )
            if visitor_note:
                whatsapp_message += f'\n📝 ملاحظة: {visitor_note}'

    context = {
        'concours': concours,
        'total_subscribers': total_subscribers,
        'rating': rating,
        'whatsapp_number': whatsapp_number,
        'whatsapp_message': whatsapp_message,
        'visitor_name': visitor_name,
        'visitor_phone': visitor_phone,
        'visitor_note': visitor_note,
    }
    return render(request, 'core/public_concours_detail.html', context)
def validate_mauritanian_phone(phone):
    """Validate Mauritanian phone number format"""
    # Remove any non-digit characters
    phone = re.sub(r'\D', '', phone)
    
    # Must be 8 digits
    if len(phone) != 8:
        return None, "رقم الهاتف يجب أن يكون 8 أرقام."
    
    # Must start with valid Mauritanian prefixes (2, 3, 4, 5)
    if not phone.startswith(('2', '3', '4', '5')):
        return None, "رقم الهاتف يجب أن يبدأ بـ 2، 3، 4، أو 5."
    
    return phone, None
def signup_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            try:
                user = form.save()
                process_referral_signup(request, user)
                messages.success(request, '✅ تم إنشاء حسابك بنجاح! يمكنك الآن تسجيل الدخول.')
                return redirect('login')
            except Exception as e:
                messages.error(request, f'حدث خطأ: {str(e)}')
                return render(request, 'core/signup.html', {'form': form})
        else:
            # ✅ All form errors are already in Arabic
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, error)
    else:
        form = CustomUserCreationForm()
    
    return render(request, 'core/signup.html', {'form': form})
# core/views.py
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

@csrf_protect
@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = CustomAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            phone_number = form.cleaned_data.get('username')
            
            # Validate phone format
            valid_phone, error = validate_mauritanian_phone(phone_number)
            if error:
                messages.error(request, error)
                return render(request, 'core/login.html', {'form': form})
            
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=valid_phone, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'مرحباً بك، {user.get_full_name() or user.username}!')
                
                if user.role == 'admin':
                    return redirect('admin_dashboard')
                return redirect('dashboard')
        else:
            messages.error(request, 'رقم الهاتف أو كلمة المرور غير صحيحة.')
    else:
        form = CustomAuthenticationForm()
    
    return render(request, 'core/login.html', {'form': form})
# Add this helper function near the top of views.py
import re


# Also update the dashboard view to pass concours_id to payment
@login_required
def dashboard(request):
    if request.user.role == 'admin':
        return redirect('admin_dashboard')
    
    # Get user's concours accesses
    user_accesses = ConcoursAccess.objects.filter(
        user=request.user,
        is_active=True
    ).select_related('concours')
      # ===== NEW: offers for dashboard =====
    OFFER1_MAX_USERS = 10
    OFFER1_CLAIMED = Payment.objects.filter(price_type='offer_50').count() if hasattr(Payment, 'price_type') else 0
    offer1_remaining = max(0, OFFER1_MAX_USERS - OFFER1_CLAIMED)
    # Get available concours (not already accessed) - ALL OF THEM
    accessed_ids = user_accesses.values_list('concours_id', flat=True)
    available_concours = Concours.objects.filter(
        status='open'
    ).exclude(id__in=accessed_ids).order_by('name')
    
    # Get completed attempts
    completed_attempts = QcmAttempt.objects.filter(
        user=request.user,
        status='completed'
    )
    
    # Calculate stats
    total_concours = user_accesses.count()
    completed_count = completed_attempts.count()
    avg_score = completed_attempts.aggregate(Avg('score'))['score__avg'] or 0
    
    # Get ALL concours for the modal dropdown
    all_concours = Concours.objects.filter(status='open').order_by('name')
    
    # Calculate accuracy
    total_answered = 0
    correct_answered = 0
    for attempt in completed_attempts:
        total_answered += attempt.total_questions
        correct_answered += attempt.correct_answers
    
    accuracy = round((correct_answered / total_answered * 100) if total_answered > 0 else 0)
   
    # Context
    context = {
        'user_concours': user_accesses,
        'available_concours': available_concours,  # NOW ALL OF THEM
        'total_concours': total_concours,
        'completed_attempts': completed_count,
        'average_score': int(avg_score),
        'accuracy': accuracy,
        'total_questions_solved': total_answered,
        'daily_goal': 20,
        'whatsapp_number': '22231708835',
        'offer1_remaining': offer1_remaining,
        'offer1_sold_out': offer1_remaining <= 0,
        'offer2_min_price': 150,
        'all_concours': all_concours,
        'daily_questions_done': min(12, 20),
        'daily_progress': 60,
        'readiness_level': 'مستعد بقوة' if avg_score > 70 else 'بحاجة للمراجعة',
        'readiness_percent': min(87, int(avg_score + 5)),
        'streak_days': 7,
        'user_level': 'متقدم' if avg_score > 75 else 'مبتدئ',
        'notification_count': 0,
    }
    
    return render(request, 'core/dashboard.html', context)
# ============================================================
# ADMIN PROFILE PAGE
# ============================================================
@login_required
def admin_profile(request):
    """Admin's own profile page"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    user = request.user
    
    # Admin stats
    total_users_managed = User.objects.count()
    total_payments_reviewed = Payment.objects.filter(
        reviewed_by=user
    ).count()
    total_concours_created = Concours.objects.filter(
        created_by=user
    ).count()
    
    # Recent activity by this admin
    recent_reviews = Payment.objects.filter(
        reviewed_by=user
    ).select_related('user', 'concours').order_by('-reviewed_at')[:5]
    
    # Handle profile update
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'update_profile':
            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            email = request.POST.get('email', '').strip()
            
            user.first_name = first_name
            user.last_name = last_name
            user.email = email
            user.save()
            
            messages.success(request, '✅ تم تحديث الملف الشخصي بنجاح!')
            return redirect('admin_profile')
        
        elif action == 'change_password':
            from django.contrib.auth import update_session_auth_hash
            from django.contrib.auth.forms import PasswordChangeForm
            
            form = PasswordChangeForm(user, request.POST)
            if form.is_valid():
                user = form.save()
                update_session_auth_hash(request, user)
                messages.success(request, '✅ تم تغيير كلمة المرور بنجاح!')
                return redirect('admin_profile')
            else:
                for field, errors in form.errors.items():
                    for error in errors:
                        messages.error(request, error)
                return redirect('admin_profile')
    
    context = {
        'profile_user': user,
        'total_users_managed': total_users_managed,
        'total_payments_reviewed': total_payments_reviewed,
        'total_concours_created': total_concours_created,
        'recent_reviews': recent_reviews,
    }
    
    return render(request, 'admin/admin_profile.html', context)


# ============================================================
# ADMIN LOGOUT PAGE
# ============================================================
def admin_logout(request):
    """Admin logout confirmation page"""
    # If not logged in, just redirect to login
    if not request.user.is_authenticated:
        return redirect('login')
    
    # If not admin, redirect to regular dashboard
    if request.user.role != 'admin':
        return redirect('dashboard')
    
    # If confirmed (POST), actually logout
    if request.method == 'POST':
        logout(request)
        messages.success(request, 'تم تسجيل الخروج بنجاح.')
        return redirect('login')
    
    # Otherwise show confirmation page
    return render(request, 'admin/admin_logout.html')


def logout_view(request):
    logout(request)
    messages.success(request, 'تم تسجيل الخروج بنجاح.')
    return redirect('home')
@login_required
def qcm(request):
    # ============================================================
    # 1. GET OR CREATE ATTEMPT
    # ============================================================
    force_new = request.GET.get('new') == '1'
    
    attempt_id = None
    if not force_new:
        attempt_id = request.GET.get('attempt_id') or request.session.get('current_attempt')
    
    attempt = None
    if attempt_id:
        try:
            attempt = QcmAttempt.objects.get(id=attempt_id, user=request.user)
            # Only reset if COMPLETED and NOT a POST (allow POST to completed attempts)
            if attempt.status == 'completed' and request.method != 'POST':
                attempt = None
                request.session.pop('current_attempt', None)
        except QcmAttempt.DoesNotExist:
            attempt = None
    
    # Also try POST body's attempt_id if GET didn't work
    if not attempt and request.method == 'POST':
        post_attempt_id = request.POST.get('attempt_id')
        if post_attempt_id:
            try:
                attempt = QcmAttempt.objects.get(id=post_attempt_id, user=request.user)
            except QcmAttempt.DoesNotExist:
                attempt = None
    
    if not attempt:
        concours_id = request.GET.get('concours_id') or request.POST.get('concours_id')
        if concours_id:
            try:
                concours = Concours.objects.get(id=concours_id)
            except Concours.DoesNotExist:
                messages.error(request, 'المسابقة غير موجودة.')
                return redirect('dashboard')
        else:
            concours = Concours.objects.filter(status='open').first()
        
        if not concours:
            messages.error(request, 'لا توجد مسابقات متاحة.')
            return redirect('dashboard')
        
        has_access = ConcoursAccess.objects.filter(
            user=request.user, concours=concours, is_active=True
        ).exists()
        
        if not has_access:
            messages.error(request, 'ليس لديك صلاحية الوصول إلى هذه المسابقة.')
            return redirect('dashboard')
        
        easy_count = concours.questions.filter(difficulty='easy').count()
        medium_count = concours.questions.filter(difficulty='medium').count()
        hard_count = concours.questions.filter(difficulty='hard').count()
        
        if easy_count + medium_count + hard_count == 0:
            messages.error(request, 'لا توجد أسئلة في هذه المسابقة.')
            return redirect('dashboard')
        
        total_questions = easy_count + medium_count + hard_count
        attempt = QcmAttempt.objects.create(
            user=request.user,
            concours=concours,
            total_questions=total_questions,
            status='in_progress'
        )
        request.session['current_attempt'] = attempt.id
    
    concours = attempt.concours
    
    # ============================================================
    # 2. HANDLE POST IMMEDIATELY (BEFORE ANY VIEW LOGIC)
    # ============================================================
    if request.method == 'POST':
        action = request.POST.get('action')
        
        # ---------- SELECT ANSWER ----------
        if action == 'select':
            choice_id = request.POST.get('choice_id')
            question_id = request.POST.get('question_id')
            
            if not (choice_id and question_id):
                return JsonResponse({'success': False, 'error': 'Missing params'}, status=400)
            
            try:
                choice = Choice.objects.get(id=choice_id)
                question = Question.objects.get(id=question_id)
            except (Choice.DoesNotExist, Question.DoesNotExist):
                return JsonResponse({'success': False, 'error': 'Not found'}, status=404)
            
            if question.concours_id != attempt.concours_id:
                return JsonResponse({'success': False, 'error': 'Wrong concours'}, status=400)
            
            existing_answer = UserAnswer.objects.filter(
                attempt=attempt, question=question
            ).first()
            
            if existing_answer:
                old_correct = existing_answer.is_correct
                new_correct = choice.is_correct
                existing_answer.selected_choice = choice
                existing_answer.is_correct = new_correct
                existing_answer.save()
                
                if old_correct != new_correct:
                    if new_correct:
                        attempt.correct_answers += 1
                        attempt.wrong_answers = max(0, attempt.wrong_answers - 1)
                        attempt.score += question.points
                    else:
                        attempt.correct_answers = max(0, attempt.correct_answers - 1)
                        attempt.wrong_answers += 1
                        attempt.score = max(0, attempt.score - question.points)
                    attempt.save()
            else:
                UserAnswer.objects.create(
                    attempt=attempt,
                    question=question,
                    selected_choice=choice,
                    is_correct=choice.is_correct
                )
                if choice.is_correct:
                    attempt.correct_answers += 1
                    attempt.score += question.points
                else:
                    attempt.wrong_answers += 1
                attempt.save()
            
            # ✅ Compute fresh counts from DB (source of truth)
            new_answered = UserAnswer.objects.filter(
                attempt=attempt, question__difficulty=question.difficulty
            ).count()
            total_all = UserAnswer.objects.filter(attempt=attempt).count()
            total_in_diff = concours.questions.filter(difficulty=question.difficulty).count()
            
            return JsonResponse({
                'success': True,
                'answered_count': new_answered,
                'total_in_difficulty': total_in_diff,
                'difficulty_complete': new_answered >= total_in_diff,
                'all_answered': total_all >= attempt.total_questions,
            })
        
        # ---------- FLAG QUESTION ----------
        elif action == 'flag':
            question_id = request.POST.get('question_id')
            if question_id:
                flagged = request.session.get('flagged_questions', [])
                qid_int = int(question_id) if str(question_id).isdigit() else question_id
                if qid_int in flagged:
                    flagged.remove(qid_int)
                    is_flagged = False
                else:
                    flagged.append(qid_int)
                    is_flagged = True
                request.session['flagged_questions'] = flagged
                return JsonResponse({'success': True, 'flagged': is_flagged})
        
        return JsonResponse({'success': False, 'error': 'Unknown action'}, status=400)
    
    # ============================================================
    # 3. COUNT QUESTIONS + ANSWERS PER DIFFICULTY
    # ============================================================
    easy_total = concours.questions.filter(difficulty='easy').count()
    medium_total = concours.questions.filter(difficulty='medium').count()
    hard_total = concours.questions.filter(difficulty='hard').count()
    
    easy_answered = UserAnswer.objects.filter(
        attempt=attempt, question__difficulty='easy'
    ).count()
    medium_answered = UserAnswer.objects.filter(
        attempt=attempt, question__difficulty='medium'
    ).count()
    hard_answered = UserAnswer.objects.filter(
        attempt=attempt, question__difficulty='hard'
    ).count()
    
    # ============================================================
    # 4. ✅ ALL LEVELS ALWAYS UNLOCKED — NO PROGRESSION GATES
    # ============================================================
    easy_complete = (easy_total > 0) and (easy_answered >= easy_total)
    medium_complete = (medium_total > 0) and (medium_answered >= medium_total)
    hard_complete = (hard_total > 0) and (hard_answered >= hard_total)
    
    # ALL unlocked — student can do any level independently
    easy_unlocked = easy_total > 0
    medium_unlocked = medium_total > 0
    hard_unlocked = hard_total > 0
    
    # ============================================================
    # 5. VIEW MODE: SELECT or QCM
    # ============================================================
    view_mode = request.GET.get('view', 'select')
    
    if view_mode == 'qcm':
        selected_difficulty = request.GET.get('difficulty')
        
        # ✅ Validate difficulty exists
        valid = selected_difficulty in ('easy', 'medium', 'hard')
        if not valid:
            return redirect(f"{request.path}?attempt_id={attempt.id}&view=select")
        
        # Get questions for this difficulty
        questions = list(concours.questions.filter(
            difficulty=selected_difficulty
        ).order_by('order', 'id'))
        total_in_difficulty = len(questions)
        
        if total_in_difficulty == 0:
            messages.warning(request, 'لا توجد أسئلة في هذا المستوى.')
            return redirect(f"{request.path}?attempt_id={attempt.id}&view=select")
        
        answered_in_difficulty = list(UserAnswer.objects.filter(
            attempt=attempt, question__difficulty=selected_difficulty
        ).values_list('question_id', flat=True))
        answered_count = len(answered_in_difficulty)
        
        # Question index
        question_index = int(request.GET.get('question', 0))
        if question_index < 0:
            question_index = 0
        if question_index >= total_in_difficulty:
            question_index = max(0, total_in_difficulty - 1)
        
        current_question = questions[question_index] if total_in_difficulty > 0 else None
        
        if current_question:
            choices = current_question.choices.all()
            user_answer = UserAnswer.objects.filter(
                attempt=attempt, question=current_question
            ).first()
        else:
            choices = []
            user_answer = None
        
        flagged_question_ids = request.session.get('flagged_questions', [])
        progress_percentage = round((answered_count / total_in_difficulty) * 100) if total_in_difficulty > 0 else 0
        difficulty_complete = answered_count >= total_in_difficulty
        
        # Time
        time_seconds = 3600
        if attempt.started_at:
            elapsed = (timezone.now() - attempt.started_at).total_seconds()
            time_seconds = max(0, 3600 - int(elapsed))
        time_remaining = f"{time_seconds // 3600:02d}:{(time_seconds % 3600) // 60:02d}:{time_seconds % 60:02d}"
        
        context = {
            'attempt': attempt,
            'concours': concours,
            'question': current_question,
            'choices': choices,
            'user_answer': user_answer,
            'current_question_index': question_index,
            'total_questions': total_in_difficulty,
            'all_questions': questions,
            'answered_question_ids': answered_in_difficulty,
            'flagged_question_ids': flagged_question_ids,
            'answered_count': answered_count,
            'progress_percentage': progress_percentage,
            'time_remaining': time_remaining,
            'time_seconds': time_seconds,
            'all_answered': False,  # Not relevant here
            
            'selected_difficulty': selected_difficulty,
            'selected_difficulty_display': dict(Question.DIFFICULTY_CHOICES).get(selected_difficulty, ''),
            'show_difficulty_selection': False,
            'difficulty_complete': difficulty_complete,
            'no_categories_available': False,
            
            'easy_total': easy_total,
            'medium_total': medium_total,
            'hard_total': hard_total,
            'easy_answered': easy_answered,
            'medium_answered': medium_answered,
            'hard_answered': hard_answered,
            'easy_unlocked': easy_unlocked,
            'medium_unlocked': medium_unlocked,
            'hard_unlocked': hard_unlocked,
            'easy_complete': easy_complete,
            'medium_complete': medium_complete,
            'hard_complete': hard_complete,
            'current_stage': None,
        }
        
        return render(request, 'core/qcm.html', context)
    
    # ============================================================
    # 6. DIFFICULTY SELECTION SCREEN
    # ============================================================
    total_answered_all = UserAnswer.objects.filter(attempt=attempt).count()
    all_done = total_answered_all >= attempt.total_questions
    no_categories_available = (easy_total + medium_total + hard_total) == 0
    
    context = {
        'attempt': attempt,
        'concours': concours,
        'easy_total': easy_total,
        'medium_total': medium_total,
        'hard_total': hard_total,
        'easy_answered': easy_answered,
        'medium_answered': medium_answered,
        'hard_answered': hard_answered,
        'easy_unlocked': easy_unlocked,
        'medium_unlocked': medium_unlocked,
        'hard_unlocked': hard_unlocked,
        'easy_complete': easy_complete,
        'medium_complete': medium_complete,
        'hard_complete': hard_complete,
        'show_difficulty_selection': True,
        'all_answered': all_done,
        'no_categories_available': no_categories_available,
        'current_stage': None,
        'time_seconds': 3600,
        'time_remaining': "01:00:00",
        'question': None,
        'choices': [],
        'user_answer': None,
        'current_question_index': 0,
        'total_questions': 0,
        'all_questions': [],
        'answered_question_ids': [],
        'flagged_question_ids': [],
        'answered_count': 0,
        'progress_percentage': 0,
        'selected_difficulty': '',
        'selected_difficulty_display': '',
        'difficulty_complete': False,
    }
    return render(request, 'core/qcm.html', context)
@login_required
def profile_view(request):
    """User profile page"""
    # Get user stats
    completed_attempts = QcmAttempt.objects.filter(
        user=request.user,
        status='completed'
    )
    
    total_attempts = QcmAttempt.objects.filter(user=request.user).count()
    completed_count = completed_attempts.count()
    avg_score = completed_attempts.aggregate(Avg('score'))['score__avg'] or 0
    
    # Calculate accuracy
    total_answered = 0
    correct_answered = 0
    for attempt in completed_attempts:
        total_answered += attempt.total_questions
        correct_answered += attempt.correct_answers
    
    accuracy = round((correct_answered / total_answered * 100) if total_answered > 0 else 0)
    
    # Get user's concours accesses
    user_accesses = ConcoursAccess.objects.filter(
        user=request.user,
        is_active=True
    ).select_related('concours')
    
    # Payment history
    payments = Payment.objects.filter(user=request.user).order_by('-created_at')[:5]
    
    context = {
        'total_attempts': total_attempts,
        'completed_count': completed_count,
        'avg_score': int(avg_score),
        'accuracy': accuracy,
        'total_questions_solved': total_answered,
        'user_accesses': user_accesses,
        'payments': payments,
    }
    
    return render(request, 'core/profile.html', context)


@login_required
def my_concours_view(request):
    """My Concours page - shows user's accessed concours"""
    # Get user's active concours accesses
    user_accesses = ConcoursAccess.objects.filter(
        user=request.user,
        is_active=True
    ).select_related('concours')
    
    # Get available concours (not yet accessed)
    accessed_ids = user_accesses.values_list('concours_id', flat=True)
    available_concours = Concours.objects.filter(
        status='open'
    ).exclude(id__in=accessed_ids)
    
    # Get attempts for each concours
    concours_data = []
    for access in user_accesses:
        concours = access.concours
        attempt = QcmAttempt.objects.filter(
            user=request.user,
            concours=concours,
            status='completed'
        ).first()
        
        concours_data.append({
            'concours': concours,
            'access': access,
            'attempt': attempt,
            'score': attempt.score if attempt else None,
            'percentage': round((attempt.score / (attempt.total_questions * 2) * 100)) if attempt and attempt.total_questions > 0 else None,
        })
    
    context = {
        'concours_data': concours_data,
        'available_concours': available_concours,
        'total_concours': user_accesses.count(),
    }
    
    return render(request, 'core/my_concours.html', context)
@login_required
def ai_helper(request):
   return render(request, 'core/ai_helper.html') 
# ============================================================
# QCM FEEDBACK VIEW — with difficulty breakdown
# ============================================================
@login_required
def qcm_feedback(request):
    # ============================================================
    # 1. GET ATTEMPT
    # ============================================================
    if request.method == 'POST':
        attempt_id = request.POST.get('attempt_id')
        # Optional: which difficulty to filter feedback for
        filter_difficulty = request.POST.get('difficulty')
    else:
        attempt_id = request.GET.get('attempt_id')
        filter_difficulty = request.GET.get('difficulty')
    
    if not attempt_id:
        messages.error(request, 'لم يتم العثور على محاولة الاختبار.')
        return redirect('dashboard')
    
    try:
        attempt = QcmAttempt.objects.get(id=attempt_id, user=request.user)
    except QcmAttempt.DoesNotExist:
        messages.error(request, 'محاولة الاختبار غير موجودة.')
        return redirect('dashboard')
    
    # ============================================================
    # 2. MARK COMPLETED (if not already)
    # ============================================================
    if attempt.status != 'completed':
        attempt.status = 'completed'
        attempt.completed_at = timezone.now()
        total_answered = UserAnswer.objects.filter(attempt=attempt).count()
        attempt.unanswered_questions = attempt.total_questions - total_answered
        attempt.save()
    
    # ============================================================
    # 3. DETERMINE WHICH QUESTIONS TO SHOW
    #    - If filter_difficulty is set → only that level
    #    - Otherwise → all questions
    # ============================================================
    if filter_difficulty in ('easy', 'medium', 'hard'):
        questions_qs = attempt.concours.questions.filter(difficulty=filter_difficulty)
        page_title = f"نتائج المستوى {dict(Question.DIFFICULTY_CHOICES).get(filter_difficulty, '')}"
    else:
        questions_qs = attempt.concours.questions.all()
        page_title = "نتائج الاختبار"
    
    all_questions = questions_qs.prefetch_related('choices').order_by('difficulty', 'order')
    
    # ============================================================
    # 4. BUILD QUESTIONS DATA
    # ============================================================
    questions_data = []
    correct_count = 0
    wrong_count = 0
    unanswered_count = 0
    
    for q in all_questions:
        user_ans = UserAnswer.objects.filter(attempt=attempt, question=q).first()
        choices_list = list(q.choices.all())
        correct_choice = next((c for c in choices_list if c.is_correct), None)
        
        correct_letter = "-"
        if correct_choice and correct_choice in choices_list:
            correct_letter = chr(65 + choices_list.index(correct_choice))
        
        user_letter = None
        user_text = None
        if user_ans and user_ans.selected_choice:
            user_choice = user_ans.selected_choice
            if user_choice in choices_list:
                user_letter = chr(65 + choices_list.index(user_choice))
            user_text = user_choice.text
        
        if user_ans and user_ans.is_correct:
            correct_count += 1
        elif user_ans and not user_ans.is_correct:
            wrong_count += 1
        else:
            unanswered_count += 1
        
        questions_data.append({
            'id': q.id,
            'text': q.question_text,
            'explanation': q.explanation,
            'difficulty': q.difficulty,
            'difficulty_display': q.get_difficulty_display(),
            'correct_choice_text': correct_choice.text if correct_choice else "غير محدد",
            'correct_choice_letter': correct_letter,
            'user_choice_text': user_text,
            'user_choice_letter': user_letter,
            'user_is_correct': user_ans.is_correct if user_ans else False,
            'is_answered': user_ans is not None,
        })
    
    total_questions_shown = len(questions_data)
    
    # ============================================================
    # 5. SCORE (for the filtered set)
    # ============================================================
    max_score = total_questions_shown * 2  # 2 points per question
    percentage_score = round((correct_count * 2 / max_score) * 100) if max_score > 0 else 0
    
    # ============================================================
    # 6. TIME SPENT
    # ============================================================
    if attempt.completed_at and attempt.started_at:
        total_seconds = (attempt.completed_at - attempt.started_at).total_seconds()
        hours = int(total_seconds // 3600)
        minutes = int((total_seconds % 3600) // 60)
        seconds = int(total_seconds % 60)
        time_spent = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    else:
        time_spent = "00:00:00"
    
    # ============================================================
    # 7. READINESS LEVEL
    # ============================================================
    if percentage_score >= 80:
        readiness_level = "مستعد بقوة"
    elif percentage_score >= 60:
        readiness_level = "مستعد بشكل جيد"
    elif percentage_score >= 40:
        readiness_level = "بحاجة إلى مراجعة"
    else:
        readiness_level = "بحاجة إلى تدريب مكثف"
    
    # ============================================================
    # 8. ✅ DIFFICULTY BREAKDOWN (always full picture)
    # ============================================================
    easy_questions = attempt.concours.questions.filter(difficulty='easy')
    medium_questions = attempt.concours.questions.filter(difficulty='medium')
    hard_questions = attempt.concours.questions.filter(difficulty='hard')
    
    easy_correct = UserAnswer.objects.filter(
        attempt=attempt, question__difficulty='easy', is_correct=True
    ).count()
    medium_correct = UserAnswer.objects.filter(
        attempt=attempt, question__difficulty='medium', is_correct=True
    ).count()
    hard_correct = UserAnswer.objects.filter(
        attempt=attempt, question__difficulty='hard', is_correct=True
    ).count()
    
    easy_total = easy_questions.count()
    medium_total = medium_questions.count()
    hard_total = hard_questions.count()
    
    difficulty_breakdown = {
        'easy': {
            'total': easy_total,
            'correct': easy_correct,
            'percentage': round((easy_correct / easy_total * 100)) if easy_total > 0 else 0,
        },
        'medium': {
            'total': medium_total,
            'correct': medium_correct,
            'percentage': round((medium_correct / medium_total * 100)) if medium_total > 0 else 0,
        },
        'hard': {
            'total': hard_total,
            'correct': hard_correct,
            'percentage': round((hard_correct / hard_total * 100)) if hard_total > 0 else 0,
        },
    }
    
    # ============================================================
    # 9. FEEDBACK (generate if missing)
    # ============================================================
    feedback_obj = QcmFeedback.objects.filter(attempt=attempt).first()
    
    if not feedback_obj:
        # Simple auto-generated feedback based on breakdown
        strengths = []
        weaknesses = []
        
        for level, data in difficulty_breakdown.items():
            if data['total'] > 0:
                if data['percentage'] >= 70:
                    strengths.append({
                        'name': dict(Question.DIFFICULTY_CHOICES).get(level, level),
                        'percentage': data['percentage']
                    })
                elif data['percentage'] < 50:
                    weaknesses.append({
                        'name': dict(Question.DIFFICULTY_CHOICES).get(level, level),
                        'percentage': data['percentage']
                    })
        
        if not strengths:
            strengths = [{'name': 'المحاولة', 'percentage': 50}]
        if not weaknesses:
            weaknesses = [{'name': 'المراجعة المستمرة', 'percentage': 60}]
        
        feedback = {
            'strengths_list': strengths,
            'weaknesses_list': weaknesses,
            'overall_feedback': "استمر في التدريب لتحسين نتائجك!",
        }
    else:
        # Parse stored feedback (assuming CSV format in strengths/weaknesses fields)
        try:
            strengths_list = []
            for item in (feedback_obj.strengths or '').split(','):
                item = item.strip()
                if item:
                    parts = item.rsplit(':', 1)
                    if len(parts) == 2:
                        strengths_list.append({'name': parts[0].strip(), 'percentage': int(parts[1].strip())})
            weaknesses_list = []
            for item in (feedback_obj.weaknesses or '').split(','):
                item = item.strip()
                if item:
                    parts = item.rsplit(':', 1)
                    if len(parts) == 2:
                        weaknesses_list.append({'name': parts[0].strip(), 'percentage': int(parts[1].strip())})
            
            feedback = {
                'strengths_list': strengths_list or [{'name': 'المحاولة', 'percentage': 50}],
                'weaknesses_list': weaknesses_list or [{'name': 'المراجعة المستمرة', 'percentage': 60}],
                'overall_feedback': feedback_obj.overall_feedback or "استمر في التدريب!",
            }
        except Exception:
            feedback = {
                'strengths_list': [{'name': 'المحاولة', 'percentage': 50}],
                'weaknesses_list': [{'name': 'المراجعة المستمرة', 'percentage': 60}],
                'overall_feedback': "استمر في التدريب!",
            }
    
    # ============================================================
    # 10. CONTEXT
    # ============================================================
    context = {
        'attempt': attempt,
        'page_title': page_title,
        'filter_difficulty': filter_difficulty,
        'feedback': feedback,
        'percentage_score': percentage_score,
        'time_spent': time_spent,
        'readiness_level': readiness_level,
        'questions_data': questions_data,
        'difficulty_breakdown': difficulty_breakdown,
        'correct_count': correct_count,
        'wrong_count': wrong_count,
        'unanswered_count': unanswered_count,
        'total_questions_shown': total_questions_shown,
    }
    
    return render(request, 'core/qcm_feedback.html', context)
# Add or update in core/views.py

# core/views.py - Keep ONLY this version, delete the duplicate

# core/views.py - Update the competition_detail function

import random

@login_required
def competition_detail(request, id):
    try:
        concours = Concours.objects.get(id=id)
    except Concours.DoesNotExist:
        messages.error(request, 'المسابقة غير موجودة.')
        return redirect('dashboard')
    
    # Check if user has access
    has_access = ConcoursAccess.objects.filter(
        user=request.user,
        concours=concours,
        is_active=True
    ).exists()
    
    # Get access expiry if exists
    access = ConcoursAccess.objects.filter(
        user=request.user,
        concours=concours,
        is_active=True
    ).first()
    
    access_expiry = access.expires_at if access else None
    
    # Get resources
    resources = concours.resources.all()
    resource_count = resources.count()
    
    # Get total subscribers (real count)
    real_subscribers = ConcoursAccess.objects.filter(
        concours=concours,
        is_active=True
    ).count()
    
    # Generate fake subscribers if real count is too low
    # Use a random number between 100-500 so it looks popular
    random.seed(concours.id)  # Same random number for same concours
    fake_subscribers = random.randint(150, 850)
    
    # Use the larger number (real or fake) so it always looks good
    total_subscribers = max(real_subscribers, fake_subscribers)
    
    # Generate fake resources count if real count is 0
    random.seed(concours.id + 1)
    fake_resources = random.randint(3, 12)
    resource_count = max(resource_count, fake_resources)
    
    # Get rating (generate fake rating based on concours id)
    random.seed(concours.id + 2)
    fake_rating = round(random.uniform(3.8, 5.0), 1)
    rating = f"{fake_rating}/5"
    
    context = {
        'concours': concours,
        'has_access': has_access,
        'access_expiry': access_expiry,
        'resources': resources,
        'resource_count': resource_count,
        'total_subscribers': total_subscribers,
        'rating': rating,
    }
    
    return render(request, 'core/competition_detail.html', context)
# Add these views to core/views.py

from django.db import transaction
from decimal import Decimal
from .models import ReferralCode, Referral, Naje7Credit, CreditTransaction, RewardRequest
import random
import string

# Helper to generate unique referral code
def generate_referral_code(user):
    base = user.username[:6].upper()
    code = base + ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    while ReferralCode.objects.filter(code=code).exists():
        code = base + ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return code

# Called during signup if ref parameter is present
def process_referral_signup(request, new_user):
    ref_code = request.GET.get('ref') or request.POST.get('ref')
    if ref_code:
        try:
            referrer_code = ReferralCode.objects.get(code=ref_code)
            if referrer_code.user != new_user:  # Prevent self-referral
                Referral.objects.get_or_create(
                    referrer=referrer_code.user,
                    referred_user=new_user,
                    defaults={'referral_code': referrer_code}
                )
                # Create credit for referrer if not exists
                Naje7Credit.objects.get_or_create(user=referrer_code.user)
        except ReferralCode.DoesNotExist:
            pass

# Called when payment is approved
def process_qualified_referral(payment):
    if payment.status != 'approved':
        return
    
    # Check if the user was referred
    referral = Referral.objects.filter(
        referred_user=payment.user,
        is_qualified=False
    ).first()
    
    if referral:
        # Mark as qualified
        referral.is_qualified = True
        referral.qualified_at = timezone.now()
        referral.save()
        
        # Add credit (250/3 = 83.33)
        reward_amount = Decimal('250.00') / Decimal('3.00')
        
        with transaction.atomic():
            credit, _ = Naje7Credit.objects.get_or_create(user=referral.referrer)
            credit.balance += reward_amount
            credit.save()
            
            CreditTransaction.objects.create(
                user=referral.referrer,
                amount=reward_amount,
                transaction_type='referral_reward',
                description=f'إحالة مدفوعة: {payment.user.get_full_name()}',
                related_referral=referral,
                related_payment=payment
            )


@login_required
def referral_dashboard(request):
    """Main referral dashboard page"""
    # Get or create referral code
    referral_code, created = ReferralCode.objects.get_or_create(
        user=request.user,
        defaults={'code': generate_referral_code(request.user)}
    )
    
    # Get or create credit
    credit, _ = Naje7Credit.objects.get_or_create(user=request.user)
    
    # Get referrals
    referrals = Referral.objects.filter(referrer=request.user).select_related('referred_user')
    
    # Get credit transactions
    transactions = CreditTransaction.objects.filter(
        user=request.user
    ).order_by('-created_at')[:10]
    
    # Calculate stats
    total_referred = referrals.count()
    qualified_referrals = referrals.filter(is_qualified=True).count()
    pending_referrals = total_referred - qualified_referrals
    
    # Available rewards
    available_rewards = credit.available_rewards()
    
    # Progress toward next reward
    progress = float(credit.balance % Decimal('250.00'))
    progress_percent = (progress / 250.0 * 100)
    remaining = Decimal('250.00') - (credit.balance % Decimal('250.00'))
    
    context = {
        'referral_code': referral_code,
        'referral_url': f"/signup/?ref={referral_code.code}",
        'credit': credit,
        'referrals': referrals,
        'transactions': transactions,
        'total_referred': total_referred,
        'qualified_referrals': qualified_referrals,
        'pending_referrals': pending_referrals,
        'available_rewards': available_rewards,
        'progress': progress,
        'progress_percent': progress_percent,
        'remaining': remaining,
        'can_redeem': credit.can_redeem(),
    }
    
    return render(request, 'core/referral_dashboard.html', context)


@login_required
def referral_redeem(request):
    """Choose and redeem a free concours"""
    credit, _ = Naje7Credit.objects.get_or_create(user=request.user)
    
    if not credit.can_redeem():
        messages.error(request, 'رصيدك غير كافٍ للحصول على مسابقة مجانية.')
        return redirect('referral_dashboard')
    
    # Get available concours (cost <= 250 MRU)
    available_concours = Concours.objects.filter(
        status='open',
        price__lte=250
    )
    
    # Calculate preview
    available_rewards = credit.available_rewards()
    remaining_after = credit.balance - (Decimal('250.00') * available_rewards)
    
    if request.method == 'POST':
        concours_id = request.POST.get('concours_id')
        if concours_id:
            try:
                concours = Concours.objects.get(id=concours_id)
                
                with transaction.atomic():
                    # Verify enough credit
                    if credit.balance < Decimal('250.00'):
                        messages.error(request, 'رصيدك غير كافٍ.')
                        return redirect('referral_redeem')
                    
                    # Create reward request
                    RewardRequest.objects.create(
                        user=request.user,
                        concours=concours,
                        cost=Decimal('250.00')
                    )
                    
                    messages.success(request, 'تم إرسال طلب المكافأة! سيتم مراجعة طلبك من الإدارة.')
                    return redirect('referral_dashboard')
            except Concours.DoesNotExist:
                messages.error(request, 'المسابقة غير موجودة.')
    
    context = {
        'credit': credit,
        'available_concours': available_concours,
        'available_rewards': available_rewards,
        'remaining_after': remaining_after,
        'reward_cost': Decimal('250.00'),
    }
    
    return render(request, 'core/referral_redeem.html', context)


# Admin Views
@login_required
def admin_referral_list(request):
    """Admin - List all referrals"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    # Get all users with referral data
    users_with_referrals = User.objects.filter(
        referral_code__isnull=False
    ).annotate(
        total_referred=Count('referrals_made'),
        qualified_count=Count('referrals_made', filter=Q(referrals_made__is_qualified=True))
    )
    
    context = {
        'users_with_referrals': users_with_referrals,
        'total_participants': users_with_referrals.count(),
    }
    
    return render(request, 'admin/referral_list.html', context)


@login_required
def admin_referral_rewards(request):
    """Admin - Manage reward requests"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    reward_requests = RewardRequest.objects.filter(
        status='pending'
    ).select_related('user', 'concours')
    
    approved_requests = RewardRequest.objects.filter(
        status='approved'
    ).select_related('user', 'concours')[:10]
    
    if request.method == 'POST':
        request_id = request.POST.get('request_id')
        action = request.POST.get('action')
        
        if request_id and action:
            try:
                reward_request = RewardRequest.objects.get(id=request_id)
                
                with transaction.atomic():
                    if action == 'approve':
                        # Check credit again
                        credit, _ = Naje7Credit.objects.get_or_create(user=reward_request.user)
                        
                        if credit.balance >= reward_request.cost:
                            # Deduct credit
                            credit.balance -= reward_request.cost
                            credit.save()
                            
                            # Create transaction
                            CreditTransaction.objects.create(
                                user=reward_request.user,
                                amount=-reward_request.cost,
                                transaction_type='redemption',
                                description=f'استخدام رصيد للحصول على {reward_request.concours.name}'
                            )
                            
                            # Grant access
                            ConcoursAccess.objects.update_or_create(
                                user=reward_request.user,
                                concours=reward_request.concours,
                                defaults={
                                    'granted_by': request.user,
                                    'is_active': True,
                                    'expires_at': None
                                }
                            )
                            
                            # Mark as approved
                            reward_request.status = 'approved'
                            reward_request.reviewed_by = request.user
                            reward_request.reviewed_at = timezone.now()
                            reward_request.save()
                            
                            messages.success(request, f'✅ تم تفعيل المسابقة لـ {reward_request.user.get_full_name()}')
                        else:
                            messages.error(request, 'رصيد المستخدم غير كافٍ.')
                    
                    elif action == 'reject':
                        reward_request.status = 'rejected'
                        reward_request.reviewed_by = request.user
                        reward_request.reviewed_at = timezone.now()
                        reward_request.save()
                        messages.success(request, 'تم رفض الطلب.')
                        
            except RewardRequest.DoesNotExist:
                messages.error(request, 'الطلب غير موجود.')
    
    context = {
        'reward_requests': reward_requests,
        'approved_requests': approved_requests,
        'pending_count': reward_requests.count(),
    }
    
    return render(request, 'admin/referral_rewards.html', context)


@login_required
def admin_referral_detail(request, user_id):
    """Admin - View referrer details"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    user = get_object_or_404(User, id=user_id)
    referral_code = ReferralCode.objects.filter(user=user).first()
    referrals = Referral.objects.filter(referrer=user).select_related('referred_user')
    credit = Naje7Credit.objects.filter(user=user).first()
    transactions = CreditTransaction.objects.filter(user=user).order_by('-created_at')
    
    context = {
        'user': user,
        'referral_code': referral_code,
        'referrals': referrals,
        'credit': credit,
        'transactions': transactions,
        'total_referred': referrals.count(),
        'qualified_count': referrals.filter(is_qualified=True).count(),
    }
    
    return render(request, 'admin/referral_detail.html', context)
@login_required
def admin_dashboard(request):
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول إلى لوحة التحكم الإدارية.')
        return redirect('dashboard')
    
    # ============================================================
    # EXISTING STATS (UNCHANGED - KEPT AS IS)
    # ============================================================
    total_users = User.objects.count()
    active_users = User.objects.filter(
        last_login__gte=timezone.now() - timezone.timedelta(days=7)
    ).count()
    active_percent = round((active_users / total_users * 100) if total_users > 0 else 0)
    
    total_concours = Concours.objects.count()
    pending_payments = Payment.objects.filter(status='pending').count()
    
    # ============================================================
    # ✅ UPDATED: TOTAL REVENUE = Concours Payments + Resource Payments
    # ============================================================
    concours_revenue = Payment.objects.filter(
        status='approved'
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    resource_revenue = PaidResourcePayment.objects.aggregate(
        total=Sum('amount')
    )['total'] or 0
    
    total_revenue = concours_revenue + resource_revenue
    
    # User growth (placeholder - would calculate from actual data)
    user_growth = 12
    
    # ============================================================
    # ✅ NEW STATS - User Growth Metrics
    # ============================================================
    now = timezone.now()
    seven_days_ago = now - timezone.timedelta(days=7)
    thirty_days_ago = now - timezone.timedelta(days=30)
    sixty_days_ago = now - timezone.timedelta(days=60)
    
    # Users joined in last 7 days
    new_users_week = User.objects.filter(
        date_joined__gte=seven_days_ago
    ).count()
    
    # Users joined in last 30 days
    new_users_month = User.objects.filter(
        date_joined__gte=thirty_days_ago
    ).count()
    
    # Users joined in previous 30 days (30-60 days ago)
    prev_month_users = User.objects.filter(
        date_joined__gte=sixty_days_ago,
        date_joined__lt=thirty_days_ago
    ).count()
    
    # Real user growth rate (this month vs last month)
    if prev_month_users > 0:
        real_user_growth = round(((new_users_month - prev_month_users) / prev_month_users) * 100)
    else:
        real_user_growth = 100 if new_users_month > 0 else 0
    
    # Override placeholder user_growth with real value
    user_growth = real_user_growth
    
    # ============================================================
    # ✅ NEW STATS - Payment Metrics
    # ============================================================
    approved_payments = Payment.objects.filter(status='approved')
    rejected_payments = Payment.objects.filter(status='rejected')
    
    total_approved_count = approved_payments.count()
    total_rejected_count = rejected_payments.count()
    total_pending_count = pending_payments
    total_payments_count = total_approved_count + total_rejected_count + total_pending_count
    
    # Payment approval rate
    if total_payments_count > 0:
        payment_approval_rate = round((total_approved_count / total_payments_count) * 100)
    else:
        payment_approval_rate = 0
    
    # ============================================================
    # ✅ UPDATED: Revenue this month (concours + resources)
    # ============================================================
    concours_revenue_this_month = Payment.objects.filter(
        status='approved',
        created_at__gte=thirty_days_ago
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    resource_revenue_this_month = PaidResourcePayment.objects.filter(
        created_at__gte=thirty_days_ago
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    revenue_this_month = concours_revenue_this_month + resource_revenue_this_month
    
    # ============================================================
    # ✅ UPDATED: Revenue previous month (concours + resources)
    # ============================================================
    concours_revenue_prev_month = Payment.objects.filter(
        status='approved',
        created_at__gte=sixty_days_ago,
        created_at__lt=thirty_days_ago
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    resource_revenue_prev_month = PaidResourcePayment.objects.filter(
        created_at__gte=sixty_days_ago,
        created_at__lt=thirty_days_ago
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    revenue_prev_month = concours_revenue_prev_month + resource_revenue_prev_month
    
    # Revenue growth rate
    if revenue_prev_month > 0:
        revenue_growth = round(((float(revenue_this_month) - float(revenue_prev_month)) / float(revenue_prev_month)) * 100)
    else:
        revenue_growth = 100 if revenue_this_month > 0 else 0
    
    # ✅ NEW: Convert accumulated revenue (MRU) to USD using live rate
    mru_usd_rate = get_mru_to_usd_rate()
    total_revenue_usd = float(total_revenue) * mru_usd_rate
    
    # ============================================================
    # ✅ UPDATED: Revenue today (concours + resources)
    # ============================================================
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    
    concours_revenue_today = Payment.objects.filter(
        status='approved',
        created_at__gte=today_start
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    resource_revenue_today = PaidResourcePayment.objects.filter(
        created_at__gte=today_start
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    revenue_today = concours_revenue_today + resource_revenue_today
    
    # ============================================================
    # ✅ UPDATED: Paying vs Non-Paying Users
    # (users who paid for concours OR resources count as paying)
    # ============================================================
    concours_paying_user_ids = Payment.objects.filter(
        status='approved'
    ).values_list('user_id', flat=True).distinct()
    
    # NOTE: PaidResourcePayment has no direct user FK in the model
    # (it's admin-registered). So we only count concours payers.
    # If you later add a `user` FK to PaidResourcePayment, include it here.
    paying_user_ids = set(concours_paying_user_ids)
    
    paying_users_count = User.objects.filter(
        id__in=paying_user_ids,
        role='student'
    ).count()
    
    total_students = User.objects.filter(role='student').count()
    non_paying_users = max(0, total_students - paying_users_count)
    
    if total_students > 0:
        conversion_rate = round((paying_users_count / total_students) * 100)
    else:
        conversion_rate = 0
    
    if paying_users_count > 0:
        avg_revenue_per_user = float(total_revenue) / paying_users_count
    else:
        avg_revenue_per_user = 0
    
    # ============================================================
    # ✅ NEW STATS - Engagement Metrics
    # ============================================================
    users_with_attempts = QcmAttempt.objects.filter(
        status='completed'
    ).values_list('user_id', flat=True).distinct().count()
    
    total_completed_attempts = QcmAttempt.objects.filter(status='completed').count()
    total_in_progress_attempts = QcmAttempt.objects.filter(status='in_progress').count()
    
    avg_platform_score = QcmAttempt.objects.filter(
        status='completed'
    ).aggregate(avg=Avg('score'))['avg'] or 0
    
    # ============================================================
    # ✅ UPDATED: Payment Method Breakdown (includes resource payments)
    # ============================================================
    payment_methods_data = approved_payments.values('payment_method').annotate(
        count=Count('id'),
        total=Sum('amount')
    ).order_by('-count')
    
    payment_methods = []
    for pm in payment_methods_data:
        method_name = pm['payment_method'] or 'غير محدد'
        method_display = {
            'BANKILY': 'Bankily',
            'MASRIVI': 'Masrivi',
            'BIM': 'BIM Bank',
            'bankily': 'Bankily',
            'masrvi': 'Masrivi',
            'bim': 'BIM Bank',
        }.get(method_name, method_name)
        
        percentage = round((pm['count'] / total_approved_count) * 100) if total_approved_count > 0 else 0
        
        payment_methods.append({
            'name': method_display,
            'raw_name': method_name,
            'count': pm['count'],
            'total': pm['total'] or 0,
            'percentage': percentage,
        })
    
    # ============================================================
    # ✅ NEW STATS - Top Concours by Subscribers
    # ============================================================
    top_concours = Concours.objects.annotate(
        subscriber_count=Count('user_access', filter=Q(user_access__is_active=True))
    ).order_by('-subscriber_count')[:5]
    
    # ============================================================
    # ✅ NEW STATS - Recent Users (for the table)
    # ============================================================
    recent_users_list = User.objects.filter(
        role='student'
    ).order_by('-date_joined')[:5]
    
    # ============================================================
    # ✅ PAID RESOURCES BREAKDOWN (kept as-is for detail cards)
    # ============================================================
    paid_resource_total_count = PaidResourcePayment.objects.count()
    paid_resource_total_amount = resource_revenue
    paid_resource_month_amount = resource_revenue_this_month
    paid_resource_today_amount = resource_revenue_today

    top_paid_resources = (
        PaidResourcePayment.objects
        .values('resource__id', 'resource__title', 'resource__category')
        .annotate(
            sales_count=Count('id'),
            total_amount=Sum('amount'),
        )
        .order_by('-sales_count')[:5]
    )

    recent_paid_resource_payments = (
        PaidResourcePayment.objects
        .select_related('resource', 'registered_by')
        .order_by('-created_at')[:5]
    )
    
    # ============================================================
    # ✅ UPDATED: ACTIVITY FEED (includes resource payments)
    # ============================================================
    from django.utils.timesince import timesince as timesince_filter
    
    recent_activities = []
    
    # Get recent users
    recent_users = User.objects.order_by('-date_joined')[:3]
    for user in recent_users:
        recent_activities.append({
            'type': 'user',
            'icon': 'how_to_reg',
            'title': f'تسجيل جديد: {user.get_full_name() or user.username}',
            'subtitle': user.role == 'admin' and 'مدير' or 'طالب',
            'time': f'منذ {timesince_filter(user.date_joined)}'
        })
    
    # Get recent concours payments
    recent_payments = Payment.objects.filter(status='approved').order_by('-created_at')[:2]
    for payment in recent_payments:
        recent_activities.append({
            'type': 'payment',
            'icon': 'payments',
            'title': f'دفعة مؤكدة',
            'subtitle': f'{payment.user.get_full_name() or payment.user.username} - {payment.amount} MRU',
            'time': f'منذ {timesince_filter(payment.created_at)}'
        })
    
    # ✅ NEW: Get recent resource payments (as revenue activity)
    recent_resource_payments = PaidResourcePayment.objects.order_by('-created_at')[:2]
    for rp in recent_resource_payments:
        recent_activities.append({
            'type': 'payment',
            'icon': 'inventory_2',
            'title': f'دفعة مورد',
            'subtitle': f'{rp.resource.title} - {rp.amount} MRU',
            'time': f'منذ {timesince_filter(rp.created_at)}'
        })
    
    # Get recent errors/failed payments
    failed_payments = Payment.objects.filter(status='rejected').order_by('-created_at')[:2]
    for payment in failed_payments:
        recent_activities.append({
            'type': 'error',
            'icon': 'error',
            'title': 'فشل التحقق من الدفع',
            'subtitle': f'رقم العملية: {payment.transaction_reference or "غير محدد"}',
            'time': f'منذ {timesince_filter(payment.created_at)}'
        })
    
    # Sort by time (most recent first) and limit
    recent_activities = recent_activities[:6]
    
    # ============================================================
    # CONTEXT (ALL OLD + NEW)
    # ============================================================
    context = {
        # --- EXISTING (UNCHANGED) ---
        'total_users': total_users,
        'active_users': active_users,
        'active_percent': active_percent,
        'total_concours': total_concours,
        'pending_payments': pending_payments,
        'total_revenue': int(total_revenue),          # ✅ NOW includes resource revenue
        'user_growth': user_growth,
        'recent_activities': recent_activities,
        'notification_count': pending_payments,
        
        # --- NEW: User growth ---
        'new_users_week': new_users_week,
        'new_users_month': new_users_month,
        'real_user_growth': real_user_growth,
        
        # --- NEW: Payment metrics ---
        'total_approved_count': total_approved_count,
        'total_rejected_count': total_rejected_count,
        'total_pending_count': total_pending_count,
        'total_payments_count': total_payments_count,
        'payment_approval_rate': payment_approval_rate,
        'revenue_this_month': int(revenue_this_month),   # ✅ includes resource revenue
        'revenue_prev_month': int(revenue_prev_month),   # ✅ includes resource revenue
        'revenue_growth': revenue_growth,
        'revenue_today': int(revenue_today),             # ✅ includes resource revenue
        
        # --- NEW: Paying / Non-paying ---
        'paying_users_count': paying_users_count,
        'non_paying_users': non_paying_users,
        'total_students': total_students,
        'conversion_rate': conversion_rate,
        'avg_revenue_per_user': int(avg_revenue_per_user),  # ✅ uses combined revenue
        
        # --- NEW: Accumulated revenue in USD ---
        'total_revenue_usd': round(total_revenue_usd, 2),   # ✅ includes resource revenue
        'mru_usd_rate': round(mru_usd_rate, 6),
        
        # --- NEW: Engagement ---
        'users_with_attempts': users_with_attempts,
        'total_completed_attempts': total_completed_attempts,
        'total_in_progress_attempts': total_in_progress_attempts,
        'avg_platform_score': int(avg_platform_score),
        
        # --- NEW: Payment method breakdown ---
        'payment_methods': payment_methods,
        
        # --- NEW: Top concours ---
        'top_concours': top_concours,
        
        # --- NEW: Recent users table ---
        'recent_users_list': recent_users_list,
        
        # --- ✅ Paid Resource stats (detail cards only) ---
        'paid_resource_total_count': paid_resource_total_count,
        'paid_resource_total_amount': int(paid_resource_total_amount),
        'paid_resource_month_amount': int(paid_resource_month_amount),
        'paid_resource_today_amount': int(paid_resource_today_amount),
        'top_paid_resources': top_paid_resources,
        'recent_paid_resource_payments': recent_paid_resource_payments,
    }
    
    return render(request, 'admin/admin_dashboard.html', context)
@login_required
def explore_concours_view(request):
    """Explore all concours"""
    # Get all concours
    concours_list = Concours.objects.all().order_by('-created_at')
    
    # Get user's accessed concours IDs
    my_concours_ids = ConcoursAccess.objects.filter(
        user=request.user,
        is_active=True
    ).values_list('concours_id', flat=True)
    
    # Stats
    total_concours = concours_list.count()
    open_concours = concours_list.filter(status='open').count()
    my_concours_count = len(my_concours_ids)
    
    context = {
        'concours_list': concours_list,
        'my_concours_ids': list(my_concours_ids),
        'total_concours': total_concours,
        'open_concours': open_concours,
        'my_concours_count': my_concours_count,
    }
    
    return render(request, 'core/explore_concours_studentdashbaord.html', context)
# Add or update in core/views.py

# core/views.py - Update the payment function

# core/views.py  (payment-related section — full rewrite)

# ============================================================
# IMPORTS (add these at the top if not present)
# ============================================================
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.db import transaction as db_transaction
from django.db.models import Q
from django.utils import timezone
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404

# ============================================================
# SPECIALITY PRICING (per duration)
# ============================================================
SPECIALITY_PRICING = {
    1: Decimal('500.00'),   # 1 month
    4: Decimal('700.00'),   # 4 months (semester)
}

# ============================================================
# HELPERS
# ============================================================
def _is_admin(user):
    """True if user is staff/superuser/admin role."""
    return (
        user.is_authenticated
        and (user.is_staff or user.is_superuser or getattr(user, 'role', '') == 'admin')
    )


def _has_active_access(user, concours):
    """True if user has a non-expired active access to a concours."""
    return ConcoursAccess.objects.filter(
        user=user,
        concours=concours,
        is_active=True,
    ).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
    ).exists()


def _grant_speciality_access(user, speciality_concours, duration_months, granted_by):
    """
    Grant/extend access to ALL concours in a speciality.
    If the user already has active access to a concours,
    the new duration is ADDED on top of the remaining time.
    Returns the number of concours granted.
    """
    now = timezone.now()
    duration = timedelta(days=duration_months * 30)
    count = 0

    for c in speciality_concours:
        existing = ConcoursAccess.objects.filter(user=user, concours=c).first()

        # Extend from current expiry if still active, otherwise start fresh
        if (
            existing
            and existing.is_active
            and existing.expires_at
            and existing.expires_at > now
        ):
            new_expires = existing.expires_at + duration
        else:
            new_expires = now + duration

        ConcoursAccess.objects.update_or_create(
            user=user,
            concours=c,
            defaults={
                'is_active': True,
                'granted_by': granted_by,
                'expires_at': new_expires,
            },
        )
        count += 1

    return count


# ============================================================
# STUDENT-FACING PAYMENT (existing — kept, with expires_at check)
# ============================================================
@login_required
def payment(request, concours_id=None):
    """Payment page - handles both GET with concours_id and POST"""

    if concours_id is None:
        concours_id = request.GET.get('concours_id') or request.POST.get('concours_id')

    if concours_id:
        try:
            concours = Concours.objects.get(id=concours_id, status='open')
        except Concours.DoesNotExist:
            messages.error(request, 'المسابقة غير موجودة أو غير متاحة.')
            return redirect('dashboard')
    else:
        concours = Concours.objects.filter(status='open').first()
        if not concours:
            messages.error(request, 'لا توجد مسابقات متاحة حالياً.')
            return redirect('dashboard')

    # ✅ UPDATED: now respects expires_at (expired access does NOT block re-payment)
    if _has_active_access(request.user, concours):
        messages.info(request, f'لديك بالفعل وصول إلى {concours.name}.')
        return redirect('competition_detail', id=concours.id)

    payment_methods = [
        {'id': 'bankily', 'name': 'Bankily', 'icon': 'account_balance',
         'logo': 'https://res.cloudinary.com/dobbzalqp/image/upload/v1784469744/rdhnjzqxyp4qmqsm40ck.png',
         'account_number': '31708835', 'account_name': 'مؤسسة ناجح التعليمية',
         'description': 'تحويل عبر تطبيق Bankily'},
        {'id': 'masrvi', 'name': 'Masrvi', 'icon': 'payments',
         'logo': 'https://res.cloudinary.com/dobbzalqp/image/upload/v1784469739/wftfghzhkm16ndfcpuud.avif',
         'account_number': '31708835', 'account_name': 'مؤسسة ناجح التعليمية',
         'description': 'تحويل عبر خدمة Masrvi'},
        {'id': 'bim', 'name': 'BIM Bank', 'icon': 'account_balance',
         'logo': 'https://res.cloudinary.com/dobbzalqp/image/upload/v1784469733/ay8ln66pk15asfkvp28h.jpg',
         'account_number': '31708835', 'account_name': 'مؤسسة ناجح التعليمية',
         'description': 'تحويل بنكي عبر BIM'},
        {'id': 'sedad', 'name': 'Sedad', 'icon': 'payments',
         'logo': 'https://res.cloudinary.com/dobbzalqp/image/upload/v1789464497/yau8yruich0sebr18qax.jpg',
         'account_number': '41882214', 'account_name': 'مؤسسة ناجح التعليمية',
         'description': 'تحويل عبر خدمة Sedad'},
    ]

    if request.method == 'POST':
        payment_method = request.POST.get('payment_method')
        if not payment_method:
            messages.error(request, 'الرجاء اختيار طريقة الدفع.')
            return redirect('payment', concours_id=concours.id)

        try:
            Payment.objects.create(
                user=request.user,
                concours=concours,
                amount=concours.price,
                status='pending',
                payment_method=payment_method,
                notes=f'تم إنشاء طلب الدفع عبر {payment_method}',
            )
            messages.success(request, '✅ تم إنشاء طلب الدفع بنجاح! يرجى إرسال الإيصال عبر واتساب.')
            return redirect('payment', concours_id=concours.id)
        except Exception as e:
            messages.error(request, f'حدث خطأ: {str(e)}')

    whatsapp_number = '22231708835'
    user_full_name = request.user.get_full_name() or request.user.username
    user_phone = request.user.phone_number or 'غير محدد'
    whatsapp_message = (
        f'مرحباً، أود تفعيل اشتراكي في مسابقة {concours.name}.\n'
        f'👤 الاسم: {user_full_name}\n'
        f'📞 رقم الهاتف: {user_phone}\n'
        f'💰 المبلغ: {concours.price} أوقية جديدة.\n'
        f'مرفق إيصال الدفع.'
    )

    context = {
        'concours': concours,
        'payment_methods': payment_methods,
        'whatsapp_number': whatsapp_number,
        'whatsapp_message': whatsapp_message,
        'current_step': 2,
    }
    return render(request, 'core/payment.html', context)


# ============================================================
# ADMIN: LIST PAYMENTS  (template needs `concours` as queryset)
# ============================================================
@login_required
def admin_payments(request):
    if not _is_admin(request.user):
        messages.error(request, 'ليس لديك صلاحية.')
        return redirect('dashboard')

    # The admin template regroups by concours_type to build the speciality dropdown
    concours_qs = Concours.objects.filter(status='open').order_by('concours_type', 'name')
    recent_payments = (
        Payment.objects.select_related('user', 'concours')
        .order_by('-created_at')[:50]
    )

    today = timezone.now().date()
    stats = {
        'total_credits_sold': Payment.objects.filter(status='approved').count(),
        'total_users_with_credits': ConcoursAccess.objects.filter(is_active=True).values('user').distinct().count(),
        'today_orders': Payment.objects.filter(created_at__date=today).count(),
        'total_payments': Payment.objects.filter(status='approved').count(),
    }

    return render(request, 'admin/admin_payments.html', {
        'concours': concours_qs,          # ← required by template
        'recent_payments': recent_payments,
        'stats': stats,
    })


# ============================================================
# ADMIN: CREATE PAYMENT  (subject  OR  speciality)
# ============================================================
@login_required
def admin_payment_create(request):
    """
    Handles POST from both tabs of the admin payment template:
      - access_type=subject     → grant ONE concours (existing behaviour)
      - access_type=speciality  → grant ALL concours of a concours_type
    Creates an approved Payment + ConcoursAccess rows atomically.
    """
    if not _is_admin(request.user):
        messages.error(request, 'ليس لديك صلاحية.')
        return redirect('dashboard')

    if request.method != 'POST':
        return redirect('admin_payments')

    # ---- common fields ----
    access_type = (request.POST.get('access_type') or 'subject').strip()
    user_id = request.POST.get('user_id')
    amount_raw = request.POST.get('amount')
    payment_method = request.POST.get('payment_method', 'BANKILY')
    screenshot_url = (request.POST.get('screenshot_url') or '').strip()
    transaction_reference = (request.POST.get('transaction_reference') or '').strip()
    notes = (request.POST.get('notes') or '').strip()

    # ---- validate user ----
    if not user_id:
        messages.error(request, 'يرجى اختيار مستخدم.')
        return redirect('admin_payments')
    try:
        target_user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        messages.error(request, 'المستخدم غير موجود.')
        return redirect('admin_payments')

    # ---- validate amount ----
    try:
        amount = Decimal(amount_raw)
        if amount <= 0:
            raise InvalidOperation
    except (InvalidOperation, TypeError, ValueError):
        messages.error(request, 'المبلغ غير صالح.')
        return redirect('admin_payments')

    # ---- validate screenshot ----
    if not screenshot_url:
        messages.error(request, 'يرجى رفع إيصال الدفع.')
        return redirect('admin_payments')

    # ============================================================
    # SPECIALITY ACCESS
    # ============================================================
    if access_type == 'speciality':
        speciality_name = (request.POST.get('speciality_name') or '').strip()
        duration_raw = request.POST.get('duration_months', '1')

        if not speciality_name:
            messages.error(request, 'يرجى اختيار التخصص.')
            return redirect('admin_payments')

        try:
            duration_months = int(duration_raw)
        except (TypeError, ValueError):
            duration_months = 1

        if duration_months not in SPECIALITY_PRICING:
            messages.error(request, 'مدة الوصول غير صالحة (اختر 1 أو 4 أشهر).')
            return redirect('admin_payments')

        # Enforce expected price server-side (prevents tampering)
        expected_price = SPECIALITY_PRICING[duration_months]
        if amount != expected_price:
            amount = expected_price

        # All open concours of this speciality
        speciality_concours = Concours.objects.filter(
            concours_type=speciality_name,
            status='open',
        )
        if not speciality_concours.exists():
            messages.error(request, f'لا توجد مواد في التخصص "{speciality_name}".')
            return redirect('admin_payments')

        # Payment.concours is required → link to the first concours of the speciality
        primary_concours = speciality_concours.first()

        try:
            with db_transaction.atomic():
                Payment.objects.create(
                    user=target_user,
                    concours=primary_concours,
                    amount=amount,
                    status='approved',
                    payment_method=payment_method,
                    transaction_reference=transaction_reference,
                    notes=(
                        f'🎓 اشتراك تخصص: {speciality_name} | '
                        f'المدة: {duration_months} شهر | '
                        f'عدد المواد: {speciality_concours.count()}'
                        + (f' | {notes}' if notes else '')
                    ),
                    reviewed_by=request.user,
                    reviewed_at=timezone.now(),
                )

                granted_count = _grant_speciality_access(
                    user=target_user,
                    speciality_concours=speciality_concours,
                    duration_months=duration_months,
                    granted_by=request.user,
                )

            messages.success(
                request,
                f'✅ تم منح وصول كامل للتخصص «{speciality_name}» '
                f'({granted_count} مادة) للمستخدم '
                f'«{target_user.get_full_name() or target_user.username}» '
                f'لمدة {duration_months} شهر.'
            )
        except Exception as e:
            messages.error(request, f'حدث خطأ: {str(e)}')

        return redirect('admin_payments')

    # ============================================================
    # SUBJECT ACCESS (existing behaviour — untouched)
    # ============================================================
    concours_id = request.POST.get('concours')
    price_type = request.POST.get('price_type', 'full')
    discount_applied = request.POST.get('discount_applied', '0') == '1'

    if not concours_id:
        messages.error(request, 'يرجى اختيار المادة.')
        return redirect('admin_payments')
    try:
        concours = Concours.objects.get(id=concours_id)
    except Concours.DoesNotExist:
        messages.error(request, 'المادة غير موجودة.')
        return redirect('admin_payments')

    try:
        with db_transaction.atomic():
            Payment.objects.create(
                user=target_user,
                concours=concours,
                amount=amount,
                status='approved',
                payment_method=payment_method,
                transaction_reference=transaction_reference,
                notes=(
                    f'نوع السعر: {price_type}'
                    + (' | خصم 50%' if discount_applied else '')
                    + (f' | {notes}' if notes else '')
                ),
                reviewed_by=request.user,
                reviewed_at=timezone.now(),
            )

            ConcoursAccess.objects.update_or_create(
                user=target_user,
                concours=concours,
                defaults={
                    'is_active': True,
                    'granted_by': request.user,
                    'expires_at': None,   # subject access = permanent
                },
            )

        messages.success(
            request,
            f'✅ تم منح وصول للمادة «{concours.name}» للمستخدم '
            f'«{target_user.get_full_name() or target_user.username}».'
        )
    except Exception as e:
        messages.error(request, f'حدث خطأ: {str(e)}')

    return redirect('admin_payments')
# core/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import IntegrityError
from django.db.models import Avg, Count, Q, Sum
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from .forms import (
    CustomUserCreationForm, CustomAuthenticationForm,
    ConcoursForm, QuestionForm, ChoiceForm, ResourceForm
)
from .models import (
    User, Concours, ConcoursAccess, QcmAttempt, Payment,
    Question, Choice, Resource, UserAnswer, QcmFeedback
)
import json

# Keep existing views (home, signup_view, login_view, logout_view, dashboard, admin_dashboard, qcm, qcm_feedback, competition_detail, ai_helper, payment)...

# =========================================================
# ADMIN CONCOURS MANAGEMENT VIEWS
# =========================================================

@login_required
def admin_concours_list(request):
    """Admin - List all competitions"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    # Get all concours with stats
    concours_list = Concours.objects.all().annotate(
        subscriber_count=Count('user_access', filter=Q(user_access__is_active=True)),
    ).order_by('-created_at')
    
    # Get counts for filters
    total_concours = concours_list.count()
    open_concours = concours_list.filter(status='open').count()
    closed_concours = concours_list.filter(status='closed').count()
    draft_concours = concours_list.filter(status='draft').count()
    upcoming_concours = concours_list.filter(
        status='open',
        created_at__gte=timezone.now() - timezone.timedelta(days=7)
    ).count()
    
    # Filter by status
    status_filter = request.GET.get('status', '')
    if status_filter:
        concours_list = concours_list.filter(status=status_filter)
    
    # Filter by search
    search_query = request.GET.get('q', '')
    if search_query:
        concours_list = concours_list.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(concours_type__icontains=search_query)
        )
    
    # Sort
    sort_by = request.GET.get('sort', '-created_at')
    concours_list = concours_list.order_by(sort_by)
    
    context = {
        'concours_list': concours_list,
        'total_concours': total_concours,
        'open_concours': open_concours,
        'closed_concours': closed_concours,
        'draft_concours': draft_concours,
        'upcoming_concours': upcoming_concours,
        'status_filter': status_filter,
        'search_query': search_query,
        'sort_by': sort_by,
    }
    
    return render(request, 'admin/concours_list.html', context)


@login_required
def admin_concours_create(request):
    """Admin - Create new competition"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = ConcoursForm(request.POST)
        if form.is_valid():
            concours = form.save(commit=False)
            concours.created_by = request.user
            concours.save()
            messages.success(request, '✅ تم إنشاء المسابقة بنجاح!')
            return redirect('admin_concours_questions', concours_id=concours.id)
    else:
        form = ConcoursForm()
    
    return render(request, 'admin/concours_form.html', {
        'form': form,
        'title': 'إضافة مسابقة جديدة',
        'submit_text': 'إنشاء المسابقة'
    })


@login_required
def admin_concours_edit(request, concours_id):
    """Admin - Edit competition"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    concours = get_object_or_404(Concours, id=concours_id)
    
    if request.method == 'POST':
        form = ConcoursForm(request.POST, instance=concours)
        if form.is_valid():
            form.save()
            messages.success(request, '✅ تم تحديث المسابقة بنجاح!')
            return redirect('admin_concours_questions', concours_id=concours.id)
    else:
        form = ConcoursForm(instance=concours)
    
    return render(request, 'admin/concours_form.html', {
        'form': form,
        'title': f'تعديل: {concours.name}',
        'submit_text': 'حفظ التغييرات',
        'concours': concours
    })


@login_required
def admin_concours_delete(request, concours_id):
    """Admin - Delete competition"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    concours = get_object_or_404(Concours, id=concours_id)
    
    if request.method == 'POST':
        concours.delete()
        messages.success(request, '🗑️ تم حذف المسابقة بنجاح!')
        return redirect('admin_concours_list')
    
    return render(request, 'admin/concours_confirm_delete.html', {'concours': concours})


@login_required
def admin_concours_toggle_status(request, concours_id):
    """Admin - Toggle competition status (open <-> closed, and draft -> open)"""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    concours = get_object_or_404(Concours, id=concours_id)
    new_status = request.POST.get('status', '').strip()
    
    # Accept any of the 3 valid statuses
    valid_statuses = [s[0] for s in Concours.STATUS_CHOICES]  # ['open', 'closed', 'draft']
    if new_status not in valid_statuses:
        return JsonResponse({'error': f'Invalid status: {new_status}'}, status=400)
    
    try:
        concours.status = new_status
        concours.save(update_fields=['status', 'updated_at'])
        return JsonResponse({
            'success': True,
            'status': concours.status,
            'name': concours.name,
            'message': f'تم تحديث حالة "{concours.name}" إلى {new_status}'
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

# =========================================================
# ADMIN QUESTIONS MANAGEMENT
# =========================================================

@login_required
def admin_concours_questions(request, concours_id):
    """Admin - Manage questions for a competition"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    concours = get_object_or_404(Concours, id=concours_id)
    questions = concours.questions.all().prefetch_related('choices')
    
    context = {
        'concours': concours,
        'questions': questions,
        'total_questions': questions.count(),
        'total_points': sum(q.points for q in questions),
    }
    
    return render(request, 'admin/concours_questions.html', context)


@login_required
def admin_question_create(request, concours_id):
    """Admin - Create new question"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    concours = get_object_or_404(Concours, id=concours_id)
    
    if request.method == 'POST':
        form = QuestionForm(request.POST)
        if form.is_valid():
            question = form.save(commit=False)
            question.concours = concours
            question.save()
            
            # Handle choices
            choice_texts = request.POST.getlist('choice_text[]')
            choice_correct = request.POST.getlist('choice_correct[]')
            
            for i, text in enumerate(choice_texts):
                if text.strip():
                    Choice.objects.create(
                        question=question,
                        text=text.strip(),
                        is_correct=str(i) in choice_correct,
                        order=i
                    )
            
            messages.success(request, '✅ تم إضافة السؤال بنجاح!')
            
            if request.POST.get('save_and_add_another'):
                return redirect('admin_question_create', concours_id=concours.id)
            return redirect('admin_concours_questions', concours_id=concours.id)
    else:
        form = QuestionForm(initial={'order': concours.questions.count()})
    
    return render(request, 'admin/question_form.html', {
        'form': form,
        'concours': concours,
        'title': 'إضافة سؤال جديد'
    })


@login_required
def admin_concours_edit(request, concours_id):
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    concours = get_object_or_404(Concours, id=concours_id)
    
    if request.method == 'POST':
        form = ConcoursForm(request.POST, instance=concours)
        if form.is_valid():
            form.save()
            messages.success(request, f'✅ تم تحديث "{concours.name}" بنجاح!')
            return redirect('admin_concours_list')   # ← back to the list
    else:
        form = ConcoursForm(instance=concours)
    
    return render(request, 'admin/concours_form.html', {
        'form': form,
        'title': f'تعديل: {concours.name}',
        'submit_text': 'حفظ التغييرات',
        'concours': concours
    })

@login_required
def admin_question_edit(request, question_id):
    """Admin - Edit question"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    question = get_object_or_404(Question, id=question_id)
    
    if request.method == 'POST':
        form = QuestionForm(request.POST, instance=question)
        if form.is_valid():
            question = form.save()
            
            # Update choices - delete old and create new
            question.choices.all().delete()
            choice_texts = request.POST.getlist('choice_text[]')
            choice_correct = request.POST.getlist('choice_correct[]')
            
            for i, text in enumerate(choice_texts):
                if text.strip():
                    Choice.objects.create(
                        question=question,
                        text=text.strip(),
                        is_correct=str(i) in choice_correct,
                        order=i
                    )
            
            messages.success(request, '✅ تم تحديث السؤال بنجاح!')
            return redirect('admin_concours_questions', concours_id=question.concours.id)
    else:
        form = QuestionForm(instance=question)
    
    # Get existing choices
    choices = question.choices.all()
    
    return render(request, 'admin/question_form.html', {
        'form': form,
        'concours': question.concours,
        'question': question,
        'choices': choices,
        'title': 'تعديل السؤال'
    })
@login_required
def admin_question_delete(request, question_id):
    """Admin - Delete question"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    question = get_object_or_404(Question, id=question_id)
    concours_id = question.concours.id
    
    if request.method == 'POST':
        question.delete()
        messages.success(request, '🗑️ تم حذف السؤال بنجاح!')
        return redirect('admin_concours_questions', concours_id=concours_id)
    
    return render(request, 'admin/question_confirm_delete.html', {'question': question})


# =========================================================
# ADMIN RESOURCES MANAGEMENT
# =========================================================

@login_required
def admin_concours_resources(request, concours_id):
    """Admin - Manage resources for a competition"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    concours = get_object_or_404(Concours, id=concours_id)
    resources = concours.resources.all()
    
    return render(request, 'admin/concours_resources.html', {
        'concours': concours,
        'resources': resources,
    })


@login_required
def admin_resource_create(request, concours_id):
    """Admin - Create new resource"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    concours = get_object_or_404(Concours, id=concours_id)
    
    if request.method == 'POST':
        form = ResourceForm(request.POST, request.FILES)
        if form.is_valid():
            resource = form.save(commit=False)
            resource.concours = concours
            resource.save()
            messages.success(request, '✅ تم إضافة المصدر بنجاح!')
            return redirect('admin_concours_resources', concours_id=concours.id)
    else:
        form = ResourceForm()
    
    return render(request, 'admin/resource_form.html', {
        'form': form,
        'concours': concours,
        'title': 'إضافة مصدر جديد'
    })


@login_required
def admin_resource_edit(request, resource_id):
    """Admin - Edit resource"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    resource = get_object_or_404(Resource, id=resource_id)
    
    if request.method == 'POST':
        form = ResourceForm(request.POST, request.FILES, instance=resource)
        if form.is_valid():
            form.save()
            messages.success(request, '✅ تم تحديث المصدر بنجاح!')
            return redirect('admin_concours_resources', concours_id=resource.concours.id)
    else:
        form = ResourceForm(instance=resource)
    
    return render(request, 'admin/resource_form.html', {
        'form': form,
        'concours': resource.concours,
        'resource': resource,
        'title': 'تعديل المصدر'
    })


@login_required
def admin_resource_delete(request, resource_id):
    """Admin - Delete resource"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    resource = get_object_or_404(Resource, id=resource_id)
    concours_id = resource.concours.id
    
    if request.method == 'POST':
        resource.delete()
        messages.success(request, '🗑️ تم حذف المصدر بنجاح!')
        return redirect('admin_concours_resources', concours_id=concours_id)
    
    return render(request, 'admin/resource_confirm_delete.html', {'resource': resource})


# =========================================================
# ADMIN CONCOURS STATS / ANALYTICS
# =========================================================

@login_required
def admin_concours_stats(request, concours_id):
    """Admin - View competition statistics"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    concours = get_object_or_404(Concours, id=concours_id)
    
    # Get all attempts
    attempts = QcmAttempt.objects.filter(concours=concours)
    completed_attempts = attempts.filter(status='completed')
    
    # Calculate stats
    total_attempts = attempts.count()
    completed_count = completed_attempts.count()
    in_progress_count = attempts.filter(status='in_progress').count()
    expired_count = attempts.filter(status='expired').count()
    
    # Score stats
    avg_score = completed_attempts.aggregate(Avg('score'))['score__avg'] or 0
    avg_percentage = round((avg_score / concours.questions.aggregate(Sum('points'))['points__sum'] * 100) if concours.questions.exists() else 0)
    
    # Accuracy stats
    total_answers = UserAnswer.objects.filter(attempt__concours=concours).count()
    correct_answers = UserAnswer.objects.filter(attempt__concours=concours, is_correct=True).count()
    accuracy = round((correct_answers / total_answers * 100) if total_answers > 0 else 0)
    
    # User stats
    total_subscribers = ConcoursAccess.objects.filter(concours=concours, is_active=True).count()
    unique_participants = attempts.values('user').distinct().count()
    
    # Payment/revenue stats
    total_revenue = Payment.objects.filter(concours=concours, status='approved').aggregate(Sum('amount'))['amount__sum'] or 0
    pending_payments = Payment.objects.filter(concours=concours, status='pending').count()
    
    # Recent attempts
    recent_attempts = completed_attempts.select_related('user').order_by('-completed_at')[:10]
    
    context = {
        'concours': concours,
        'total_attempts': total_attempts,
        'completed_count': completed_count,
        'in_progress_count': in_progress_count,
        'expired_count': expired_count,
        'avg_score': int(avg_score),
        'avg_percentage': avg_percentage,
        'accuracy': accuracy,
        'total_answers': total_answers,
        'correct_answers': correct_answers,
        'total_subscribers': total_subscribers,
        'unique_participants': unique_participants,
        'total_revenue': int(total_revenue),
        'pending_payments': pending_payments,
        'recent_attempts': recent_attempts,
    }
    
    return render(request, 'admin/concours_stats.html', context)
# core/views.py (append to existing file)

# =========================================================
# ADMIN USER MANAGEMENT VIEWS
# =========================================================

@login_required
def admin_user_list(request):
    """Admin - List all users with filtering and pagination"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    users = User.objects.all().order_by('-date_joined')
    
    # Filtering
    search_query = request.GET.get('q', '')
    status_filter = request.GET.get('status', '')
    role_filter = request.GET.get('role', '')
    
    if search_query:
        users = users.filter(
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(username__icontains=search_query) |
            Q(phone_number__icontains=search_query) |
            Q(email__icontains=search_query)
        )
    
    if status_filter == 'active':
        users = users.filter(is_active=True)
    elif status_filter == 'inactive':
        users = users.filter(is_active=False)
    
    if role_filter:
        users = users.filter(role=role_filter)
    
    # Pagination
    from django.core.paginator import Paginator
    paginator = Paginator(users, 10)  # 10 users per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Stats
    total_users = User.objects.count()
    active_users = User.objects.filter(is_active=True).count()
    student_users = User.objects.filter(role='student').count()
    admin_users = User.objects.filter(role='admin').count()
    
    context = {
        'users': page_obj,
        'page_obj': page_obj,
        'total_users': total_users,
        'active_users': active_users,
        'student_users': student_users,
        'admin_users': admin_users,
        'search_query': search_query,
        'status_filter': status_filter,
        'role_filter': role_filter,
    }
    
    return render(request, 'admin/user_list.html', context)


@login_required
def admin_user_create(request):
    """Admin - Create new user"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = AdminUserForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'✅ تم إنشاء المستخدم {user.get_full_name()} بنجاح!')
            return redirect('admin_user_list')
    else:
        form = AdminUserForm()
    
    return render(request, 'admin/user_form.html', {
        'form': form,
        'title': 'إضافة مستخدم جديد',
        'submit_text': 'إنشاء المستخدم'
    })


@login_required
def admin_user_edit(request, user_id):
    """Admin - Edit user"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    user = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        form = AdminUserForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, '✅ تم تحديث بيانات المستخدم بنجاح!')
            return redirect('admin_user_list')
    else:
        form = AdminUserForm(instance=user)
    
    return render(request, 'admin/user_form.html', {
        'form': form,
        'title': f'تعديل: {user.get_full_name() or user.username}',
        'submit_text': 'حفظ التغييرات',
        'user': user
    })


@login_required
def admin_user_delete(request, user_id):
    """Admin - Delete user"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    user = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        user.delete()
        messages.success(request, '🗑️ تم حذف المستخدم بنجاح!')
        return redirect('admin_user_list')
    
    return render(request, 'admin/user_confirm_delete.html', {'user': user})


@login_required
def admin_user_toggle_status(request, user_id):
    """Admin - Toggle user active status"""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    if request.method == 'POST':
        user = get_object_or_404(User, id=user_id)
        user.is_active = not user.is_active
        user.save()
        return JsonResponse({
            'success': True,
            'is_active': user.is_active,
            'message': f'تم {"تفعيل" if user.is_active else "إيقاف"} المستخدم {user.get_full_name()}'
        })
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@login_required
def admin_user_detail(request, user_id):
    """Admin - View user details and statistics"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    user = get_object_or_404(User, id=user_id)
    
    # Get user stats
    user_attempts = QcmAttempt.objects.filter(user=user)
    completed_attempts = user_attempts.filter(status='completed')
    
    total_attempts = user_attempts.count()
    completed_count = completed_attempts.count()
    avg_score = completed_attempts.aggregate(Avg('score'))['score__avg'] or 0
    
    # Payment stats
    total_payments = Payment.objects.filter(user=user, status='approved').aggregate(Sum('amount'))['amount__sum'] or 0
    
    # Access stats
    user_accesses = ConcoursAccess.objects.filter(user=user, is_active=True).count()
    
    # Recent attempts
    recent_attempts = completed_attempts.select_related('concours').order_by('-completed_at')[:5]
    
    context = {
        'user': user,
        'total_attempts': total_attempts,
        'completed_count': completed_count,
        'avg_score': int(avg_score),
        'total_payments': int(total_payments),
        'user_accesses': user_accesses,
        'recent_attempts': recent_attempts,
    }
    
    return render(request, 'admin/user_detail.html', context)


@login_required
def admin_user_toggle_role(request, user_id):
    """Admin - Toggle user role between student and admin"""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    if request.method == 'POST':
        user = get_object_or_404(User, id=user_id)
        user.role = 'admin' if user.role == 'student' else 'student'
        user.save()
        return JsonResponse({
            'success': True,
            'role': user.role,
            'message': f'تم تغيير دور المستخدم إلى {"مشرف" if user.role == "admin" else "طالب"}'
        })
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)
# core/views.py (append to existing file)


@login_required
def api_user_search(request):
    """API endpoint for searching users"""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    query = request.GET.get('q', '')
    users = User.objects.filter(
        Q(first_name__icontains=query) |
        Q(last_name__icontains=query) |
        Q(username__icontains=query) |
        Q(phone_number__icontains=query)
    ).filter(role='student')[:10]
    
    results = []
    for user in users:
        results.append({
            'id': user.id,
            'name': user.get_full_name(),
            'phone': user.phone_number,
            'email': user.email
        })
    
    return JsonResponse({'users': results})
# =========================================================
# ADMIN PAYMENT MANAGEMENT VIEWS
# =========================================================

# core/views.py - Add/update these functions

@login_required
def admin_payment_list(request):
    """Admin - List all payments with filtering and pagination"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    payments = Payment.objects.all().select_related('user', 'concours').order_by('-created_at')
    
    # Filtering
    search_query = request.GET.get('q', '')
    status_filter = request.GET.get('status', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    
    if search_query:
        payments = payments.filter(
            Q(user__first_name__icontains=search_query) |
            Q(user__last_name__icontains=search_query) |
            Q(user__username__icontains=search_query) |
            Q(user__phone_number__icontains=search_query) |
            Q(transaction_reference__icontains=search_query) |
            Q(concours__name__icontains=search_query)
        )
    
    if status_filter:
        payments = payments.filter(status=status_filter)
    
    if date_from:
        payments = payments.filter(created_at__date__gte=date_from)
    
    if date_to:
        payments = payments.filter(created_at__date__lte=date_to)
    
    # Pagination
    from django.core.paginator import Paginator
    paginator = Paginator(payments, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Stats
    total_payments = Payment.objects.filter(status='approved').count()
    pending_payments = Payment.objects.filter(status='pending').count()
    rejected_payments = Payment.objects.filter(status='rejected').count()
    
    total_revenue = Payment.objects.filter(
        status='approved'
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    today_revenue = Payment.objects.filter(
        status='approved',
        created_at__date=timezone.now().date()
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    # Recent payments for the table
    recent_payments = Payment.objects.select_related('user', 'concours').order_by('-created_at')[:10]
    
    # Stats for the payment page
    stats = {
        'total_credits_sold': total_revenue,
        'total_users_with_credits': User.objects.filter(role='student').count(),
        'today_orders': Payment.objects.filter(created_at__date=timezone.now().date()).count(),
        'total_payments': total_payments,
    }
    
    # Get open concours for the form
    concours = Concours.objects.filter(status='open')
    
    context = {
        'payments': page_obj,
        'page_obj': page_obj,
        'recent_payments': recent_payments,
        'total_payments': total_payments,
        'pending_payments': pending_payments,
        'rejected_payments': rejected_payments,
        'total_revenue': total_revenue,
        'today_revenue': today_revenue,
        'search_query': search_query,
        'status_filter': status_filter,
        'date_from': date_from,
        'date_to': date_to,
        'notification_count': pending_payments,
        'stats': stats,
        'concours': concours,
    }
    
    return render(request, 'admin/admin_payment.html', context)



@login_required
def admin_payment_edit(request, payment_id):
    """Admin - Edit payment"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    payment = get_object_or_404(Payment, id=payment_id)
    
    if request.method == 'POST':
        form = PaymentForm(request.POST, instance=payment)
        if form.is_valid():
            payment = form.save(commit=False)
            payment.reviewed_by = request.user
            payment.reviewed_at = timezone.now()
            payment.save()
            
            # Handle status change
            if payment.status == 'approved':
                # Grant access
                ConcoursAccess.objects.update_or_create(
                    user=payment.user,
                    concours=payment.concours,
                    defaults={
                        'granted_by': request.user,
                        'is_active': True,
                        'expires_at': None
                    }
                )
            elif payment.status == 'rejected':
                # Revoke access if exists
                ConcoursAccess.objects.filter(
                    user=payment.user,
                    concours=payment.concours
                ).update(is_active=False)
            
            # Handle screenshot upload if present
            screenshot_file = request.FILES.get('screenshot')
            if screenshot_file:
                upload_result = upload_to_cloudinary(screenshot_file, folder='payments')
                if upload_result:
                    payment.notes = f"{payment.notes}\n📷 إيصال: {upload_result['url']}" if payment.notes else f"📷 إيصال: {upload_result['url']}"
                    payment.save()
            
            messages.success(request, '✅ تم تحديث الدفعة بنجاح!')
            return redirect('admin_payment_list')
    else:
        form = PaymentForm(instance=payment)
    
    return render(request, 'admin/payment_form.html', {
        'form': form,
        'payment': payment,
        'title': f'تعديل دفعة: {payment.user.get_full_name()}',
        'submit_text': 'حفظ التغييرات'
    })


@login_required
def admin_payment_delete(request, payment_id):
    """Admin - Delete payment"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    payment = get_object_or_404(Payment, id=payment_id)
    
    if request.method == 'POST':
        payment.delete()
        messages.success(request, '🗑️ تم حذف الدفعة بنجاح!')
        return redirect('admin_payment_list')
    
    return render(request, 'admin/payment_confirm_delete.html', {'payment': payment})


@login_required
def admin_payment_approve(request, payment_id):
    """Admin - Approve payment"""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    if request.method == 'POST':
        payment = get_object_or_404(Payment, id=payment_id)
        payment.status = 'approved'
        payment.reviewed_by = request.user
        payment.reviewed_at = timezone.now()
        payment.save()
        
        # Grant access
        ConcoursAccess.objects.update_or_create(
            user=payment.user,
            concours=payment.concours,
            defaults={
                'granted_by': request.user,
                'is_active': True,
                'expires_at': None
            }
        )
        
        # Process qualified referral
        process_qualified_referral(payment)
        
        return JsonResponse({
            'success': True,
            'message': f'تمت الموافقة على دفعة {payment.user.get_full_name()}'
        })
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)

@login_required
def admin_payment_reject(request, payment_id):
    """Admin - Reject payment"""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    if request.method == 'POST':
        payment = get_object_or_404(Payment, id=payment_id)
        payment.status = 'rejected'
        payment.reviewed_by = request.user
        payment.reviewed_at = timezone.now()
        payment.save()
        
        return JsonResponse({
            'success': True,
            'message': f'تم رفض دفعة {payment.user.get_full_name()}'
        })
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@login_required
def admin_payment_upload(request):
    """Admin - Upload payment screenshot to Cloudinary"""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    if request.method == 'POST' and request.FILES.get('file'):
        file = request.FILES['file']
        
        # Validate file type
        allowed_types = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
        if file.content_type not in allowed_types:
            return JsonResponse({
                'success': False,
                'error': 'نوع الملف غير مسموح. يرجى رفع صورة (JPG, PNG, GIF, WEBP)'
            }, status=400)
        
        # Validate file size (max 10MB)
        if file.size > 10 * 1024 * 1024:
            return JsonResponse({
                'success': False,
                'error': 'حجم الملف كبير جداً. الحد الأقصى 10MB'
            }, status=400)
        
        # Upload to Cloudinary
        upload_result = upload_to_cloudinary(file, folder='payments')
        
        if upload_result:
            return JsonResponse({
                'success': True,
                'url': upload_result['url'],
                'public_id': upload_result['public_id'],
                'message': 'تم رفع الصورة بنجاح'
            })
        else:
            return JsonResponse({
                'success': False,
                'error': 'فشل رفع الصورة. حاول مرة أخرى'
            }, status=500)
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@login_required
def admin_payment_stats(request):
    """Admin - Get payment statistics for dashboard"""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    
    # Today's stats
    today = timezone.now().date()
    
    today_payments = Payment.objects.filter(
        created_at__date=today,
        status='approved'
    )
    
    today_revenue = today_payments.aggregate(Sum('amount'))['amount__sum'] or 0
    today_count = today_payments.count()
    
    # Weekly stats
    week_ago = timezone.now() - timezone.timedelta(days=7)
    week_payments = Payment.objects.filter(
        created_at__gte=week_ago,
        status='approved'
    )
    week_revenue = week_payments.aggregate(Sum('amount'))['amount__sum'] or 0
    
    # Monthly stats
    month_ago = timezone.now() - timezone.timedelta(days=30)
    month_payments = Payment.objects.filter(
        created_at__gte=month_ago,
        status='approved'
    )
    month_revenue = month_payments.aggregate(Sum('amount'))['amount__sum'] or 0
    
    # Pending payments
    pending_count = Payment.objects.filter(status='pending').count()
    
    return JsonResponse({
        'success': True,
        'today_revenue': float(today_revenue),
        'today_count': today_count,
        'week_revenue': float(week_revenue),
        'month_revenue': float(month_revenue),
        'pending_count': pending_count
    })
@login_required
def admin_user_concours(request, user_id):
    """Admin - View all concours a user has access to"""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    user = get_object_or_404(User, id=user_id)
    
    # Get all concours access for this user
    user_accesses = ConcoursAccess.objects.filter(
        user=user
    ).select_related('concours', 'granted_by')
    
    # Get all available concours (for reference)
    all_concours = Concours.objects.all()
    
    # Get completed attempts for each concours
    accesses_with_attempts = []
    for access in user_accesses:
        attempt = QcmAttempt.objects.filter(
            user=user,
            concours=access.concours,
            status='completed'
        ).first()
        
        accesses_with_attempts.append({
            'access': access,
            'attempt': attempt,
            'has_attempt': attempt is not None,
            'score': attempt.score if attempt else None,
            'percentage': round((attempt.score / (attempt.total_questions * 2) * 100)) if attempt and attempt.total_questions > 0 else None,
        })
    
    context = {
        'target_user': user,
        'accesses': accesses_with_attempts,
        'total_accesses': len(accesses_with_attempts),
        'total_concours': all_concours.count(),
    }
    
    return render(request, 'admin/user_concours.html', context)
def logout_view(request):
    logout(request)
    messages.success(request, 'تم تسجيل الخروج بنجاح.')
    return redirect('home')
# ============================================================
# ADMIN STATISTICS PAGE
# ============================================================
@login_required
def admin_statistics(request):
    """Dedicated full statistics page with detailed analytics."""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')
    
    # Safe defaults
    context = {
        'total_users': 0, 'total_students': 0, 'total_admins': 0,
        'new_users_week': 0, 'new_users_month': 0, 'new_users_quarter': 0,
        'active_users_week': 0, 'active_users_month': 0,
        'total_payments_count': 0, 'approved_count': 0, 'pending_count': 0, 'rejected_count': 0,
        'total_revenue': 0, 'revenue_month': 0, 'revenue_week': 0, 'revenue_today': 0,
        'payment_methods': [],
        'paying_users': 0, 'non_paying_users': 0, 'conversion_rate': 0, 'avg_revenue_per_paying': 0,
        'total_attempts': 0, 'completed_attempts': 0, 'in_progress_attempts': 0,
        'users_with_attempts': 0, 'avg_score': 0,
        'total_concours': 0, 'open_concours': 0, 'total_questions': 0, 'total_accesses': 0,
        'top_concours': [], 'recent_payments': [],
        # Chart data (JSON strings for Chart.js)
        'chart_user_growth_labels': '[]',
        'chart_user_growth_data': '[]',
        'chart_revenue_labels': '[]',
        'chart_revenue_data': '[]',
        'chart_payment_status_data': '[0, 0, 0]',
    }
    
    try:
        from datetime import timedelta
        import json
        
        now = timezone.now()
        seven_days_ago = now - timezone.timedelta(days=7)
        thirty_days_ago = now - timezone.timedelta(days=30)
        ninety_days_ago = now - timezone.timedelta(days=90)
        
        # Users
        context['total_users'] = User.objects.count()
        context['total_students'] = User.objects.filter(role='student').count()
        context['total_admins'] = User.objects.filter(role='admin').count()
        context['new_users_week'] = User.objects.filter(date_joined__gte=seven_days_ago).count()
        context['new_users_month'] = User.objects.filter(date_joined__gte=thirty_days_ago).count()
        context['new_users_quarter'] = User.objects.filter(date_joined__gte=ninety_days_ago).count()
        context['active_users_week'] = User.objects.filter(last_login__gte=seven_days_ago).count()
        context['active_users_month'] = User.objects.filter(last_login__gte=thirty_days_ago).count()
        
        # Payments (concours)
        approved = Payment.objects.filter(status='approved')
        context['total_payments_count'] = Payment.objects.count()
        context['approved_count'] = approved.count()
        context['pending_count'] = Payment.objects.filter(status='pending').count()
        context['rejected_count'] = Payment.objects.filter(status='rejected').count()
        
        # ============================================================
        # ✅ UPDATED: TOTAL REVENUE = Concours Payments + Resource Payments
        # ============================================================
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Concours payments revenue
        concours_total_rev = approved.aggregate(total=Sum('amount'))['total'] or 0
        concours_revenue_month = approved.filter(created_at__gte=thirty_days_ago).aggregate(total=Sum('amount'))['total'] or 0
        concours_revenue_week = approved.filter(created_at__gte=seven_days_ago).aggregate(total=Sum('amount'))['total'] or 0
        concours_revenue_today = approved.filter(created_at__gte=today_start).aggregate(total=Sum('amount'))['total'] or 0
        
        # Resource payments revenue
        resource_total_rev = PaidResourcePayment.objects.aggregate(total=Sum('amount'))['total'] or 0
        resource_revenue_month = PaidResourcePayment.objects.filter(created_at__gte=thirty_days_ago).aggregate(total=Sum('amount'))['total'] or 0
        resource_revenue_week = PaidResourcePayment.objects.filter(created_at__gte=seven_days_ago).aggregate(total=Sum('amount'))['total'] or 0
        resource_revenue_today = PaidResourcePayment.objects.filter(created_at__gte=today_start).aggregate(total=Sum('amount'))['total'] or 0
        
        # Combined revenue
        total_rev = concours_total_rev + resource_total_rev
        context['total_revenue'] = int(total_rev)
        context['revenue_month'] = int(concours_revenue_month + resource_revenue_month)
        context['revenue_week'] = int(concours_revenue_week + resource_revenue_week)
        context['revenue_today'] = int(concours_revenue_today + resource_revenue_today)
        
        # ============================================================
        # CHART 1: USER GROWTH OVER LAST 30 DAYS
        # ============================================================
        growth_labels = []
        growth_data = []
        
        for i in range(29, -1, -1):
            day = now - timedelta(days=i)
            day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = day_start + timedelta(days=1)
            
            count = User.objects.filter(
                date_joined__gte=day_start,
                date_joined__lt=day_end
            ).count()
            
            growth_labels.append(day.strftime('%m/%d'))
            growth_data.append(count)
        
        context['chart_user_growth_labels'] = json.dumps(growth_labels)
        context['chart_user_growth_data'] = json.dumps(growth_data)
        
        # ============================================================
        # ✅ UPDATED: CHART 2 — REVENUE OVER LAST 30 DAYS
        # (concours payments + resource payments combined per day)
        # ============================================================
        revenue_labels = []
        revenue_data = []
        
        for i in range(29, -1, -1):
            day = now - timedelta(days=i)
            day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = day_start + timedelta(days=1)
            
            day_revenue_concours = approved.filter(
                created_at__gte=day_start,
                created_at__lt=day_end
            ).aggregate(total=Sum('amount'))['total'] or 0
            
            day_revenue_resources = PaidResourcePayment.objects.filter(
                created_at__gte=day_start,
                created_at__lt=day_end
            ).aggregate(total=Sum('amount'))['total'] or 0
            
            revenue_labels.append(day.strftime('%m/%d'))
            revenue_data.append(float(day_revenue_concours + day_revenue_resources))
        
        context['chart_revenue_labels'] = json.dumps(revenue_labels)
        context['chart_revenue_data'] = json.dumps(revenue_data)
        
        # ============================================================
        # CHART 3: PAYMENT STATUS DOUGHNUT (unchanged — status only on Payment)
        # ============================================================
        context['chart_payment_status_data'] = json.dumps([
            context['approved_count'],
            context['pending_count'],
            context['rejected_count'],
        ])
        
        # Payment methods breakdown (unchanged — concours payments only)
        pm_data = approved.values('payment_method').annotate(
            count=Count('id'), total=Sum('amount')
        ).order_by('-count')
        
        payment_methods = []
        for pm in pm_data:
            raw = pm['payment_method'] or 'غير محدد'
            display = {
                'BANKILY': 'Bankily', 'bankily': 'Bankily',
                'MASRIVI': 'Masrivi', 'masrvi': 'Masrivi',
                'BIM': 'BIM Bank', 'bim': 'BIM Bank',
            }.get(raw, raw)
            payment_methods.append({
                'name': display,
                'count': pm['count'],
                'total': pm['total'] or 0,
            })
        context['payment_methods'] = payment_methods
        
        # Paying users (unchanged — PaidResourcePayment has no user FK)
        paying_ids = list(approved.values_list('user_id', flat=True).distinct())
        context['paying_users'] = User.objects.filter(id__in=paying_ids, role='student').count()
        context['non_paying_users'] = max(0, context['total_students'] - context['paying_users'])
        context['conversion_rate'] = round(
            (context['paying_users'] / context['total_students'] * 100)
            if context['total_students'] > 0 else 0
        )
        # ✅ Uses combined revenue now
        context['avg_revenue_per_paying'] = (
            int(float(total_rev) / context['paying_users'])
            if context['paying_users'] > 0 else 0
        )
        
        # Engagement
        context['total_attempts'] = QcmAttempt.objects.count()
        context['completed_attempts'] = QcmAttempt.objects.filter(status='completed').count()
        context['in_progress_attempts'] = QcmAttempt.objects.filter(status='in_progress').count()
        context['users_with_attempts'] = QcmAttempt.objects.values_list('user_id', flat=True).distinct().count()
        context['avg_score'] = int(
            QcmAttempt.objects.filter(status='completed').aggregate(avg=Avg('score'))['avg'] or 0
        )
        
        # Content
        context['total_concours'] = Concours.objects.count()
        context['open_concours'] = Concours.objects.filter(status='open').count()
        context['total_questions'] = Question.objects.count()
        context['total_accesses'] = ConcoursAccess.objects.filter(is_active=True).count()
        
        # Top concours
        context['top_concours'] = list(
            Concours.objects.annotate(
                subscriber_count=Count('user_access', filter=Q(user_access__is_active=True)),
                attempt_count=Count('attempts'),
            ).order_by('-subscriber_count')[:10]
        )
        
        # Recent payments (unchanged — concours payments only)
        context['recent_payments'] = list(
            Payment.objects.select_related('user', 'concours').order_by('-created_at')[:10]
        )
    
    except Exception as e:
        import traceback
        print("ADMIN STATISTICS ERROR:", str(e))
        print(traceback.format_exc())
        messages.warning(request, 'تحذير: بعض الإحصائيات لم يتم تحميلها')
    
    return render(request, 'admin/admin_statistics.html', context)
# ============================================================
# MY RESOURCES — Request study materials for owned concours
# ============================================================
# ============================================================
# MY RESOURCES — Show all standalone resources
# Locked until user has at least 1 active concours
# ============================================================
@login_required
def my_resources(request):
    """Dashboard page showing all standalone resources.
    Locked if user has no active concours.
    Each resource can be requested via WhatsApp once unlocked.
    """
    if request.user.role == 'admin':
        return redirect('admin_dashboard')

    # --- 1. Check if user has at least one active concours ---
    user_accesses = ConcoursAccess.objects.filter(
        user=request.user,
        is_active=True
    ).select_related('concours').order_by('concours__name')

    has_access = user_accesses.exists()

    # --- 2. Get all active standalone resources ---
    resources = StandaloneResource.objects.filter(
        is_active=True
    ).order_by('-created_at')

    # --- 3. Base WhatsApp info ---
    whatsapp_number = '22231708835'
    user_full_name = request.user.get_full_name() or request.user.username
    user_phone = request.user.phone_number or 'غير محدد'

    # --- 4. If POST and user has access → build WhatsApp message ---
    selected_resource = None
    selected_concours = None
    whatsapp_message = None

    if request.method == 'POST' and has_access:
        resource_id = request.POST.get('resource_id', '').strip()
        concours_id = request.POST.get('concours_id', '').strip()
        note = request.POST.get('note', '').strip()

        # Verify resource exists
        selected_resource = StandaloneResource.objects.filter(
            id=resource_id, is_active=True
        ).first()

        # Verify the user actually has access to that concours
        access = ConcoursAccess.objects.filter(
            user=request.user,
            concours_id=concours_id,
            is_active=True
        ).select_related('concours').first()

        if access and selected_resource:
            selected_concours = access.concours
            whatsapp_message = (
                f'مرحباً، أريد الحصول على المورد التالي:\n'
                f'📄 المورد: {selected_resource.title}\n'
                f'👤 الاسم: {user_full_name}\n'
                f'📞 رقم الهاتف: {user_phone}\n'
                f'📚 المسابقة: {selected_concours.name}'
            )
            if note:
                whatsapp_message += f'\n📝 ملاحظة: {note}'

    context = {
        'resources': resources,
        'total_resources': resources.count(),
        'has_access': has_access,
        'user_accesses': user_accesses,
        'whatsapp_number': whatsapp_number,
        'whatsapp_message': whatsapp_message,
        'selected_resource': selected_resource,
        'selected_concours': selected_concours,
        'user_full_name': user_full_name,
        'user_phone': user_phone,
    }
    return render(request, 'core/my_resources.html', context)
from .models import StandaloneResource, PaidResourcePayment


# =========================================================
# ADMIN — PAID RESOURCE PAYMENTS
# =========================================================

@login_required
def admin_paid_resource_list(request):
    """Admin — list all registered paid-resource payments."""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')

    payments = PaidResourcePayment.objects.select_related(
        'resource', 'registered_by'
    ).order_by('-created_at')

    total_count = payments.count()
    total_amount = payments.aggregate(t=Sum('amount'))['t'] or 0

    resource_filter = request.GET.get('resource', '')
    if resource_filter:
        payments = payments.filter(resource_id=resource_filter)

    resources = StandaloneResource.objects.filter(is_active=True).order_by('title')

    context = {
        'payments': payments,
        'resources': resources,
        'total_count': total_count,
        'total_amount': int(total_amount),
        'resource_filter': resource_filter,
        'notification_count': Payment.objects.filter(status='pending').count(),
    }
    return render(request, 'admin/paid_resource_list.html', context)


@login_required
def admin_paid_resource_create(request):
    """Admin — register a new paid-resource payment (receipt already uploaded to Cloudinary via JS)."""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')

    resources = StandaloneResource.objects.filter(is_active=True).order_by('title')

    if request.method == 'POST':
        resource_id = request.POST.get('resource_id', '').strip()
        amount = request.POST.get('amount', '').strip() or '200.00'
        payment_method = request.POST.get('payment_method', '').strip()
        note = request.POST.get('note', '').strip()
        receipt_url = request.POST.get('receipt_url', '').strip()  # Cloudinary URL sent by JS

        resource = StandaloneResource.objects.filter(id=resource_id, is_active=True).first()
        if not resource:
            messages.error(request, 'الرجاء اختيار مورد صحيح.')
            return redirect('admin_paid_resource_create')

        try:
            amount = Decimal(amount)
            if amount < 0:
                raise ValueError
        except Exception:
            messages.error(request, 'الرجاء إدخال مبلغ صحيح.')
            return redirect('admin_paid_resource_create')

        PaidResourcePayment.objects.create(
            resource=resource,
            amount=amount,
            payment_method=payment_method,
            receipt_url=receipt_url,
            note=note,
            registered_by=request.user,
        )

        messages.success(request, f'✅ تم تسجيل الدفعة بنجاح للمورد "{resource.title}".')
        return redirect('admin_paid_resource_list')

    context = {
        'resources': resources,
        'notification_count': Payment.objects.filter(status='pending').count(),
    }
    return render(request, 'admin/paid_resource_form.html', context)


@login_required
def admin_paid_resource_delete(request, payment_id):
    """Admin — delete a paid-resource payment record."""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')

    record = get_object_or_404(PaidResourcePayment, id=payment_id)

    if request.method == 'POST':
        record.delete()
        messages.success(request, '🗑️ تم حذف السجل بنجاح.')
        return redirect('admin_paid_resource_list')

    context = {
        'record': record,
        'notification_count': Payment.objects.filter(status='pending').count(),
    }
    return render(request, 'admin/paid_resource_confirm_delete.html', context)
# ============================================================
# NOTIFICATIONS
# ============================================================

def get_visible_notifications(user):
    """Get all notifications visible to a given user (audience-filtered)."""
    if not user.is_authenticated:
        return Notification.objects.none()

    now = timezone.now()
    seven_days_ago  = now - timezone.timedelta(days=7)
    thirty_days_ago = now - timezone.timedelta(days=30)

    q = Q(target_audience='all')

    if user.date_joined and user.date_joined >= seven_days_ago:
        q |= Q(target_audience='new_users')

    if user.last_login and user.last_login >= thirty_days_ago:
        q |= Q(target_audience='active_users')

    q |= Q(target_audience='specific', specific_users=user)

    return (
        Notification.objects
        .filter(is_active=True)
        .filter(q)
        .distinct()
        .order_by('-created_at')[:50]          # cap at 50 to keep payload small
    )


@login_required
def notifications_api(request):
    """API: return all visible notifications for the current user (JSON)."""
    notifications = get_visible_notifications(request.user)

    states = {
        s.notification_id: s.is_read
        for s in UserNotificationState.objects.filter(user=request.user)
    }

    data = []
    unread_count = 0

    for n in notifications:
        is_read = states.get(n.id, False)
        if not is_read:
            unread_count += 1

        data.append({
            'id':        n.id,
            'title':     n.title,
            'message':   n.message,
            'type':      n.notification_type,
            'icon':      n.icon or 'notifications',
            'link_url':  n.link_url or '',
            'image_url': n.image_url or '',
            'is_read':   is_read,
            'created_at': n.created_at.isoformat(),
            'time_ago':  timesince(n.created_at) + ' مضت',
        })

    return JsonResponse({
        'success':       True,
        'notifications': data,
        'unread_count':  unread_count,
        'total_count':   len(data),
    })


@login_required
@require_POST
def mark_notification_read(request, notification_id):
    """Mark one notification as read for the current user."""
    notification = get_object_or_404(Notification, id=notification_id)

    state, created = UserNotificationState.objects.get_or_create(
        user=request.user,
        notification=notification,
        defaults={'is_read': True, 'read_at': timezone.now()},
    )
    if not created and not state.is_read:
        state.is_read = True
        state.read_at = timezone.now()
        state.save(update_fields=['is_read', 'read_at'])

    return JsonResponse({'success': True})


@login_required
@require_POST
def mark_all_notifications_read(request):
    """Mark all visible notifications as read for the current user."""
    notifications = get_visible_notifications(request.user)
    now = timezone.now()

    for n in notifications:
        UserNotificationState.objects.update_or_create(
            user=request.user,
            notification=n,
            defaults={'is_read': True, 'read_at': now},
        )

    return JsonResponse({'success': True})
# ============================================================
# SIGNAL: auto-create a notification when a new open Concours appears
# ============================================================
from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=Concours)
def notify_new_concours(sender, instance, created, **kwargs):
    if created and instance.status == 'open':
        try:
            Notification.objects.create(
                title=f'🎉 مسابقة جديدة: {instance.name}',
                message=(
                    f'تمت إضافة مسابقة جديدة "{instance.name}". '
                    f'اشترك الآن واستعد للاختبار!'
                ),
                notification_type='concours',
                target_audience='all',
                link_url=f'/c/{instance.slug}/',
                icon='emoji_events',
            )
        except Exception:
            pass
# ============================================================
# ADMIN — NOTIFICATIONS MANAGEMENT
# ============================================================
from .forms import NotificationForm


@login_required
def admin_notification_list(request):
    """Admin — list all notifications with stats + preview."""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')

    notifications = Notification.objects.select_related('created_by').order_by('-created_at')

    # Stats
    total_count   = notifications.count()
    active_count  = notifications.filter(is_active=True).count()
    inactive_count = notifications.filter(is_active=False).count()

    # Per-notification read stats
    enriched = []
    for n in notifications:
        audience_count = n.get_targeted_users().count()
        read_count = UserNotificationState.objects.filter(
            notification=n, is_read=True
        ).count()
        read_percent = round((read_count / audience_count * 100)) if audience_count > 0 else 0
        enriched.append({
            'notification': n,
            'audience_count': audience_count,
            'read_count': read_count,
            'read_percent': read_percent,
            'type_icon': {
                'offer': 'local_fire_department',
                'concours': 'emoji_events',
                'payment': 'payments',
                'system': 'settings',
                'general': 'notifications',
            }.get(n.notification_type, 'notifications'),
        })

    context = {
        'enriched_notifications': enriched,
        'total_count': total_count,
        'active_count': active_count,
        'inactive_count': inactive_count,
        'notification_count': Payment.objects.filter(status='pending').count(),
    }
    return render(request, 'admin/notification_list.html', context)


@login_required
def admin_notification_create(request):
    """Admin — create a new notification. Launches instantly to the target audience."""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')

    if request.method == 'POST':
        form = NotificationForm(request.POST)
        if form.is_valid():
            notification = form.save(commit=False)
            notification.created_by = request.user

            # Clear specific_users if audience is not 'specific'
            audience = notification.target_audience
            notification.save()

            if audience == 'specific':
                notification.specific_users.set(form.cleaned_data.get('specific_users') or [])
            else:
                notification.specific_users.clear()

            # ============================================================
            # ✅ AUTO-LAUNCH: create unread UserNotificationState rows for the
            # target audience, so the bell shows a real unread count instantly.
            # ============================================================
            try:
                targeted_users = notification.get_targeted_users()
                bulk_states = [
                    UserNotificationState(
                        user=u,
                        notification=notification,
                        is_read=False,
                    )
                    for u in targeted_users
                ]
                UserNotificationState.objects.bulk_create(bulk_states, ignore_conflicts=True)
                launched_count = len(bulk_states)
            except Exception as e:
                launched_count = 0
                messages.warning(request, f'تم إنشاء الإشعار لكن حدث خطأ عند التوزيع: {e}')

            messages.success(
                request,
                f'🚀 تم إنشاء الإشعار وإطلاقه فوراً إلى {launched_count} مستخدم!'
            )
            return redirect('admin_notification_list')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{field}: {error}')
    else:
        form = NotificationForm(initial={
            'notification_type': 'general',
            'target_audience': 'all',
            'icon': 'notifications',
            'is_active': True,
        })

    context = {
        'form': form,
        'title': 'إضافة إشعار جديد',
        'submit_text': '🚀 إنشاء وإطلاق الإشعار',
        'notification_count': Payment.objects.filter(status='pending').count(),
    }
    return render(request, 'admin/notification_form.html', context)


@login_required
def admin_notification_edit(request, notification_id):
    """Admin — edit an existing notification."""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')

    notification = get_object_or_404(Notification, id=notification_id)

    if request.method == 'POST':
        form = NotificationForm(request.POST, instance=notification)
        if form.is_valid():
            notification = form.save(commit=False)
            notification.save()

            if notification.target_audience == 'specific':
                notification.specific_users.set(form.cleaned_data.get('specific_users') or [])
            else:
                notification.specific_users.clear()

            messages.success(request, '✅ تم تحديث الإشعار بنجاح!')
            return redirect('admin_notification_list')
    else:
        form = NotificationForm(instance=notification)

    context = {
        'form': form,
        'notification': notification,
        'title': f'تعديل: {notification.title}',
        'submit_text': 'حفظ التغييرات',
        'notification_count': Payment.objects.filter(status='pending').count(),
    }
    return render(request, 'admin/notification_form.html', context)


@login_required
def admin_notification_delete(request, notification_id):
    """Admin — delete a notification."""
    if request.user.role != 'admin':
        messages.error(request, 'غير مصرح لك بالوصول.')
        return redirect('dashboard')

    notification = get_object_or_404(Notification, id=notification_id)

    if request.method == 'POST':
        notification.delete()
        messages.success(request, '🗑️ تم حذف الإشعار بنجاح!')
        return redirect('admin_notification_list')

    context = {
        'notification': notification,
        'notification_count': Payment.objects.filter(status='pending').count(),
    }
    return render(request, 'admin/notification_confirm_delete.html', context)


@login_required
@require_POST
def admin_notification_toggle(request, notification_id):
    """Admin — toggle is_active (POST, JSON response)."""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    notification = get_object_or_404(Notification, id=notification_id)
    notification.is_active = not notification.is_active
    notification.save(update_fields=['is_active'])

    return JsonResponse({
        'success': True,
        'is_active': notification.is_active,
        'message': f'تم {"تفعيل" if notification.is_active else "إيقاف"} الإشعار',
    })


@login_required
@require_POST
def admin_notification_relaunch(request, notification_id):
    """Admin — re-broadcast a notification to all target users (resets their read state)."""
    if request.user.role != 'admin':
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    notification = get_object_or_404(Notification, id=notification_id)

    try:
        # Reset all existing states to unread
        UserNotificationState.objects.filter(notification=notification).update(
            is_read=False, read_at=None
        )

        # Create states for users who don't have one yet
        targeted_users = notification.get_targeted_users()
        existing_user_ids = set(
            UserNotificationState.objects.filter(
                notification=notification
            ).values_list('user_id', flat=True)
        )
        bulk = [
            UserNotificationState(user=u, notification=notification, is_read=False)
            for u in targeted_users
            if u.id not in existing_user_ids
        ]
        if bulk:
            UserNotificationState.objects.bulk_create(bulk, ignore_conflicts=True)

        total = UserNotificationState.objects.filter(notification=notification).count()
        return JsonResponse({
            'success': True,
            'message': f'🚀 تم إعادة إطلاق الإشعار إلى {total} مستخدم',
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
    