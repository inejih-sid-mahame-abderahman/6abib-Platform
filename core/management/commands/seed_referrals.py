# core/management/commands/seed_referrals.py
from django.core.management.base import BaseCommand
from core.models import User, ReferralCode, Naje7Credit

class Command(BaseCommand):
    help = 'Initialize referral codes for all users'
    
    def handle(self, *args, **options):
        # Create referral codes for all users that don't have one
        users = User.objects.filter(referral_code__isnull=True)
        count = 0
        for user in users:
            # Generate unique code
            import random
            import string
            base = user.username[:6].upper()
            code = base + ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
            
            # Ensure uniqueness
            while ReferralCode.objects.filter(code=code).exists():
                code = base + ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
            
            ReferralCode.objects.create(user=user, code=code)
            
            # Create credit balance
            Naje7Credit.objects.get_or_create(user=user)
            count += 1
        
        self.stdout.write(self.style.SUCCESS(f'✅ Created referral codes for {count} users'))