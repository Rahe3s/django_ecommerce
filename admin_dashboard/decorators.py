from django.contrib.auth.decorators import user_passes_test


def _is_active_staff(user):
    return user.is_authenticated and user.is_active and user.is_staff


# Every custom-dashboard view must be wrapped with this. Non-staff users
# (including anonymous visitors) are redirected to the login page.
staff_required = user_passes_test(_is_active_staff, login_url='login_page')
