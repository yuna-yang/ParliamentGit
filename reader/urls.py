from django.urls import path, re_path

from . import checks, discussion, feeds, findable, members, overview, recent, search, sittings, topics, views

CODE = r"(?P<code>\d{1,3}[A-Z]\d{1,5})"

urlpatterns = [
    path("", views.index, name="index"),
    path("healthz", views.healthz, name="healthz"),
    path("robots.txt", findable.robots, name="robots"),
    path("sitemap.xml", findable.sitemap, name="sitemap"),
    path("about/", views.about, name="about"),
    path("members/", members.members, name="members"),
    path("search/", search.search, name="search"),
    path("topics/", topics.topics, name="topics"),
    re_path(r"^topics/(?P<label>.+)/feed/$", feeds.topic_feed, name="topic-feed"),  # before the page: its label takes any character
    re_path(r"^topics/(?P<label>.+)/$", topics.topic, name="topic"),  # the label as printed; it may hold any character
    re_path(r"^overview/(?P<legislature>\d{1,3})/$", overview.overview, name="overview"),
    re_path(r"^checks/(?P<legislature>\d{1,3})/$", checks.checks, name="checks"),
    re_path(r"^sittings/(?P<legislature>\d{1,3})/$", sittings.sittings, name="sittings"),
    re_path(r"^sittings/(?P<legislature>\d{1,3})/(?P<number>\d{1,4})/$", sittings.sitting, name="sitting"),
    path("changes/", recent.recent_changes, name="changes"),
    path("changes/latest/", recent.changed_since_last_run, name="changes-latest"),
    path("changes/feed/", feeds.site_feed, name="changes-feed"),
    re_path(r"^m/(?P<key>[0-9A-Za-z_]{1,20})/$", members.member, name="member"),
    re_path(rf"^d/{CODE}/$", views.dossier_overview, name="dossier"),
    re_path(rf"^d/{CODE}/feed/$", feeds.dossier_feed, name="dossier-feed"),
    re_path(rf"^d/{CODE}/amendments/$", views.amendments, name="amendments"),
    re_path(rf"^d/{CODE}/timeline/$", views.timeline, name="timeline"),
    re_path(rf"^d/{CODE}/compare/$", views.compare, name="compare"),
    re_path(rf"^d/{CODE}/compare/change/$", views.compare_change, name="compare-change"),
    re_path(rf"^d/{CODE}/votes/$", views.votes, name="votes"),
    re_path(rf"^d/{CODE}/discussion/$", discussion.discussion, name="discussion"),
    re_path(rf"^d/{CODE}/discussion/(?P<number>\d{{3}})/(?P<ref>p\d{{1,5}}-\d{{1,5}}\.\d{{1,4}})/$", discussion.passage, name="passage"),
    re_path(rf"^d/{CODE}/plenary/(?P<number>\d{{1,4}})/$", views.plenary_record, name="plenary"),
    re_path(rf"^d/{CODE}/doc/(?P<number>\d{{3}})/$", views.document_text, name="document"),
    re_path(rf"^d/{CODE}/doc/(?P<number>\d{{3}})/cite/$", views.document_cite, name="document-cite"),
    re_path(rf"^d/{CODE}/doc/(?P<number>\d{{3}})\.xml$", views.document_xml, name="document-xml"),
]
