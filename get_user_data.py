import os
import sys
import django

# Set up Django environment
sys.path.append(r'C:\Users\HP\OneDrive\Videos\moeny making challenge\naje7')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'naje7.settings')
django.setup()

from core.models import User, Payment, ConcoursAccess, QcmAttempt, UserAnswer, QcmFeedback, ChatSession, ChatMessage, AIPracticeSession, Concours

def get_user_data():
    """Get all data for user 'try' with phone '46517612'"""
    
    print("="*80)
    print("🔍 SEARCHING FOR USER...")
    print("="*80)
    
    # Try to find user
    user = None
    
    # Try by username
    try:
        user = User.objects.get(username='try')
        print(f"✅ Found user by username: 'try'")
    except User.DoesNotExist:
        print(f"❌ No user found with username: 'try'")
    
    # If not found, try by phone
    if not user:
        try:
            user = User.objects.get(phone_number='46517612')
            print(f"✅ Found user by phone: '46517612'")
        except User.DoesNotExist:
            print(f"❌ No user found with phone: '46517612'")
    
    if not user:
        print("\n❌ User not found. Here are all users in the system:")
        users = User.objects.all()
        for u in users:
            print(f"  • ID: {u.id}, Username: {u.username}, Phone: {u.phone_number}, Email: {u.email}")
        return
    
    # Display user information
    print("\n" + "="*80)
    print(f"📊 USER INFORMATION: {user.username}")
    print("="*80)
    
    # Basic Info
    print("\n👤 BASIC INFO:")
    print("-"*60)
    print(f"ID: {user.id}")
    print(f"Username: {user.username}")
    print(f"Email: {user.email}")
    print(f"Full Name: {user.first_name} {user.last_name}")
    print(f"Phone: {user.phone_number}")
    print(f"Role: {user.role}")
    print(f"Active: {user.is_active}")
    print(f"Staff: {user.is_staff}")
    print(f"Superuser: {user.is_superuser}")
    print(f"Date Joined: {user.date_joined}")
    print(f"Last Login: {user.last_login}")
    print(f"Created: {user.created_at}")
    print(f"Updated: {user.updated_at}")
    
    # Payments
    print("\n💳 PAYMENTS:")
    print("-"*60)
    payments = Payment.objects.filter(user=user).order_by('-created_at')
    if payments.exists():
        print(f"Total: {payments.count()}")
        print(f"Approved: {payments.filter(status='approved').count()}")
        print(f"Pending: {payments.filter(status='pending').count()}")
        print(f"Rejected: {payments.filter(status='rejected').count()}")
        total_amount = sum(p.amount for p in payments if p.status == 'approved')
        print(f"Total Approved Amount: ${total_amount}")
        for p in payments[:10]:
            print(f"  • {p.concours.name}: ${p.amount} ({p.status}) - {p.created_at.strftime('%Y-%m-%d %H:%M')}")
    else:
        print("No payments found")
    
    # Concours Access
    print("\n🔑 CONCOURS ACCESS:")
    print("-"*60)
    access = ConcoursAccess.objects.filter(user=user, is_active=True)
    if access.exists():
        for a in access:
            print(f"  • {a.concours.name} - Active: {a.is_active}")
    else:
        print("No active access")
    
    # QCM Attempts
    print("\n📝 QCM ATTEMPTS:")
    print("-"*60)
    attempts = QcmAttempt.objects.filter(user=user).order_by('-started_at')
    if attempts.exists():
        for a in attempts:
            percent = (a.correct_answers / a.total_questions * 100) if a.total_questions > 0 else 0
            print(f"  • {a.concours.name}")
            print(f"    Score: {a.correct_answers}/{a.total_questions} ({percent:.1f}%)")
            print(f"    Status: {a.status}")
            print(f"    Time: {a.time_spent_seconds}s")
            print(f"    Started: {a.started_at.strftime('%Y-%m-%d %H:%M')}")
    else:
        print("No attempts found")
    
    # Chat Sessions
    print("\n💬 CHAT SESSIONS:")
    print("-"*60)
    sessions = ChatSession.objects.filter(user=user).order_by('-created_at')
    if sessions.exists():
        for s in sessions[:5]:
            print(f"  • {s.title}")
            messages = ChatMessage.objects.filter(session=s).count()
            print(f"    Messages: {messages}")
            print(f"    Created: {s.created_at.strftime('%Y-%m-%d %H:%M')}")
    else:
        print("No chat sessions")
    
    # AI Practice
    print("\n🤖 AI PRACTICE:")
    print("-"*60)
    practice = AIPracticeSession.objects.filter(user=user).order_by('-started_at')
    if practice.exists():
        for p in practice:
            acc = (p.correct_answers / p.questions_asked * 100) if p.questions_asked > 0 else 0
            print(f"  • {p.concours.name}")
            print(f"    Questions: {p.questions_asked}, Correct: {p.correct_answers} ({acc:.1f}%)")
    else:
        print("No AI practice sessions")
    
    # Summary
    print("\n📊 SUMMARY:")
    print("-"*60)
    print(f"Payments: {payments.count()}")
    print(f"Access: {access.count()}")
    print(f"Attempts: {attempts.count()}")
    print(f"Chat Sessions: {sessions.count()}")
    print(f"AI Practice: {practice.count()}")
    
    print("\n" + "="*80)
    print("✅ COMPLETE")
    print("="*80)

if __name__ == "__main__":
    get_user_data()