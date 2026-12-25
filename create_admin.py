# create_admin.py
import os
import sys

# ── Force the correct settings module ──
os.environ['DJANGO_SETTINGS_MODULE'] = 'naje7.settings'

import django
django.setup()

from django.db import connection
from core.models import User


def assert_neon():
    engine = connection.settings_dict.get('ENGINE', '')
    host   = connection.settings_dict.get('HOST', '') or ''
    name   = connection.settings_dict.get('NAME', '') or ''

    print("=" * 60)
    print("DB ENGINE:", engine)
    print("DB HOST  :", host)
    print("DB NAME  :", name)
    print("=" * 60)

    if 'sqlite' in engine.lower():
        print("\n❌ REFUSING: connected to SQLite, not Neon!")
        sys.exit(1)

    if 'neon.tech' not in host:
        print(f"\n❌ REFUSING: host is not Neon! Got: {host!r}")
        sys.exit(1)

    print("✅ Connected to Neon — proceeding.\n")


def create_admin():
    phone    = '31708835'
    password = 'temhidi2026'

    existing = User.objects.filter(phone_number=phone).first()

    if existing:
        print(f"ℹ️  User with phone {phone} already exists — updating.")
        existing.username     = phone
        existing.role         = 'admin'
        existing.is_staff     = True
        existing.is_superuser = True
        existing.is_active    = True
        existing.first_name   = existing.first_name or 'Admin'
        existing.last_name    = existing.last_name  or 'Temhidi'
        existing.set_password(password)
        existing.save()
        print("✅ Admin updated.")
        print(f"   Phone    : {phone}")
        print(f"   Password : {password}")
        return

    User.objects.create_user(
        username=phone,
        phone_number=phone,
        password=password,
        first_name='Admin',
        last_name='Temhidi',
        role='admin',
        is_staff=True,
        is_superuser=True,
        is_active=True,
    )
    print("✅ Admin user created successfully!")
    print(f"   Phone    : {phone}")
    print(f"   Password : {password}")


if __name__ == '__main__':
    assert_neon()
    create_admin()