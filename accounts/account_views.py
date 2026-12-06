from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from .account_forms import SellerAccountForm, StyledPasswordChangeForm
from .decorators import seller_required

User = get_user_model()


@seller_required
def account_settings(request):
    # A fresh copy, so a failed form never changes the name shown in the page header.
    account = User.objects.get(pk=request.user.pk)

    if request.method == "POST":
        form = SellerAccountForm(request.POST, instance=account)
        if form.is_valid():
            form.save()
            messages.success(request, "Your account details were saved.")
            return redirect("accounts:account_settings")
    else:
        form = SellerAccountForm(instance=account)

    return render(request, "accounts/account_settings.html", {"form": form})


class SellerPasswordChangeView(SuccessMessageMixin, PasswordChangeView):
    template_name = "accounts/password_change.html"
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy("accounts:account_settings")
    success_message = "Your password was changed."