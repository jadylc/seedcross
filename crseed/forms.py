from django import forms
from .models import CLIENT_TYPES, INDEXER_TYPES, DownloadClient
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Submit, Row, Column, Field, HTML, Div
from crispy_forms.bootstrap import PrependedText

CLIENT_TYPE_CHOICES_ZH = [
    ('qb', 'qBittorrent'),
    ('tr', 'Transmission'),
    ('de', 'Deluge'),
]

INDEXER_TYPE_CHOICES_ZH = [
    (0, 'Jackett'),
    (1, 'Prowlarr'),
]


class DownloadClientForm(forms.ModelForm):
    """Form for adding or editing a single download client."""

    password = forms.CharField(
        label='密码', widget=forms.PasswordInput(render_value=True), required=False)

    class Meta:
        model = DownloadClient
        fields = ['name', 'clienttype', 'host', 'port', 'username', 'password', 'enabled']
        labels = {
            'name': '名称',
            'clienttype': '客户端类型',
            'host': '主机地址',
            'port': '端口',
            'username': '用户名',
            'password': '密码',
            'enabled': '启用',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['host'].widget.attrs['placeholder'] = '仅填写 IP 地址'
        self.fields['name'].widget.attrs['placeholder'] = '例如 qBittorrent-NAS'
        self.fields['clienttype'].choices = CLIENT_TYPE_CHOICES_ZH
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
            Submit('submit', '保存', css_class='btn-primary'),
            HTML('<a class="btn btn-outline-secondary ml-2" href="/crseed/settings">取消</a>'),
        )
        self.helper.form_tag = False
        self.helper.form_method = 'POST'


class ParamSettingForm(forms.Form):
    include_cjk = forms.BooleanField(label='搜索含 CJK（中日韩）字符的种子标题', required=False)
    category_indexers = forms.BooleanField(label='按分类分配站点（分类 Indexer）', required=False)
    indexer_movietv = forms.CharField(label='影视站点（Movie/TV）', required=False)
    indexer_music = forms.CharField(label='音乐站点（Music）', required=False)
    indexer_ebook = forms.CharField(label='电子书站点（eBook）', required=False)
    indexer_audio = forms.CharField(label='有声书站点（Audio）', required=False)
    indexer_other = forms.CharField(label='其他/未知分类站点（Other）', required=False)
    jackett_prowlarr = forms.ChoiceField(label='索引器类型（Jackett / Prowlarr）', choices=INDEXER_TYPE_CHOICES_ZH)
    jackett_url = forms.URLField(label='Jackett/Prowlarr 地址')
    jackett_api_key = forms.CharField(label='Jackett/Prowlarr API Key')
    jackett_trackers = forms.CharField(label='站点 / Indexer（逗号分隔，留空表示全部）', required=False)
    fc_count = forms.IntegerField(label='流控：单次运行最多查询种子数')
    fc_interval = forms.IntegerField(label='流控：每次查询间隔（秒）')
    cyclic_reload = forms.BooleanField(label='启用循环定时运行', required=False)
    reload_interval_min = forms.IntegerField(label='循环运行间隔（分钟）', required=False)
    max_size_difference = forms.IntegerField(
        label='种子大小允许的最大差值（字节）', required=False)
    map_from_path = forms.CharField(
        label='路径映射：下载器路径前缀（QB/Tr/De）', required=False)
    map_to_path = forms.CharField(label='路径映射：SeedCross 本机路径前缀', required=False)
    auto_readd_paused = forms.BooleanField(
        label='辅种匹配后自动建硬链并暂停重加（不自动开始/校验，Transmission）', required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.layout = Layout(
            HTML("""
            <p><strong>Jackett / Prowlarr 设置</strong></p>
            """),
            Field('jackett_prowlarr',
                  placeholder='Jackett 或 Prowlarr'),
            Field('jackett_url',
                  placeholder='例如 http://192.168.1.100:9117/'),
            Field('jackett_api_key',
                  placeholder='从 Jackett/Prowlarr 网页界面复制'),
            Field('jackett_trackers',
                  placeholder='留空表示搜索所有已配置站点'),
            HTML("""
            <p><strong>搜索选项</strong></p>
            """),
            Field('max_size_difference', placeholder="允许的大小差值（字节）"),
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
            <p><strong>流控设置</strong></p>
            """),
            Row(Column(Field('fc_count'),
                       css_class='form-group col-md-6 mb-0'),
                Column(Field('fc_interval'),
                       css_class='form-group col-md-6 mb-0'),
                css_class='form-row'),
            HTML("""
            <p><strong>循环运行选项</strong></p>
            """),
            Field('cyclic_reload'),
            Field('reload_interval_min'),
            HTML("""
            <p><strong>路径修复选项</strong>（要求下载器与 SeedCross 运行在同一台机器上）</p>
            """),
            Field('auto_readd_paused'),
            Row(Column(Field('map_from_path'),
                       css_class='form-group col-md-6 mb-0'),
                Column(Field('map_to_path'),
                       css_class='form-group col-md-6 mb-0'),
                css_class='form-row'),
        )
        self.helper.add_input(
            Submit('submit', '保存设置', css_class='btn-primary'))
        self.helper.form_method = 'POST'
