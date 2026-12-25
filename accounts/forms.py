from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
# https://stackoverflow.com/questions/55369645/how-to-customize-default-auth-login-form-in-django/55369791
from django import forms
from django.forms.fields import CharField
from django.forms.widgets import PasswordInput
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Submit, Row, Column, Field, HTML, Div
from crispy_forms.bootstrap import PrependedText


class UserLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super(UserLoginForm, self).__init__(*args, **kwargs)

    username = forms.CharField(label='用户名')
    password = forms.CharField(label='密码', widget=forms.PasswordInput())


class PasswordChangeCustomForm(PasswordChangeForm):
    error_css_class = 'has-error'
    error_messages = {'password_incorrect': "原密码输入有误"}
    old_password = CharField(
        required=True,
        label='当前密码',
        widget=PasswordInput(attrs={'class': 'form-control'}),
        error_messages={'required': '请输入当前密码'})

    new_password1 = CharField(
        required=True,
        label='新密码',
        widget=PasswordInput(attrs={'class': 'form-control'}),
        error_messages={'required': '请输入新密码'})
    new_password2 = CharField(
        required=True,
        label='确认新密码',
        widget=PasswordInput(attrs={'class': 'form-control'}),
        error_messages={'required': '请再次输入新密码'})

    helper = FormHelper()
    helper.label_class = 'col-lg-3'
    helper.field_class = 'col-lg-6'
    helper.layout = Layout(
        'old_password',
        'new_password1',
        'new_password2',
        Submit('submit', '修改密码'),
    )
