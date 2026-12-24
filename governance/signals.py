from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .models import Membership


@receiver(user_logged_in)
def capture_access_revision(sender, request, user, **kwargs):
    membership = Membership.objects.filter(user=user).first()
    if membership:
        request.session["access_revision"] = membership.access_revision
