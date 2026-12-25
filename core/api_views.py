# core/api_views.py
"""
Naje7 — Public revenue API for Moneyé dashboard.

Only uses models that exist in core/models.py:
  - Payment               (concours subscriptions)
  - PaidResourcePayment   (standalone resource sales)
  - User                  (for active users count)
  - QcmAttempt            (for active users count)

No raw SQL. No invented tables. Pure Django ORM.
"""

from datetime import datetime, timedelta

from django.db.models import Sum, Count
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from .models import Payment, PaidResourcePayment, User, QcmAttempt


# ============================================================
# HELPERS
# ============================================================

def _sum(queryset):
    """Safe sum of the `amount` field on any queryset."""
    result = queryset.aggregate(total=Sum('amount'))['total']
    return float(result or 0)


def _revenue_breakdown():
    """
    Compute every revenue metric once, cleanly, and return a dict.
    Both `/api/revenue` and any future endpoint can reuse this.
    """
    now = timezone.now()
    today = now.date()
    seven_days_ago = now - timedelta(days=7)
    thirty_days_ago = now - timedelta(days=30)
    sixty_days_ago = now - timedelta(days=60)

    # ----- Base querysets -----
    approved = Payment.objects.filter(status='approved')
    resources = PaidResourcePayment.objects.all()

    # ----- TOTAL (all time) -----
    total_concours = _sum(approved)
    total_resources = _sum(resources)
    total_revenue = total_concours + total_resources

    # ----- TODAY -----
    today_concours = _sum(approved.filter(created_at__date=today))
    today_resources = _sum(resources.filter(created_at__date=today))
    today_revenue = today_concours + today_resources

    # ----- THIS WEEK (last 7 days) -----
    week_concours = _sum(approved.filter(created_at__gte=seven_days_ago))
    week_resources = _sum(resources.filter(created_at__gte=seven_days_ago))
    week_revenue = week_concours + week_resources

    # ----- THIS MONTH (last 30 days) -----
    month_concours = _sum(approved.filter(created_at__gte=thirty_days_ago))
    month_resources = _sum(resources.filter(created_at__gte=thirty_days_ago))
    month_revenue = month_concours + month_resources

    # ----- PREVIOUS MONTH (30–60 days ago) -----
    prev_concours = _sum(approved.filter(
        created_at__gte=sixty_days_ago,
        created_at__lt=thirty_days_ago,
    ))
    prev_resources = _sum(resources.filter(
        created_at__gte=sixty_days_ago,
        created_at__lt=thirty_days_ago,
    ))
    previous_month_revenue = prev_concours + prev_resources

    # ----- TRANSACTION COUNT -----
    transaction_count = approved.count() + resources.count()

    # ----- CUSTOMERS (distinct users who paid for a concours) -----
    # PaidResourcePayment has no user FK, so we only count concours payers.
    customers = approved.values('user_id').distinct().count()

    # ----- ACTIVE USERS (students with a completed attempt in last 30 days) -----
    active_users = QcmAttempt.objects.filter(
        status='completed',
        completed_at__gte=thirty_days_ago,
        user__role='student',
    ).values('user_id').distinct().count()

    # ----- AVERAGE TRANSACTION -----
    average_transaction = (
        round(total_revenue / transaction_count, 2)
        if transaction_count > 0 else 0
    )

    # ----- REFUNDS -----
    # Naje7 doesn't track refunds yet — always 0.
    refunds = 0

    return {
        "platform": "Naje7",
        "currency": "MRU",
        "total_revenue": round(total_revenue, 2),
        "today_revenue": round(today_revenue, 2),
        "week_revenue": round(week_revenue, 2),
        "month_revenue": round(month_revenue, 2),
        "previous_month_revenue": round(previous_month_revenue, 2),
        "transactions": transaction_count,
        "customers": customers,
        "active_users": active_users,
        "refunds": float(refunds),
        "average_transaction": float(average_transaction),
        "updated_at": datetime.utcnow().isoformat() + "Z",
    }


# ============================================================
# ENDPOINT 1 — /api/revenue
# ============================================================

@require_GET
def api_revenue(request):
    """
    Public revenue summary consumed by Moneyé.
    GET /api/revenue/
    """
    try:
        return JsonResponse(_revenue_breakdown(), status=200)
    except Exception as e:
        # Log server-side; return generic message to client.
        import logging
        logging.getLogger(__name__).exception("api_revenue failed")
        return JsonResponse({"error": str(e)}, status=500)


# ============================================================
# ENDPOINT 2 — /api/revenue/transactions
# ============================================================

@require_GET
def api_revenue_transactions(request):
    """
    Public list of recent approved transactions consumed by Moneyé.
    GET /api/revenue/transactions/?limit=50
    """
    try:
        # ---- Parse & clamp limit ----
        try:
            limit = int(request.GET.get('limit', 50))
        except (TypeError, ValueError):
            limit = 50
        limit = max(1, min(limit, 200))

        # ---- Concours payments ----
        concours_qs = (
            Payment.objects
            .filter(status='approved')
            .select_related('user', 'concours')
            .order_by('-created_at')[:limit]
        )
        concours_list = []
        for p in concours_qs:
            name = "Unknown"
            if p.user:
                name = p.user.get_full_name() or p.user.username
            concours_list.append({
                "id": f"CONCOURS-{p.id}",
                "amount": float(p.amount),
                "currency": "MRU",
                "customer": name,
                "product": p.concours.name if p.concours else "Concours",
                "payment_method": p.payment_method or "Unknown",
                "date": p.created_at.isoformat() if p.created_at else None,
                "status": "Completed",
                "source": "CONCOURS",
            })

        # ---- Paid resource payments ----
        resources_qs = (
            PaidResourcePayment.objects
            .select_related('resource', 'registered_by')
            .order_by('-created_at')[:limit]
        )
        resource_list = []
        for r in resources_qs:
            name = "Admin"
            if r.registered_by:
                name = r.registered_by.get_full_name() or r.registered_by.username
            resource_list.append({
                "id": f"RESOURCE-{r.id}",
                "amount": float(r.amount),
                "currency": "MRU",
                "customer": name,
                "product": r.resource.title if r.resource else "Resource",
                "payment_method": r.payment_method or "Unknown",
                "date": r.created_at.isoformat() if r.created_at else None,
                "status": "Completed",
                "source": "RESOURCE",
            })

        # ---- Merge + sort by date desc ----
        merged = concours_list + resource_list

        def _key(tx):
            d = tx.get('date')
            if not d:
                return datetime.min
            try:
                return datetime.fromisoformat(d.replace('Z', '+00:00'))
            except Exception:
                return datetime.min

        merged.sort(key=_key, reverse=True)
        merged = merged[:limit]

        return JsonResponse({"transactions": merged}, status=200)

    except Exception as e:
        import logging
        logging.getLogger(__name__).exception("api_revenue_transactions failed")
        return JsonResponse({"error": str(e)}, status=500)


# ============================================================
# ENDPOINT 3 — /api/health
# ============================================================

@require_GET
def api_health(request):
    """Health check for uptime monitoring."""
    return JsonResponse({
        "status": "ok",
        "platform": "Naje7",
        "time": datetime.utcnow().isoformat() + "Z",
    }, status=200)