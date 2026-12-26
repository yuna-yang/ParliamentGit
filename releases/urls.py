from django.urls import path, re_path

from . import downloads, lists, views

CODE = r"(?P<code>\d{1,3}[A-Z]\d{1,5})"
urlpatterns = [
    path("api/v1/", views.api_index, name="api-index"),
    path("api/v1/dossiers/", views.api_dossiers, name="api-dossiers"),
    re_path(rf"^api/v1/dossiers/{CODE}/$", views.api_dossier, name="api-dossier"),
    re_path(rf"^api/v1/dossiers/{CODE}/documents/$", lists.dossier_documents, name="api-documents"),
    re_path(rf"^api/v1/dossiers/{CODE}/text-versions/$", lists.dossier_text_versions, name="api-text-versions"),
    re_path(rf"^api/v1/dossiers/{CODE}/amendments/$", lists.dossier_amendments, name="api-amendments"),
    re_path(rf"^api/v1/dossiers/{CODE}/roll-calls/$", lists.dossier_roll_calls, name="api-roll-calls"),
    re_path(rf"^api/v1/dossiers/{CODE}/passages/$", lists.dossier_passages, name="api-passages"),
    re_path(rf"^api/v1/dossiers/{CODE}/committee-votes/$", lists.dossier_committee_votes, name="api-committee-votes"),
    re_path(r"^api/v1/legislatures/(?P<legislature>\d{1,3})/dossiers/$", lists.legislature_dossiers, name="api-legislature-dossiers"),
    re_path(r"^api/v1/legislatures/(?P<legislature>\d{1,3})/members/$", lists.legislature_members, name="api-legislature-members"),
    re_path(rf"^api/v1/dossiers/{CODE}/votes/$", lists.dossier_votes, name="api-dossier-votes"),
    re_path(r"^api/v1/legislatures/(?P<legislature>\d{1,3})/votes/$", lists.legislature_votes, name="api-legislature-votes"),
    re_path(r"^api/v1/legislatures/(?P<legislature>\d{1,3})/votes/(?P<sitting>\d{1,4})/(?P<vote>\d{1,4})/ballots/$", lists.vote_ballots, name="api-vote-ballots"),
    path("api/v1/releases/", views.api_releases, name="api-releases"),
    re_path(r"^api/v1/releases/(?P<number>\d{1,9})/$", views.api_release, name="api-release"),
    path("downloads/", downloads.downloads, name="downloads"),
    re_path(r"^downloads/(?P<name>[a-z_]{1,30})\.csv$", downloads.download_csv, name="download-csv"),
    re_path(r"^r/(?P<number>\d{1,9})/$", views.release_redirect, name="release-short"),
    re_path(rf"^r/(?P<number>\d{{1,9}})/d/{CODE}/$", views.release_page, name="release"),
    re_path(rf"^r/(?P<number>\d{{1,9}})/d/{CODE}/compare/$", views.release_compare, name="release-compare"),
    re_path(rf"^r/(?P<number>\d{{1,9}})/d/{CODE}/compare/change/$", views.release_change, name="release-change"),
]
