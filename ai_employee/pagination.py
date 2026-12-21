from django.core.paginator import Paginator
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination

MAX_PAGE_SIZE = 50


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 5
    page_size_query_param = "page_size"
    max_page_size = MAX_PAGE_SIZE


def paginate_queryset(request, queryset, view=None, *, page_size=None):
    """Paginate a REST list and keep DRF's next and previous links."""
    paginator = StandardResultsSetPagination()
    if page_size is not None:
        paginator.page_size = page_size
    page = paginator.paginate_queryset(queryset, request, view=view)
    return paginator, page


def paginate_section(queryset, page, page_size, count):
    """Page one section of a detail response using its already computed count."""
    start = (page - 1) * page_size
    if page > 1 and start >= count:
        raise ValidationError({"message": "Page out of range."})
    metadata = {"page": page, "page_size": page_size, "count": count}
    return queryset[start : start + page_size], metadata


def paginate_admin(request, queryset, page_size, page_param="page"):
    """Admin templates expect a Django Page and tolerate invalid page numbers."""
    return Paginator(queryset, page_size).get_page(request.GET.get(page_param))
