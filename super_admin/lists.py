"""Shared changelist tools. Keep Django's search, authorization and action machinery."""

from datetime import date, datetime, time, timedelta

from django import forms
from django.contrib import messages
from django.contrib.admin.utils import label_for_field
from django.contrib.admin.views.main import ChangeList
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.utils import timezone

from .exports import FORMATS, download, export_csv, export_excel, export_pdf
from .models import SavedFilter, TablePreference, Visit


class DateRange(forms.Form):
    start = forms.DateField(required=False, input_formats=["%Y-%m-%d"])
    end = forms.DateField(required=False, input_formats=["%Y-%m-%d"])

    def clean(self):
        data = super().clean()
        start, end = data.get("start"), data.get("end")
        if end == date.max or (start and end and start > end):
            raise forms.ValidationError("Invalid date range.")
        return data


class RecordList(ChangeList):
    def get_filters_params(self, params=None):
        lookups = super().get_filters_params(params)
        for key in ("start", "end"):
            lookups.pop(key, None)
        return lookups

    def get_queryset(self, request, exclude_parameters=None):
        qs = super().get_queryset(request, exclude_parameters)
        field = self.model_admin.range_field
        self.date_error = False
        if not field or not (request.GET.get("start") or request.GET.get("end")):
            return qs
        self.has_active_filters = True
        dates = DateRange(request.GET)
        if not dates.is_valid():
            self.date_error = True
            return qs.none()
        start, end = dates.cleaned_data["start"], dates.cleaned_data["end"]
        if start:
            lower = timezone.make_aware(datetime.combine(start, time.min))
            qs = qs.filter(**{f"{field}__gte": lower})
        if end:
            upper = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min))
            qs = qs.filter(**{f"{field}__lt": upper})
        return qs


class AdminToolsMixin:
    actions = (export_csv, export_excel, export_pdf)
    range_field = "created_at"

    def get_changelist(self, request, **kwargs):
        return RecordList

    def available_columns(self, request):
        return super().get_list_display(request)

    def get_list_display(self, request):
        fields = self.available_columns(request)
        hidden = (
            TablePreference.objects.filter(user=request.user, model_label=self.opts.label_lower)
            .values_list("hidden", flat=True)
            .first()
            or []
        )
        return [name for name in fields if name == fields[0] or name not in hidden]

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        context = getattr(response, "context_data", None)
        if not context or "cl" not in context or context["is_popup"]:
            return response

        cl = context["cl"]
        owner = {"user": request.user, "model_label": self.opts.label_lower}
        fields = self.available_columns(request)
        params = request.GET.copy()
        params.pop("p", None)
        operation = request.POST.get("desk")
        if operation == "columns":
            hidden = [name for name in fields[1:] if name not in request.POST.getlist("column")]
            TablePreference.objects.update_or_create(**owner, defaults={"hidden": hidden})
            params.pop("o", None)  # Django sort indexes change with column visibility.
            return HttpResponseRedirect(request.path + "?" + params.urlencode())
        if operation and cl.date_error:
            return HttpResponseBadRequest("Invalid date range.")
        if operation == "save":
            name = request.POST.get("name", "").strip()
            if not 1 <= len(name) <= 80:
                return HttpResponseBadRequest("Choose a name of up to 80 characters.")
            SavedFilter.objects.update_or_create(
                **owner, name=name, defaults={"query": params.urlencode()}
            )
            messages.success(request, f"Saved filter “{name}”.")
            return HttpResponseRedirect(request.get_full_path())
        if operation in FORMATS:
            return download(request, cl.queryset, operation)
        context.update(
            columns=[
                (name, label_for_field(name, self.model, self), name in cl.list_display)
                for name in fields
            ],
            saved_filters=SavedFilter.objects.filter(**owner),
            range_field=self.range_field,
            range_params=[
                (key, item)
                for key, values in params.lists()
                if key not in ("start", "end")
                for item in values
            ],
        )
        return response

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        if obj and request.method == "GET" and not context.get("is_popup"):
            visit, _ = Visit.objects.update_or_create(
                user=request.user,
                model_label=self.opts.label_lower,
                object_id=obj.pk,
                defaults={"viewed_at": timezone.now()},
            )
            context["visit"] = visit
        return super().render_change_form(request, context, add, change, form_url, obj)
