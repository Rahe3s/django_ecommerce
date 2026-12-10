import logging

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_POST

from . import otp
from .forms import LoginForms, regForms
from .models import User_Details

logger = logging.getLogger(__name__)


def registration(request):
    if request.method == 'POST':
        regform = regForms(request.POST)
        if regform.is_valid():
            data = regform.cleaned_data
            # Keep the registration details until the phone number is
            # verified. The password is stored already hashed, never in plain text.
            request.session['pending_registration'] = {
                'first_name': data['first_name'],
                'last_name': data['last_name'],
                'email': data['email'],
                'phone': data['phone'],
                'password_hash': make_password(data['password']),
            }
            try:
                otp.issue(request.session, 'register', data['phone'])
            except Exception:
                logger.exception('Sending registration OTP failed')
                messages.error(request, 'We could not send the OTP. Please try again later.')
                return render(request, 'accounts/registration.html', {'regform': regform})

            messages.success(request, 'Verify! An OTP has been sent to your phone.')
            return redirect('otp_verification')
    else:
        regform = regForms()

    return render(request, 'accounts/registration.html', {'regform': regform})


def otp_verification(request):
    if request.method == 'POST':
        pending = request.session.get('pending_registration')
        try:
            phone = otp.verify(request.session, 'register', request.POST.get('otp'))
        except otp.OTPError as e:
            messages.error(request, str(e))
            return render(request, 'accounts/otp.html')

        if not pending or pending['phone'] != phone:
            messages.error(request, 'Your session has expired. Please register again.')
            return redirect('registration')

        if User_Details.objects.filter(phone=phone).exists():
            messages.error(request, 'This phone number is already registered.')
            return redirect('login_page')

        user = get_user_model()(
            first_name=pending['first_name'],
            last_name=pending['last_name'],
            phone=phone,
            email=pending['email'],
            password=pending['password_hash'],
        )
        user.save()
        del request.session['pending_registration']

        messages.success(request, "Registration successful. You can now log in.")
        return redirect('login_page')

    return render(request, 'accounts/otp.html')


def _safe_next_url(request):
    next_url = request.POST.get('next') or request.GET.get('next')
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()},
                                                    require_https=request.is_secure()):
        return next_url
    return None


@cache_control(no_cache=True, must_revalidate=True, no_store=True)
def login_page(request):
    if request.user.is_authenticated:
        return redirect('admin_dashboard' if request.user.is_staff else 'home')

    if request.method == 'POST':
        loginform = LoginForms(request.POST)
        if loginform.is_valid():
            user = authenticate(request, phone=loginform.cleaned_data['phone'],
                                password=loginform.cleaned_data['password'])
            if user is not None:
                login(request, user)
                messages.success(request, f"Welcome back, {user.first_name}!")
                return redirect(_safe_next_url(request) or ('admin_dashboard' if user.is_staff else 'home'))
            messages.error(request, "Invalid phone number or password.")
        else:
            messages.error(request, "Please correct the highlighted errors.")
    else:
        loginform = LoginForms()

    return render(request, 'accounts/login.html', {'loginform': loginform, 'next': _safe_next_url(request) or ''})


@require_POST
@cache_control(no_cache=True, must_revalidate=True, no_store=True)
def logout_page(request):
    logout(request)
    messages.success(request, "You have been successfully logged out.")
    return redirect('login_page')


GENERIC_RESET_MESSAGE = "If this phone number is registered, an OTP has been sent to it."


def forget_password(request):
    if request.method == 'POST':
        phone = (request.POST.get('phone') or '').strip()
        # Same message whether or not the number exists, so this page cannot
        # be used to find out who has an account.
        if User_Details.objects.filter(phone=phone, is_active=True).exists():
            try:
                otp.issue(request.session, 'reset', phone)
            except Exception:
                logger.exception('Sending reset OTP failed')
                messages.error(request, "Failed to send OTP. Please try again later.")
                return render(request, 'accounts/reset_password_request.html')
        messages.success(request, GENERIC_RESET_MESSAGE)
        return redirect('reset_password')

    return render(request, 'accounts/reset_password_request.html')


def reset_password(request):
    if request.method == 'POST':
        new_password = request.POST.get('new_password') or ''
        if new_password != request.POST.get('confirm_password'):
            messages.error(request, "Passwords do not match.")
            return render(request, 'accounts/reset_password.html')

        pending = request.session.get('otp_reset')
        user = User_Details.objects.filter(phone=pending['phone']).first() if pending else None
        if user is None:
            messages.error(request, "Your session has expired. Please request a new OTP.")
            return redirect('forget_password')

        # Check password strength before using up the OTP, so a weak password
        # does not waste the code.
        try:
            validate_password(new_password, user=user)
        except ValidationError as e:
            for error in e.messages:
                messages.error(request, error)
            return render(request, 'accounts/reset_password.html')

        try:
            otp.verify(request.session, 'reset', request.POST.get('otp'))
        except otp.OTPError as e:
            messages.error(request, str(e))
            return render(request, 'accounts/reset_password.html')

        user.set_password(new_password)
        user.save()
        messages.success(request, "Password reset successfully. You can now log in.")
        return redirect('login_page')

    return render(request, 'accounts/reset_password.html')
