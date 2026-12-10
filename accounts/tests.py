from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts import otp
from ecom_proj1.testing import make_user

User = get_user_model()

VALID_REGISTRATION = {
    'first_name': 'Asha', 'last_name': 'Nair', 'phone': '9876543210',
    'email': 'asha@example.com', 'password': 'Tr1cky-Passw0rd', 'confirm_password': 'Tr1cky-Passw0rd',
}


def sent_code(send_sms_mock):
    """Pull the 6-digit code out of the last (mocked) SMS."""
    return send_sms_mock.call_args.args[1].split()[-1]


class LogoutTests(TestCase):
    def test_logout_requires_post(self):
        self.client.force_login(make_user())
        self.assertEqual(self.client.get(reverse('logout_page')).status_code, 405)
        self.client.post(reverse('logout_page'))
        self.assertNotIn('_auth_user_id', self.client.session)


class UserManagerTests(TestCase):
    def test_create_user_and_superuser(self):
        user = User.objects.create_user(phone='9000000001', password='x-Strong-123')
        self.assertTrue(user.check_password('x-Strong-123'))
        self.assertFalse(user.is_staff)
        admin = User.objects.create_superuser(phone='9000000002', password='x-Strong-123')
        self.assertTrue(admin.is_staff and admin.is_superuser)

    def test_createsuperuser_command_works(self):
        with mock.patch.dict('os.environ', {'DJANGO_SUPERUSER_PASSWORD': 'x-Strong-123'}):
            call_command('createsuperuser', '--noinput', phone='9000000003', verbosity=0)
        self.assertTrue(User.objects.get(phone='9000000003').is_superuser)


@mock.patch('accounts.otp.send_sms')
class RegistrationTests(TestCase):
    def test_full_registration_flow(self, send_sms):
        self.client.post(reverse('registration'), VALID_REGISTRATION)
        pending = self.client.session['pending_registration']
        self.assertNotIn('password', pending)  # only a hash is kept
        self.assertTrue(pending['password_hash'].startswith(('md5$', 'pbkdf2_')))

        self.client.post(reverse('otp_verification'), {'otp': sent_code(send_sms)})
        user = User.objects.get(phone='9876543210')
        self.assertTrue(user.check_password('Tr1cky-Passw0rd'))

    def test_weak_password_is_rejected(self, send_sms):
        data = dict(VALID_REGISTRATION, password='12345678', confirm_password='12345678')
        response = self.client.post(reverse('registration'), data)
        self.assertTrue(response.context['regform'].errors.get('password'))
        send_sms.assert_not_called()

    def test_otp_attempts_are_limited(self, send_sms):
        self.client.post(reverse('registration'), VALID_REGISTRATION)
        code = sent_code(send_sms)
        for _ in range(otp.OTP_MAX_ATTEMPTS):
            self.client.post(reverse('otp_verification'), {'otp': '000000'})
        # Even the right code no longer works.
        self.client.post(reverse('otp_verification'), {'otp': code})
        self.assertFalse(User.objects.filter(phone='9876543210').exists())

    def test_expired_otp_is_rejected(self, send_sms):
        self.client.post(reverse('registration'), VALID_REGISTRATION)
        session = self.client.session
        session['otp_register']['created_at'] = (timezone.now() - timedelta(minutes=5)).isoformat()
        session.save()
        self.client.post(reverse('otp_verification'), {'otp': sent_code(send_sms)})
        self.assertFalse(User.objects.filter(phone='9876543210').exists())


@mock.patch('accounts.otp.send_sms')
class PasswordResetTests(TestCase):
    def test_reset_flow(self, send_sms):
        user = make_user()
        self.client.post(reverse('forget_password'), {'phone': user.phone})
        self.client.post(reverse('reset_password'), {
            'otp': sent_code(send_sms), 'new_password': 'N3w-Secure-pass', 'confirm_password': 'N3w-Secure-pass'})
        user.refresh_from_db()
        self.assertTrue(user.check_password('N3w-Secure-pass'))

    def test_unknown_phone_gets_same_message_and_no_sms(self, send_sms):
        response = self.client.post(reverse('forget_password'), {'phone': '9111111111'}, follow=True)
        self.assertContains(response, 'If this phone number is registered')
        send_sms.assert_not_called()

    def test_reset_without_session_does_not_crash(self, send_sms):
        response = self.client.post(reverse('reset_password'), {
            'otp': '123456', 'new_password': 'N3w-Secure-pass', 'confirm_password': 'N3w-Secure-pass'})
        self.assertRedirects(response, reverse('forget_password'), fetch_redirect_response=False)

    def test_weak_new_password_rejected(self, send_sms):
        user = make_user()
        self.client.post(reverse('forget_password'), {'phone': user.phone})
        self.client.post(reverse('reset_password'), {
            'otp': sent_code(send_sms), 'new_password': 'password', 'confirm_password': 'password'})
        user.refresh_from_db()
        self.assertFalse(user.check_password('password'))


class LoginTests(TestCase):
    def test_login_redirects_to_safe_next_only(self):
        user = make_user(password='Str0ng-pass-123')
        creds = {'phone': user.phone, 'password': 'Str0ng-pass-123'}
        response = self.client.post(reverse('login_page'), dict(creds, next='/profile/your_orders/'))
        self.assertRedirects(response, '/profile/your_orders/', fetch_redirect_response=False)

        self.client.logout()
        response = self.client.post(reverse('login_page'), dict(creds, next='https://evil.example.com/'))
        self.assertRedirects(response, reverse('home'), fetch_redirect_response=False)

    def test_blocked_user_cannot_log_in(self):
        user = make_user(password='Str0ng-pass-123', is_active=False)
        self.client.post(reverse('login_page'), {'phone': user.phone, 'password': 'Str0ng-pass-123'})
        self.assertNotIn('_auth_user_id', self.client.session)


class EditProfileTests(TestCase):
    def test_phone_cannot_be_changed(self):
        user = make_user()
        original = user.phone
        self.client.force_login(user)
        self.client.post(reverse('edit_profile'), {
            'first_name': 'New', 'last_name': 'Name', 'email': 'new@example.com', 'phone': '9999999999'})
        user.refresh_from_db()
        self.assertEqual(user.phone, original)
        self.assertEqual(user.first_name, 'New')
