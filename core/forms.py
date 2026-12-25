# core/forms.py
from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.core.exceptions import ValidationError
from .models import User, Concours, Question, Choice, Resource, Payment
import re


# =========================================================
# CUSTOM SIGNUP FORM — Arabic errors only
# =========================================================
# core/forms.py
from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from .models import User, Concours, Question, Choice, Resource, Payment
import re


# =========================================================
# CUSTOM SIGNUP FORM — Plain Form (No Django validation)
# =========================================================

class CustomUserCreationForm(forms.Form):
    full_name = forms.CharField(
        max_length=150,
        required=True,
        label='الاسم الكامل',
        error_messages={
            'required': 'الرجاء إدخال الاسم الكامل.',
        },
        widget=forms.TextInput(attrs={
            'class': 'w-full rounded-xl border border-outline-variant bg-white py-3 pr-11 pl-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors text-base',
            'placeholder': 'مثال: محمد أحمد'
        })
    )

    phone_number = forms.CharField(
        max_length=20,
        required=True,
        label='رقم الهاتف',
        error_messages={
            'required': 'الرجاء إدخال رقم الهاتف.',
        },
        widget=forms.TextInput(attrs={
            'class': 'w-full rounded-xl border border-outline-variant bg-white py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors text-base',
            'placeholder': 'مثال: 3XXXXXXX',
            'dir': 'ltr',
            'style': 'text-align: left; padding-left: 3rem; padding-right: 3rem;'
        })
    )

    password1 = forms.CharField(
        label='كلمة المرور',
        required=True,
        error_messages={
            'required': 'الرجاء إدخال كلمة المرور.',
        },
        widget=forms.PasswordInput(attrs={
            'class': 'w-full rounded-xl border border-outline-variant bg-white py-3 pr-11 pl-11 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors text-base',
            'placeholder': '••••••••',
            'dir': 'ltr'
        })
    )

    password2 = forms.CharField(
        label='تأكيد كلمة المرور',
        required=True,
        error_messages={
            'required': 'الرجاء تأكيد كلمة المرور.',
        },
        widget=forms.PasswordInput(attrs={
            'class': 'w-full rounded-xl border border-outline-variant bg-white py-3 pr-11 pl-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors text-base',
            'placeholder': '••••••••',
            'dir': 'ltr'
        })
    )

    terms = forms.BooleanField(
        required=True,
        label='أوافق على شروط الاستخدام وسياسة الخصوصية',
        error_messages={
            'required': 'يجب الموافقة على شروط الاستخدام وسياسة الخصوصية.',
        },
        widget=forms.CheckboxInput(attrs={
            'class': 'mt-1 w-4 h-4 rounded border-outline-variant text-primary focus:ring-primary cursor-pointer'
        })
    )

    def clean_phone_number(self):
        phone = self.cleaned_data.get('phone_number')
        phone = re.sub(r'\D', '', phone)
        if len(phone) < 8:
            raise ValidationError('رقم الهاتف يجب أن يكون 8 أرقام على الأقل.')
        if User.objects.filter(phone_number=phone).exists():
            raise ValidationError('رقم الهاتف مستخدم بالفعل.')
        return phone

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get('password1')
        p2 = cleaned_data.get('password2')
        if p1 and p2 and p1 != p2:
            self.add_error('password2', 'كلمتا المرور غير متطابقتين.')
        return cleaned_data

    def save(self):
        """Manually create the user — no Django password validation."""
        user = User(
            username=self.cleaned_data['phone_number'],
            first_name=self.cleaned_data['full_name'],
            phone_number=self.cleaned_data['phone_number'],
            role='student'
        )
        user.set_password(self.cleaned_data['password1'])
        user.save()
        return user


class CustomAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label='رقم الهاتف',
        error_messages={'required': 'الرجاء إدخال رقم الهاتف.'},
        widget=forms.TextInput(attrs={
            'class': 'w-full rounded-lg border border-outline-variant bg-surface px-md py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md rtl dir-rtl pr-xl',
            'placeholder': 'أدخل رقم هاتفك',
            'dir': 'ltr'
        })
    )
    password = forms.CharField(
        label='كلمة المرور',
        error_messages={'required': 'الرجاء إدخال كلمة المرور.'},
        widget=forms.PasswordInput(attrs={
            'class': 'w-full rounded-lg border border-outline-variant bg-surface px-md py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md rtl dir-rtl pr-xl',
            'placeholder': 'أدخل كلمة المرور'
        })
    )
    error_messages = {
        'invalid_login': 'رقم الهاتف أو كلمة المرور غير صحيحة.',
        'inactive': 'هذا الحساب موقوف. تواصل مع الإدارة.',
    }
    def clean_username(self):
        u = self.cleaned_data.get('username')
        if u:
            u = re.sub(r'\D', '', u)
        return u


# =========================================================
# CONCOURS / QUESTIONS / CHOICES / RESOURCES / PAYMENT FORMS
# =========================================================
# (keep all your other forms exactly as they are)
# ConcoursForm, QuestionForm, ChoiceForm, ResourceForm,
# AdminUserForm, UserFilterForm, PaymentForm, PaymentFilterForm


class CustomAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label='رقم الهاتف',
        error_messages={
            'required': 'الرجاء إدخال رقم الهاتف.',
        },
        widget=forms.TextInput(attrs={
            'class': 'w-full rounded-lg border border-outline-variant bg-surface px-md py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md rtl dir-rtl pr-xl',
            'placeholder': 'أدخل رقم هاتفك',
            'dir': 'ltr'
        })
    )

    password = forms.CharField(
        label='كلمة المرور',
        error_messages={
            'required': 'الرجاء إدخال كلمة المرور.',
        },
        widget=forms.PasswordInput(attrs={
            'class': 'w-full rounded-lg border border-outline-variant bg-surface px-md py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md rtl dir-rtl pr-xl',
            'placeholder': 'أدخل كلمة المرور'
        })
    )

    error_messages = {
        'invalid_login': 'رقم الهاتف أو كلمة المرور غير صحيحة.',
        'inactive': 'هذا الحساب موقوف. تواصل مع الإدارة.',
    }

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if username:
            username = re.sub(r'\D', '', username)
        return username


# =========================================================
# CONCOURS FORMS
# =========================================================

class ConcoursForm(forms.ModelForm):
    class Meta:
        model = Concours
        fields = ['name', 'slug', 'description', 'concours_type', 'price',
                  'duration_minutes', 'status', 'instructions']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': 'اسم المسابقة'
            }),
            'slug': forms.TextInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': 'slug-url'
            }),
            'description': forms.Textarea(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'rows': 4,
                'placeholder': 'وصف المسابقة'
            }),
            'concours_type': forms.TextInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': 'نوع المسابقة'
            }),
            'price': forms.NumberInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': '0.00'
            }),
            'duration_minutes': forms.NumberInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': '60'
            }),
            'status': forms.Select(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md'
            }),
            'instructions': forms.Textarea(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'rows': 3,
                'placeholder': 'تعليمات المسابقة'
            }),
        }

    def clean_slug(self):
        slug = self.cleaned_data.get('slug')
        if Concours.objects.filter(slug=slug).exclude(pk=self.instance.pk if self.instance else None).exists():
            raise ValidationError('هذا الرابط موجود بالفعل.')
        return slug


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ['question_text', 'explanation', 'points', 'order']
        widgets = {
            'question_text': forms.Textarea(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'rows': 3,
                'placeholder': 'نص السؤال'
            }),
            'explanation': forms.Textarea(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'rows': 2,
                'placeholder': 'شرح الإجابة (اختياري)'
            }),
            'points': forms.NumberInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': '1'
            }),
            'order': forms.NumberInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': '0'
            }),
        }


class ChoiceForm(forms.ModelForm):
    class Meta:
        model = Choice
        fields = ['text', 'is_correct', 'order']
        widgets = {
            'text': forms.TextInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': 'نص الإجابة'
            }),
            'is_correct': forms.CheckboxInput(attrs={
                'class': 'w-5 h-5 text-primary bg-surface border-outline-variant rounded focus:ring-primary focus:ring-2'
            }),
            'order': forms.NumberInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': '0'
            }),
        }


class ResourceForm(forms.ModelForm):
    class Meta:
        model = Resource
        fields = ['title', 'resource_type', 'description', 'url', 'file']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': 'عنوان المصدر'
            }),
            'resource_type': forms.Select(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md'
            }),
            'description': forms.Textarea(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'rows': 3,
                'placeholder': 'وصف المصدر'
            }),
            'url': forms.URLInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': 'https://'
            }),
            'file': forms.ClearableFileInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md'
            }),
        }


# =========================================================
# ADMIN USER FORM
# =========================================================

class AdminUserForm(forms.ModelForm):
    """Form for admin to create/edit users"""
    full_name = forms.CharField(
        max_length=150,
        required=True,
        label='الاسم الكامل',
        error_messages={'required': 'الرجاء إدخال الاسم الكامل.'},
        widget=forms.TextInput(attrs={
            'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
            'placeholder': 'الاسم الكامل'
        })
    )

    password = forms.CharField(
        required=False,
        label='كلمة المرور',
        widget=forms.PasswordInput(attrs={
            'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
            'placeholder': 'اتركه فارغاً لعدم التغيير'
        })
    )

    class Meta:
        model = User
        fields = ['phone_number', 'email', 'role', 'is_active']
        widgets = {
            'phone_number': forms.TextInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': 'رقم الهاتف',
                'dir': 'ltr'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md',
                'placeholder': 'email@example.com',
                'dir': 'ltr'
            }),
            'role': forms.Select(attrs={
                'class': 'w-full rounded-lg border border-outline-variant bg-surface px-4 py-3 text-on-surface focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none transition-colors font-body-md text-body-md'
            }),
            'is_active': forms.CheckboxInput(attrs={
                'class': 'w-5 h-5 text-primary bg-surface border-outline-variant rounded focus:ring-primary focus:ring-2'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['full_name'].initial = self.instance.get_full_name()

    def clean_phone_number(self):
        phone = self.cleaned_data.get('phone_number')
        if phone:
            phone = re.sub(r'\D', '', phone)
            if len(phone) < 8:
                raise ValidationError('رقم الهاتف يجب أن يكون 8 أرقام على الأقل.')
            if User.objects.filter(phone_number=phone).exclude(pk=self.instance.pk if self.instance else None).exists():
                raise ValidationError('رقم الهاتف مستخدم بالفعل.')
        return phone

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data['phone_number']
        user.first_name = self.cleaned_data['full_name']
        user.phone_number = self.cleaned_data['phone_number']

        if self.cleaned_data.get('password'):
            user.set_password(self.cleaned_data['password'])

        if commit:
            user.save()
        return user


class UserFilterForm(forms.Form):
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'w-full bg-surface-container-low border border-outline-variant rounded-lg pl-sm pr-10 py-2 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary font-body-md text-body-md',
            'placeholder': 'البحث بالاسم، الهاتف، أو البريد...'
        })
    )
    status = forms.ChoiceField(
        required=False,
        choices=[('', 'كل الحالات'), ('active', 'نشط'), ('inactive', 'موقوف')],
        widget=forms.Select(attrs={
            'class': 'bg-surface-container-lowest border border-outline-variant rounded-lg px-sm py-2 font-label-md text-label-md focus:border-primary focus:outline-none min-w-[120px]'
        })
    )
    role = forms.ChoiceField(
        required=False,
        choices=[('', 'كل الأدوار'), ('student', 'طالب'), ('admin', 'مشرف')],
        widget=forms.Select(attrs={
            'class': 'bg-surface-container-lowest border border-outline-variant rounded-lg px-sm py-2 font-label-md text-label-md focus:border-primary focus:outline-none min-w-[120px]'
        })
    )


# =========================================================
# PAYMENT FORMS
# =========================================================

class PaymentForm(forms.ModelForm):
    screenshot_url = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'screenshot_url'})
    )

    class Meta:
        model = Payment
        fields = ['user', 'concours', 'amount', 'status', 'payment_method',
                  'transaction_reference', 'notes', 'screenshot_url']
        widgets = {
            'user': forms.Select(attrs={
                'class': 'w-full bg-surface-container-lowest border border-outline-variant rounded-lg py-2 px-3 appearance-none focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary font-body-md text-on-surface'
            }),
            'concours': forms.Select(attrs={
                'class': 'w-full bg-surface-container-lowest border border-outline-variant rounded-lg py-2 px-3 appearance-none focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary font-body-md text-on-surface'
            }),
            'amount': forms.NumberInput(attrs={
                'class': 'w-full bg-surface-container-lowest border border-outline-variant rounded-lg py-2 px-3 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary font-body-md text-on-surface',
                'placeholder': '0.00'
            }),
            'status': forms.Select(attrs={
                'class': 'w-full bg-surface-container-lowest border border-outline-variant rounded-lg py-2 px-3 appearance-none focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary font-body-md text-on-surface'
            }),
            'payment_method': forms.Select(attrs={
                'class': 'w-full bg-surface-container-lowest border border-outline-variant rounded-lg py-2 px-3 appearance-none focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary font-body-md text-on-surface'
            }),
            'transaction_reference': forms.TextInput(attrs={
                'class': 'w-full bg-surface-container-lowest border border-outline-variant rounded-lg py-2 px-3 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary font-body-md text-on-surface',
                'placeholder': 'رقم العملية'
            }),
            'notes': forms.Textarea(attrs={
                'class': 'w-full bg-surface-container-lowest border border-outline-variant rounded-lg py-2 px-3 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary font-body-md text-on-surface',
                'rows': 3,
                'placeholder': 'ملاحظات إدارية'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['user'].queryset = User.objects.filter(role='student')
        if self.instance.pk:
            self.fields['amount'].initial = self.instance.amount


class PaymentFilterForm(forms.Form):
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'w-full bg-surface-container-low border border-outline-variant rounded-lg pl-sm pr-10 py-2 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary font-body-md text-body-md',
            'placeholder': 'البحث باسم المستخدم أو رقم العملية...'
        })
    )
    status = forms.ChoiceField(
        required=False,
        choices=[('', 'كل الحالات'), ('pending', 'معلق'), ('approved', 'مكتمل'), ('rejected', 'مرفوض')],
        widget=forms.Select(attrs={
            'class': 'bg-surface-container-lowest border border-outline-variant rounded-lg px-sm py-2 font-label-md text-label-md focus:border-primary focus:outline-none min-w-[120px]'
        })
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'bg-surface-container-lowest border border-outline-variant rounded-lg px-sm py-2 font-label-md text-label-md focus:border-primary focus:outline-none',
            'type': 'date'
        })
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'bg-surface-container-lowest border border-outline-variant rounded-lg px-sm py-2 font-label-md text-label-md focus:border-primary focus:outline-none',
            'type': 'date'
        })
    )
from django import forms
from .models import Notification, User


class NotificationForm(forms.ModelForm):
    class Meta:
        model = Notification
        fields = [
            'title',
            'message',
            'notification_type',
            'target_audience',
            'link_url',
            'icon',
            'image_url',
            'is_active',
            'specific_users',
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'w-full px-3 py-2 border border-outline-variant rounded-lg focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary',
                'placeholder': 'مثال: 🎉 عرض جديد بخصم 50%',
                'maxlength': 200,
            }),
            'message': forms.Textarea(attrs={
                'class': 'w-full px-3 py-2 border border-outline-variant rounded-lg focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary',
                'rows': 4,
                'placeholder': 'اكتب محتوى الإشعار هنا...',
            }),
            'notification_type': forms.Select(attrs={
                'class': 'w-full px-3 py-2 border border-outline-variant rounded-lg focus:outline-none focus:border-primary bg-surface-container-lowest',
            }),
            'target_audience': forms.Select(attrs={
                'class': 'w-full px-3 py-2 border border-outline-variant rounded-lg focus:outline-none focus:border-primary bg-surface-container-lowest',
                'id': 'id_target_audience',
            }),
            'link_url': forms.TextInput(attrs={
                'class': 'w-full px-3 py-2 border border-outline-variant rounded-lg focus:outline-none focus:border-primary',
                'placeholder': '/dashboard/ أو /c/my-concours/ (اختياري)',
            }),
            'icon': forms.TextInput(attrs={
                'class': 'w-full px-3 py-2 border border-outline-variant rounded-lg focus:outline-none focus:border-primary',
                'placeholder': 'مثال: emoji_events, local_fire_department',
                'id': 'id_icon',
            }),
            'image_url': forms.URLInput(attrs={
                'class': 'w-full px-3 py-2 border border-outline-variant rounded-lg focus:outline-none focus:border-primary',
                'placeholder': 'https://... (اختياري)',
            }),
            'is_active': forms.CheckboxInput(attrs={
                'class': 'w-4 h-4 text-primary border-outline-variant rounded focus:ring-primary',
            }),
            'specific_users': forms.SelectMultiple(attrs={
                'class': 'w-full px-3 py-2 border border-outline-variant rounded-lg focus:outline-none focus:border-primary',
                'id': 'id_specific_users',
                'size': 8,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['specific_users'].queryset = User.objects.filter(
            role='student'
        ).order_by('first_name', 'last_name')
        self.fields['specific_users'].required = False
        self.fields['specific_users'].help_text = (
            'اختر المستخدمين (اضغط Ctrl أو Cmd للاختيار المتعدد) — '
            'يُستخدم فقط عند اختيار "مستخدمين محددين".'
        )
        self.fields['icon'].required = False
        self.fields['image_url'].required = False
        self.fields['link_url'].required = False