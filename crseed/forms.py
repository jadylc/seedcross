from django import forms
from .models import CLIENT_TYPES, INDEXER_TYPES, DownloadClient
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Submit, Row, Column, Field, HTML, Div
from crispy_forms.bootstrap import PrependedText


class DownloadClientForm(forms.ModelForm):
    """Form for adding or editing a single download client."""

    password = forms.CharField(
        label='Password', widget=forms.PasswordInput(render_value=True), required=False)

    class Meta:
        model = DownloadClient
        fields = ['name', 'clienttype', 'host', 'port', 'username', 'password', 'enabled']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['host'].widget.attrs['placeholder'] = 'only IP addr'
        self.fields['name'].widget.attrs['placeholder'] = 'e.g. qBittorrent-NAS'
        self.fields['username'].required = False
        self.fields['password'].required = False
        self.helper = FormHelper()
        self.helper.layout = Layout(
            Row(
                Column(Field('name'), css_class='form-group col-md-8 mb-0'),
                Column(Field('enabled'), css_class='form-group col-md-4 mb-0'),
                css_class='form-row'),
            Field('clienttype'),
            Row(
                Column(Field('host'), css_class='form-group col-md-8 mb-0'),
                Column(PrependedText('port', ':'), css_class='form-group col-md-4 mb-0'),
                css_class='form-row'),
            Row(
                Column('username', css_class='form-group col-md-6 mb-0'),
                Column('password', css_class='form-group col-md-6 mb-0'),
                css_class='form-row'),
        )
        self.helper.form_method = 'POST'


class ParamSettingForm(forms.Form):
    include_cjk = forms.BooleanField(label='Search CJK title', required=False)
    category_indexers = forms.BooleanField(label='Category indexers', required=False)
    indexer_movietv = forms.CharField(label='Movie/TV indexers', required=False)
    indexer_music = forms.CharField(label='Music indexers', required=False)
    indexer_ebook = forms.CharField(label='eBook indexers', required=False)
    indexer_audio = forms.CharField(label='Audio indexers', required=False)
    indexer_other = forms.CharField(label='Other(Unknown) indexers', required=False)
    jackett_prowlarr = forms.ChoiceField(label='Jackett or Prowlarr', choices=INDEXER_TYPES)
    jackett_url = forms.URLField(label='Jackett/Prowlarr Url')
    jackett_api_key = forms.CharField(label='Jackett/Prowlarr Api key')
    jackett_trackers = forms.CharField(label='Tracker / Indexer', required=False)
    fc_count = forms.IntegerField(label='Flow control: Count limit')
    fc_interval = forms.IntegerField(label='Flow control: Interval')
    cyclic_reload = forms.BooleanField(label='Cycle run', required=False)
    reload_interval_min = forms.IntegerField(label='Cycle run interval (minutes)', required=False)
    max_size_difference = forms.IntegerField(
        label='Max size difference (bytes) when compare torrents.', required=False)
    map_from_path = forms.CharField(
        label='Map From: Download client(QB/Tr/De) path', required=False)
    map_to_path = forms.CharField(label='Map to: seedcross path', required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.layout = Layout(
            HTML("""
            <p><strong>Jackett/Prowlarr Setting</strong></p>
            """),
            Field('jackett_prowlarr',
                  placeholder='Jackett or Prowlarr'),
            Field('jackett_url',
                  placeholder='ex. http://jackett/prowlarr.server.ip:9117/'),
            Field('jackett_api_key',
                  placeholder='copy from jackett/prowlarr web ui'),
            Field('jackett_trackers',
                  placeholder='leave blank to search all configured indexers'),
            HTML("""
            <p><strong>Search options</strong></p>
            """),
            Field('max_size_difference', placeholder="max size difference (in bytes)"),
            Field('include_cjk'),
            Field('category_indexers', id='check_id'),
            Div(
                Field('indexer_movietv'),
                Field('indexer_music'),
                Field('indexer_ebook'),
                Field('indexer_audio'),
                Field('indexer_other'),
                css_id='CategoryIndexers',
            ),
            HTML("""
            <p><strong>Flow Control Setting</strong></p>
            """),
            Row(Column(Field('fc_count'),
                       css_class='form-group col-md-6 mb-0'),
                Column(Field('fc_interval'),
                       css_class='form-group col-md-6 mb-0'),
                css_class='form-row'),
            HTML("""
            <p><strong>Cycle run options</strong></p>
            """),
            Field('cyclic_reload'),
            Field('reload_interval_min'),
            HTML("""
            <p><strong>Fix options</strong> (required: your download client is running on the same machine as seedcross)</p>
            """),
            Row(Column(Field('map_from_path'),
                       css_class='form-group col-md-6 mb-0'),
                Column(Field('map_to_path'),
                       css_class='form-group col-md-6 mb-0'),
                css_class='form-row'),
        )
        self.helper.add_input(
            Submit('submit', 'Save Settings', css_class='btn-primary'))
        self.helper.form_method = 'POST'
