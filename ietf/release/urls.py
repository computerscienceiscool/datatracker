# Copyright The IETF Trust 2015-2022, All Rights Reserved
# -*- coding: utf-8 -*-


from django.views.generic import TemplateView

from ietf.release.views import release_notes

from ietf.utils.urls import url

urlpatterns = [
    url(r'^$',  release_notes, name='ietf.release.views.release'),
    url(r'^(?P<version>[0-9.]+.*)/$', release_notes),
    url(r'^about/?$',  TemplateView.as_view(template_name='release/about.html'), name='releaseabout'),
    url(r'^stats/?$',  release_notes),
]
