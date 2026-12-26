from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import redirect, render

from core.roles import COMMITTEE, role_of

from .models import Member


@login_required
def member_list(request):
    if role_of(request.user) == COMMITTEE:
        messages.error(request, "Data anggota tidak tersedia untuk peran ini.")
        return redirect("dashboard")
    q = request.GET.get("q", "").strip()
    members = Member.objects.all()
    if q:
        members = members.filter(Q(name__icontains=q) | Q(member_no__icontains=q) | Q(nik__icontains=q))
    return render(request, "members/list.html", {"members": members[:200], "q": q})
