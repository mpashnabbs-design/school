from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render

from imports.permissions import get_import_capabilities, user_can_import
from imports.services import ExcelImportService


@login_required
def import_users(request):
    if not user_can_import(request.user):
        return HttpResponseForbidden('دسترسی import ندارید.')

    caps = get_import_capabilities(request.user)
    report = None

    if request.method == 'POST' and request.FILES.get('excel_file'):
        try:
            service = ExcelImportService(request.user)
            report = service.import_file(request.FILES['excel_file'])
            if report.success_count:
                messages.success(
                    request,
                    f'{report.success_count} ردیف با موفقیت import شد.',
                )
            if report.error_count:
                messages.warning(request, f'{report.error_count} ردیف خطا داشت.')
        except PermissionError as exc:
            messages.error(request, str(exc))
        except Exception as exc:
            messages.error(request, f'خطا در پردازش فایل: {exc}')

    return render(request, 'imports/import_users.html', {
        'caps': caps,
        'report': report,
    })
