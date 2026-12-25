from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from decimal import Decimal


# =========================================================
# 1. USER
# =========================================================

class User(AbstractUser):
    ROLE_CHOICES = (
        ("student", "Student"),
        ("admin", "Admin"),
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default="student"
    )

    phone_number = models.CharField(
        max_length=20,
        unique=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    # Add these lines to fix the reverse accessor clashes
    groups = models.ManyToManyField(
        'auth.Group',
        related_name='core_user_set',  # Changed from default
        blank=True,
        help_text='The groups this user belongs to.',
        verbose_name='groups',
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        related_name='core_user_set',  # Changed from default
        blank=True,
        help_text='Specific permissions for this user.',
        verbose_name='user permissions',
    )
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()
    def __str__(self):
        return self.username

# =========================================================
# 2. CONCOURS
# =========================================================

class Concours(models.Model):

    STATUS_CHOICES = (
        ("open", "Open"),
        ("closed", "Closed"),
        ("draft", "Draft"),
    )

    name = models.CharField(
        max_length=200
    )

    slug = models.SlugField(
        unique=True
    )

    description = models.TextField(
        blank=True
    )

    concours_type = models.CharField(
        max_length=100,
        blank=True
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    duration_minutes = models.PositiveIntegerField(
        default=60
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="draft"
    )

    instructions = models.TextField(
        blank=True
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_concours"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return self.name

    @property
    def question_count(self):
        return self.questions.count()


# =========================================================
# 3. CONCOURS RESOURCES
# =========================================================

class Resource(models.Model):

    RESOURCE_TYPES = (
        ("pdf", "PDF"),
        ("book", "Book"),
        ("website", "Website"),
        ("video", "Video"),
        ("other", "Other"),
    )

    concours = models.ForeignKey(
        Concours,
        on_delete=models.CASCADE,
        related_name="resources"
    )

    title = models.CharField(
        max_length=200
    )

    resource_type = models.CharField(
        max_length=20,
        choices=RESOURCE_TYPES
    )

    description = models.TextField(
        blank=True
    )

    url = models.URLField(
        blank=True
    )

    file = models.FileField(
        upload_to="concours/resources/",
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.title


# =========================================================
# 4. QCM QUESTION
# =========================================================

# core/models.py - Update the Question model

class Question(models.Model):
    DIFFICULTY_CHOICES = (
        ("easy", "Easy"),
        ("medium", "Medium"),
        ("hard", "Hard"),
    )

    concours = models.ForeignKey(
        Concours,
        on_delete=models.CASCADE,
        related_name="questions"
    )

    question_text = models.TextField()

    explanation = models.TextField(
        blank=True
    )

    order = models.PositiveIntegerField(
        default=0
    )

    points = models.PositiveIntegerField(
        default=1
    )
    
    # ✅ NEW: Difficulty level
    difficulty = models.CharField(
        max_length=10,
        choices=DIFFICULTY_CHOICES,
        default="easy",  # All existing questions become "easy" by default
        db_index=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["difficulty", "order", "id"]

    def __str__(self):
        return f"{self.concours.name} - {self.get_difficulty_display()} - Q{self.order}"


# =========================================================
# 5. QCM OPTIONS / ANSWERS
# =========================================================

class Choice(models.Model):

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="choices"
    )

    text = models.TextField()

    is_correct = models.BooleanField(
        default=False
    )

    order = models.PositiveIntegerField(
        default=0
    )

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.text


# =========================================================
# 6. CONCOURS ACCESS
# =========================================================

class ConcoursAccess(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="concours_access"
    )

    concours = models.ForeignKey(
        Concours,
        on_delete=models.CASCADE,
        related_name="user_access"
    )

    granted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="granted_access"
    )

    is_active = models.BooleanField(
        default=True
    )

    granted_at = models.DateTimeField(
        auto_now_add=True
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "concours"],
                name="unique_user_concours_access"
            )
        ]

    def __str__(self):
        return f"{self.user.username} - {self.concours.name}"


# =========================================================
# 7. PAYMENT
# =========================================================

class Payment(models.Model):

    STATUS_CHOICES = (
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="payments"
    )

    concours = models.ForeignKey(
        Concours,
        on_delete=models.CASCADE,
        related_name="payments"
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))]
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending"
    )

    payment_method = models.CharField(
        max_length=50,
        default="manual"
    )

    transaction_reference = models.CharField(
        max_length=200,
        blank=True
    )

    notes = models.TextField(
        blank=True
    )

    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_payments"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    def __str__(self):
        return f"{self.user.username} - {self.concours.name} - {self.amount}"


# =========================================================
# 8. QCM ATTEMPT
# =========================================================

class QcmAttempt(models.Model):

    STATUS_CHOICES = (
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("expired", "Expired"),
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="qcm_attempts"
    )

    concours = models.ForeignKey(
        Concours,
        on_delete=models.CASCADE,
        related_name="attempts"
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="in_progress"
    )

    score = models.PositiveIntegerField(
        default=0
    )

    total_questions = models.PositiveIntegerField(
        default=0
    )

    correct_answers = models.PositiveIntegerField(
        default=0
    )

    wrong_answers = models.PositiveIntegerField(
        default=0
    )

    unanswered_questions = models.PositiveIntegerField(
        default=0
    )

    started_at = models.DateTimeField(
        auto_now_add=True
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    time_spent_seconds = models.PositiveIntegerField(
        default=0
    )

    def __str__(self):
        return f"{self.user.username} - {self.concours.name}"


# =========================================================
# 9. USER ANSWER
# =========================================================

class UserAnswer(models.Model):

    attempt = models.ForeignKey(
        QcmAttempt,
        on_delete=models.CASCADE,
        related_name="answers"
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="user_answers"
    )

    selected_choice = models.ForeignKey(
        Choice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="selected_answers"
    )

    is_correct = models.BooleanField(
        default=False
    )

    answered_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="unique_attempt_question"
            )
        ]

    def __str__(self):
        return f"{self.attempt.user.username} - Question {self.question.id}"


# =========================================================
# 10. QCM FEEDBACK
# =========================================================

class QcmFeedback(models.Model):

    attempt = models.OneToOneField(
        QcmAttempt,
        on_delete=models.CASCADE,
        related_name="feedback"
    )

    strengths = models.TextField(
        blank=True
    )

    weaknesses = models.TextField(
        blank=True
    )

    recommendations = models.TextField(
        blank=True
    )

    overall_feedback = models.TextField(
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"Feedback - {self.attempt}"


# =========================================================
# 11. AI CHAT
# =========================================================

class ChatSession(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="chat_sessions"
    )

    concours = models.ForeignKey(
        Concours,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="chat_sessions"
    )

    title = models.CharField(
        max_length=200,
        default="AI Helper"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return f"{self.user.username} - {self.title}"


# =========================================================
# 12. AI CHAT MESSAGE
# =========================================================

class ChatMessage(models.Model):

    ROLE_CHOICES = (
        ("user", "User"),
        ("assistant", "Assistant"),
    )

    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name="messages"
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES
    )

    message = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.role} - {self.created_at}"


# =========================================================
# 13. AI QUESTION / PREPARATION SESSION
# =========================================================

class AIPracticeSession(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="ai_practice_sessions"
    )

    concours = models.ForeignKey(
        Concours,
        on_delete=models.CASCADE,
        related_name="ai_practice_sessions"
    )

    questions_asked = models.PositiveIntegerField(
        default=0
    )

    correct_answers = models.PositiveIntegerField(
        default=0
    )

    started_at = models.DateTimeField(
        auto_now_add=True
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    def __str__(self):
        return f"{self.user.username} - AI Practice - {self.concours.name}"
# Add these models to core/models.py at the end

class ReferralCode(models.Model):
    """Unique referral code for each user"""
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="referral_code"
    )
    code = models.CharField(max_length=20, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.code}"
    
    def get_referral_url(self):
        return f"/signup/?ref={self.code}"


class Referral(models.Model):
    """Track referral relationships"""
    referrer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="referrals_made"
    )
    referred_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="referred_by"
    )
    referral_code = models.ForeignKey(
        ReferralCode,
        on_delete=models.SET_NULL,
        null=True,
        related_name="referrals"
    )
    is_qualified = models.BooleanField(default=False)
    qualified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["referrer", "referred_user"],
                name="unique_referrer_referred_user"
            )
        ]
    
    def __str__(self):
        return f"{self.referrer.username} -> {self.referred_user.username}"


class Naje7Credit(models.Model):
    """Naje7 Credit balance for users"""
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="naje7_credit"
    )
    balance = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00')
    )
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.balance} MRU"
    
    def can_redeem(self):
        return self.balance >= Decimal('250.00')
    
    def available_rewards(self):
        return int(self.balance // Decimal('250.00'))


class CreditTransaction(models.Model):
    """Track all credit changes"""
    TRANSACTION_TYPES = (
        ('referral_reward', 'Referral Reward'),
        ('redemption', 'Redemption'),
        ('manual_adjustment', 'Manual Adjustment'),
    )
    
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="credit_transactions"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    description = models.CharField(max_length=255, blank=True)
    related_referral = models.ForeignKey(
        Referral,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions"
    )
    related_payment = models.ForeignKey(
        Payment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="credit_transactions"
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="credit_adjustments"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.amount} - {self.transaction_type}"


class RewardRequest(models.Model):
    """Referral reward redemption requests"""
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )
    
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="reward_requests"
    )
    concours = models.ForeignKey(
        Concours,
        on_delete=models.CASCADE,
        related_name="reward_requests"
    )
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('250.00'))
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_reward_requests"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.concours.name} - {self.status}"
# =========================================================
# 9. STANDALONE RESOURCES (PDFs, Guides, etc.)
# =========================================================

class StandaloneResource(models.Model):
    """
    A standalone resource (PDF, Guide, etc.) that is not tied to a specific Concours.
    These are unlocked by purchasing any course.
    """
    RESOURCE_TYPES = (
        ("pdf", "PDF"),
        ("doc", "Word Document"),
        ("sheet", "Excel Sheet"),
        ("ppt", "PowerPoint"),
        ("link", "External Link"),
        ("video", "Video"),
    )

    # 1. Basic Info
    title = models.CharField(max_length=255, help_text="Name of the file or resource")
    description = models.TextField(blank=True, help_text="Brief description of what this resource is")

    # 2. Categorization
    resource_type = models.CharField(
        max_length=20,
        choices=RESOURCE_TYPES,
        default="pdf"
    )
    # This is the "Topic" or "Competition" it belongs to (e.g., "Law", "Math", "General")
    category = models.CharField(
        max_length=200, 
        blank=True, 
        help_text="e.g., Law, Math, General Knowledge, Scholarships"
    )

    # 3. The File
    # This can be the Cloudinary URL or a local file path
    file_url = models.URLField(
        max_length=500, 
        blank=True, 
        help_text="Cloudinary URL for the PDF or document"
    )
    local_file = models.FileField(
        upload_to="standalone_resources/",
        blank=True,
        null=True,
        help_text="Upload the file directly if not using Cloudinary"
    )

    # 4. Status
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['category', 'title']
        verbose_name = "Standalone Resource"
        verbose_name_plural = "Standalone Resources"

    def __str__(self):
        return f"{self.title} ({self.category})"
# =========================================================
# 14. PAID RESOURCE PAYMENT (admin-registered)
# =========================================================

class PaidResourcePayment(models.Model):
    """Admin-registered payment for a standalone (paid) resource."""

    resource = models.ForeignKey(
        StandaloneResource,
        on_delete=models.CASCADE,
        related_name="paid_payments"
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('200.00'),
        validators=[MinValueValidator(Decimal('0.00'))]
    )

    payment_method = models.CharField(max_length=50, blank=True)

    # Cloudinary URL of the receipt screenshot
    receipt_url = models.URLField(max_length=500, blank=True)

    note = models.TextField(blank=True)

    registered_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="registered_resource_payments"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Paid Resource Payment"
        verbose_name_plural = "Paid Resource Payments"

    def __str__(self):
        return f"{self.resource.title} - {self.amount} MRU"
# =========================================================
# 15. NOTIFICATIONS
# =========================================================

class Notification(models.Model):
    """System notifications pushed to users (offers, new concours, etc.)."""

    TYPE_CHOICES = (
        ('offer',    'Offer'),
        ('concours', 'New Concours'),
        ('payment',  'Payment'),
        ('system',   'System'),
        ('general',  'General'),
    )

    AUDIENCE_CHOICES = (
        ('all',          'All Users'),
        ('new_users',    'New Users (7 days)'),
        ('active_users', 'Active Users (30 days)'),
        ('specific',     'Specific Users'),
    )

    title = models.CharField(max_length=200)
    message = models.TextField()

    notification_type = models.CharField(
        max_length=20, choices=TYPE_CHOICES, default='general', db_index=True
    )
    target_audience = models.CharField(
        max_length=20, choices=AUDIENCE_CHOICES, default='all', db_index=True
    )

    # Optional: where clicking the notification takes the user
    link_url = models.CharField(max_length=500, blank=True)

    # Material icon name (e.g. "emoji_events", "local_fire_department")
    icon = models.CharField(max_length=50, blank=True, default='notifications')

    # Optional image
    image_url = models.URLField(max_length=500, blank=True)

    # Used when target_audience == 'specific'
    specific_users = models.ManyToManyField(
        User, blank=True, related_name='targeted_notifications'
    )

    is_active  = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_notifications'
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Notification'
        verbose_name_plural = 'Notifications'

    def __str__(self):
        return f"{self.get_notification_type_display()}: {self.title}"

    def get_targeted_users(self):
        """Return the queryset of users this notification is aimed at."""
        from django.utils import timezone
        from datetime import timedelta

        if self.target_audience == 'all':
            return User.objects.filter(is_active=True)
        if self.target_audience == 'new_users':
            week_ago = timezone.now() - timedelta(days=7)
            return User.objects.filter(is_active=True, date_joined__gte=week_ago)
        if self.target_audience == 'active_users':
            month_ago = timezone.now() - timedelta(days=30)
            return User.objects.filter(is_active=True, last_login__gte=month_ago)
        if self.target_audience == 'specific':
            return self.specific_users.filter(is_active=True)
        return User.objects.none()


class UserNotificationState(models.Model):
    """Per-user read/unread state for a notification."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='notification_states'
    )
    notification = models.ForeignKey(
        Notification, on_delete=models.CASCADE, related_name='user_states'
    )
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'notification')
        ordering = ['-created_at']
        verbose_name = 'User Notification State'
        verbose_name_plural = 'User Notification States'

    def __str__(self):
        status = 'read' if self.is_read else 'unread'
        return f"{self.user.username} - {self.notification.title} ({status})"