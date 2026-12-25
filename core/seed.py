import os, sys, django
from pathlib import Path

# --- Make project root importable ---
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "naje7.settings")
django.setup()

from core.models import User, Concours, ConcoursAccess

PHONE      = "36015211"
WRONG_SLUG = "comptabilite-generale-l1-s1-tronc-commun"
GOOD_SLUG  = "microeconomie-l1-s1-tronc-commun"

u = User.objects.get(phone_number=PHONE)
print("user:", u.username, u.get_full_name())

n = ConcoursAccess.objects.filter(
    user=u, concours__slug=WRONG_SLUG
).update(is_active=False)
print(f"revoked Comptabilité: {n} row(s)")

micro = Concours.objects.get(slug=GOOD_SLUG)
ConcoursAccess.objects.update_or_create(
    user=u, concours=micro, defaults=dict(is_active=True)
)
print("granted Microéconomie")

for a in ConcoursAccess.objects.filter(user=u).select_related("concours"):
    print(" ", a.concours.slug, "| active:", a.is_active)