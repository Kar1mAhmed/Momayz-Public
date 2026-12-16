"""
Admin setup: register the FAQ, hide third-party models the operators never
touch, and brand the admin site.
"""

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount, SocialApp, SocialToken
from django.contrib import admin
from django.contrib.auth.models import Group
from django.contrib.sites.models import Site
from django_celery_beat.models import (
    ClockedSchedule,
    CrontabSchedule,
    IntervalSchedule,
    PeriodicTask,
    SolarSchedule,
)
from django_celery_results.models import GroupResult, TaskResult
from rest_framework.authtoken.models import TokenProxy

from .models import QA

admin.site.register(QA)

for model in (
    TaskResult,
    GroupResult,
    IntervalSchedule,
    CrontabSchedule,
    SolarSchedule,
    ClockedSchedule,
    PeriodicTask,
    Group,
    TokenProxy,
    EmailAddress,
    SocialApp,
    SocialAccount,
    SocialToken,
    Site,
):
    if admin.site.is_registered(model):
        admin.site.unregister(model)

admin.site.site_header = "Momayz Admin"
admin.site.site_title = "Momayz Admin"
