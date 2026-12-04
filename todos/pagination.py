from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class TodoPagination(PageNumberPagination):
    page_size = 10                      # default items per page
    page_size_query_param = "limit"     # ?limit=5 overrides the default
    max_page_size = 100                 # protects the server from ?limit=100000

    def get_paginated_response(self, data):
        paginator = self.page.paginator
        return Response({
            "data": data,
            "meta": {
                "total": paginator.count,
                "page": self.page.number,
                "limit": paginator.per_page,
                "total_pages": paginator.num_pages,
                "has_next": self.page.has_next(),
                "has_previous": self.page.has_previous(),
            },
        })