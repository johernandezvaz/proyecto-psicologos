from django.urls import path
from accounts import security
from accounts.views import auth, password_reset, profile, two_factor

urlpatterns = [
    path('login/', auth.LoginView.as_view(), name='login'),
    path('logout/', auth.LogoutView.as_view(), name='logout'),
    path('session/keepalive/', security.SessionKeepAliveView.as_view(), name='session_keepalive'),
    path('login/verify/', two_factor.LoginVerifyView.as_view(), name='login_verify'),
    path('profile/two-factor/', two_factor.TwoFactorSetupView.as_view(), name='two_factor_setup'),
    path('profile/two-factor/disable/', two_factor.TwoFactorDisableView.as_view(), name='two_factor_disable'),
    path('profile/two-factor/recovery-codes/', two_factor.RecoveryCodesView.as_view(), name='two_factor_recovery'),
    path('password/reset/', password_reset.PasswordResetView.as_view(), name='password_reset'),
    path('password/reset/sent/', password_reset.PasswordResetDoneView.as_view(), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', password_reset.PasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('reset/done/', password_reset.PasswordResetCompleteView.as_view(), name='password_reset_complete'),
    path('register/', auth.RegisterView.as_view(), name='register'),
    path('profile/', profile.ProfileView.as_view(), name='profile'),
    path('profile/activity/', profile.AccountActivityView.as_view(), name='account_activity'),
    path('profile/edit/', profile.ProfileEditView.as_view(), name='profile_edit'),
    path('profile/password/', profile.PasswordChangeView.as_view(), name='password_change'),
    path('', profile.DashboardView.as_view(), name='dashboard'),
]