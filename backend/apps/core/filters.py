"""Strict filter backend: garbage boolean filter values must not silently unfilter."""
from django_filters import BooleanFilter
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.exceptions import ValidationError


class StrictDjangoFilterBackend(DjangoFilterBackend):
    def filter_queryset(self, request, queryset, view):
        filterset = self.get_filterset(request, queryset, view)
        if filterset is not None and filterset.is_bound:
            # NullBooleanField cleans unrecognised strings to None, which
            # django-filter then treats as "no filter" (unfiltered results).
            # A present-but-None boolean param is a client error, not a pass-through.
            filterset.is_valid()
            for name, filter_ in filterset.filters.items():
                if (
                    isinstance(filter_, BooleanFilter)
                    and name in request.query_params
                    and filterset.form.cleaned_data.get(name) is None
                ):
                    raise ValidationError({name: "Enter a valid boolean value."})
        return super().filter_queryset(request, queryset, view)
