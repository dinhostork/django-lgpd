from django.http import HttpRequest, HttpResponse
from django.urls import path

from django_lgpd import consent


def news(request: HttpRequest) -> HttpResponse:
    return HttpResponse("The news")


urlpatterns = [
    path("news/", consent.required("school-news")(news)),
    path("consent/news/", news, name="news-consent"),
]
