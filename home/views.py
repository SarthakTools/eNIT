import logging
import re
from functools import wraps
from pathlib import Path

from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.views.decorators.http import require_GET
from urllib.parse import unquote
from . import drive_storage

logger = logging.getLogger(__name__)


def handle_drive_storage_errors(view_func):
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        try:
            return view_func(request, *args, **kwargs)
        except drive_storage.DriveStorageError:
            logger.exception("Google Drive storage request failed.")
            return HttpResponse(
                "Google Drive storage is temporarily unavailable.",
                status=503,
            )

    return wrapped_view


semester_name = {
    1 : "First Semester",
    2 : "Second Semester"
}
# Create your views here.

YEAR_NAMES = {
    1: "First Year",
    2: "Second Year",
    3: "Third Year",
    4: "Fourth Year",
}

SUBJECT_RESOURCE_FOLDER_ALIASES = {
    "CPC01": ("CSC01",),
    "XECO2": ("XEC02",),
}

XEC02_NOTE_CATEGORIES = ("Electrical", "Electronics")

SUBJECT_FOLDER_ALIASES = {
    "CPC01": ("CSC01",),
    "XECO2": ("XEC02",),
    "XEC01": ("XECO1",),
}


def _storage_path(*parts):
    return Path(__file__).resolve().parent / "static" / "storage" / Path(*parts)


def _storage_children(*parts):
    if drive_storage.is_enabled():
        return drive_storage.get_children(parts)

    path = _storage_path(*parts)
    if not path.is_dir():
        return []
    return [
        {"name": child.name, "is_dir": child.is_dir()}
        for child in path.iterdir()
    ]


def _storage_is_directory(*parts):
    if drive_storage.is_enabled():
        return drive_storage.is_directory(parts)
    return _storage_path(*parts).is_dir()


def _pdf_names(entries):
    return sorted(
        (
            entry["name"] for entry in entries
            if not entry["is_dir"] and Path(entry["name"]).suffix.lower() == ".pdf"
        ),
        key=str.casefold,
    )


def _pdf_folder_url(*parts):
    if drive_storage.is_enabled():
        return drive_storage.storage_url(*parts)
    relative_path = Path(*parts).as_posix()
    return static(f"storage/{relative_path}/")


def _sort_pyq_files_by_year(filenames):
    def sort_key(filename):
        year_match = re.search(r"(?:19|20)\d{2}", Path(filename).stem)
        year = int(year_match.group()) if year_match else 0
        return -year, filename.casefold()

    return sorted(filenames, key=sort_key)


def _subject_pdf_files(collection, season):
    storage_path = ("pyqs", collection, season)
    if not _storage_is_directory(*storage_path):
        raise Http404("PYQ folder was not found")

    subject_pdfs = {}
    subject_folders = sorted(
        (
            entry for entry in _storage_children(*storage_path)
            if entry["is_dir"]
        ),
        key=lambda entry: entry["name"].casefold(),
    )
    for subject_folder in subject_folders:
        pdf_files = _sort_pyq_files_by_year(
            _pdf_names(_storage_children(*storage_path, subject_folder["name"]))
        )
        if pdf_files:
            subject_pdfs[subject_folder["name"]] = pdf_files

    return subject_pdfs


def _subject_pyq_files(collection, season, subject):
    storage_path = ("pyqs", collection, season)
    if not _storage_is_directory(*storage_path):
        raise Http404("PYQ folder was not found")

    candidates = (
        subject,
        *SUBJECT_FOLDER_ALIASES.get(subject.upper(), ()),
    )
    subject_folder = next(
        (
            folder
            for candidate in candidates
            for folder in _storage_children(*storage_path)
            if folder["is_dir"] and folder["name"].casefold() == candidate.casefold()
        ),
        None,
    )
    if subject_folder is None:
        return {}

    pdf_files = _sort_pyq_files_by_year(
        _pdf_names(
            _storage_children(*storage_path, subject_folder["name"])
        )
    )
    return {subject_folder["name"]: pdf_files} if pdf_files else {}


def _subject_resource_pdf_files(subject, *storage_path):
    if not _storage_is_directory(*storage_path):
        return {subject: []}

    subject_folder = None
    for candidate in (
        subject,
        *SUBJECT_RESOURCE_FOLDER_ALIASES.get(subject.upper(), ()),
    ):
        subject_folder = next(
            (
                folder for folder in _storage_children(*storage_path)
                if folder["is_dir"] and folder["name"].casefold() == candidate.casefold()
            ),
            None,
        )
        if subject_folder is not None:
            break

    if subject_folder is None:
        return {subject: []}

    pdf_files = _pdf_names(
        _storage_children(*storage_path, subject_folder["name"])
    )
    return {subject_folder["name"]: pdf_files}


def _subject_category_pdf_files(subject, *storage_path):
    if not _storage_is_directory(*storage_path):
        return None, {subject: []}, False

    subject_folder = next(
        (
            folder
            for candidate in (
                subject,
                *SUBJECT_RESOURCE_FOLDER_ALIASES.get(subject.upper(), ()),
            )
            for folder in _storage_children(*storage_path)
            if folder["is_dir"] and folder["name"].casefold() == candidate.casefold()
        ),
        None,
    )
    if subject_folder is None:
        return None, {subject: []}, False

    subject_path = (*storage_path, subject_folder["name"])
    category_folders = sorted(
        (
            folder for folder in _storage_children(*subject_path)
            if folder["is_dir"]
        ),
        key=lambda folder: folder["name"].casefold(),
    )
    if category_folders or subject.casefold() in {"xec02", "xeco2"}:
        folders_by_name = {
            folder["name"].casefold(): folder for folder in category_folders
        }
        category_names = [folder["name"] for folder in category_folders]
        if subject.casefold() in {"xec02", "xeco2"}:
            category_names = list(XEC02_NOTE_CATEGORIES) + [
                name for name in category_names
                if name.casefold() not in {
                    category.casefold() for category in XEC02_NOTE_CATEGORIES
                }
            ]

        categories = {}
        for category_name in category_names:
            category_folder = folders_by_name.get(category_name.casefold())
            categories[category_name] = sorted(
                _pdf_names(
                    _storage_children(*subject_path, category_folder["name"])
                ) if category_folder else (),
                key=str.casefold,
            )
        return subject_folder["name"], categories, True

    pdf_files = _pdf_names(
        _storage_children(*subject_path)
    )
    return subject_folder["name"], {subject_folder["name"]: pdf_files}, False


@handle_drive_storage_errors
@require_GET
def drive_file(request, relative_path):
    return drive_storage.serve_file(request, relative_path)


def index(request):
    return render(request, 'pages/index.html')

def year(request, year):
    params = {
        "year_name" : YEAR_NAMES[year],
        "year" : year,

    }
    
    return render(request, 'pages/sem.html', params)

def semester(request, year, semester):
    if year != 1:
        return redirect('year', year=year)

    params = {
        "year_name": YEAR_NAMES[year],
        "year": year,
        "semester": semester,
        "semester_name" : semester_name[semester]
    }
    return render(request, 'pages/subjects.html', params)

def subjects(request, year, semester, subject):
    params = {
        "year_name": YEAR_NAMES[year],
        "year": year,
        "semester" : semester,
        "subject" : subject,
        "semester_name" : semester_name[semester]
    }

    if subject == "PYQs":
        return render(request, 'pages/pyqs.html', params)
    else:
        return render(request, 'pages/sub_details.html', params)

@handle_drive_storage_errors
def endMidSem(request, year, semester, subject, exam_type):
    exam_type = unquote(exam_type)
    params = {
        "year_name": YEAR_NAMES[year],
        "year": year,
        "semester" : semester,
        "subject" : subject,
        "semester_name" : semester_name[semester],
        "exam_type" : exam_type
    }

    template_name = {
        (1, "Mid Semester"): "semester1/mid_sem1.html",
        (1, "End Semester"): "semester1/end_sem1.html",
        (2, "Mid Semester"): "semester2/midsem2.html",
        (2, "End Semester"): "semester2/endsem2.html",
    }.get((semester, exam_type))

    if template_name is None:
        raise Http404("Unknown exam type or semester")

    collection = "midsem" if exam_type == "Mid Semester" else "endsem"
    season = {1: "odd", 2: "even"}.get(semester)
    if season is None:
        raise Http404("Unknown semester")

    params.update({
        "subject_pdfs": _subject_pdf_files(collection, season),
        "pdf_folder_url": _pdf_folder_url("pyqs", collection, season),
    })
    return render(request, template_name, params)



def sub_details(request, year, semester, subject, sub_details, sub_sub_details=None):
    params = {
        "year_name": YEAR_NAMES[year],
        "year": year,
        "semester" : semester,
        "subject" : subject,
        "semester_name" : semester_name[semester],
        "sub_details" : sub_details,
        "sub_sub_details" : sub_sub_details,
    }
    # print("i am being rendered")
    print(params)
    return render(request, 'pages/nested_subPYQs.html', params)


@handle_drive_storage_errors
def books(request, year, semester, subject):
    params = {
        "year_name": YEAR_NAMES[year],
        "year": year,
        "semester": semester,
        "subject": subject,
        "semester_name": semester_name[semester],
        "subject_pdfs": _subject_resource_pdf_files(subject, "books_pdf"),
        "pdf_folder_url": _pdf_folder_url("books_pdf"),
        "resource_title": "Books",
        "resource_route": "books",
        "empty_message": "No books right now - this shelf is taking a coffee break.",
    }
    return render(request, 'pages/books.html', params)


def others(request, year, semester, subject):
    params = {
        "year_name": YEAR_NAMES[year],
        "year": year,
        "semester": semester,
        "subject": subject,
        "semester_name": semester_name[semester],
    }
    return render(request, 'pages/others.html', params)


@handle_drive_storage_errors
def notes(request, year, semester, subject):
    subject_folder_name, subject_pdfs, has_categories = (
        _subject_category_pdf_files(
            subject,
            "others_pdf",
            "notes_pdf",
        )
    )
    params = {
        "year_name": YEAR_NAMES[year],
        "year": year,
        "semester": semester,
        "subject": subject,
        "semester_name": semester_name[semester],
        "subject_pdfs": subject_pdfs,
        "pdf_folder_url": _pdf_folder_url(
            "others_pdf",
            "notes_pdf",
            *( (subject_folder_name,) if has_categories else () ),
        ),
        "resource_title": "Notes",
        "resource_route": "notes",
        "empty_message": "No notes yet - the pages are still gathering their thoughts.",
        "custom_pdf_renderer": True,
    }
    return render(request, 'pages/notes.html', params)


@handle_drive_storage_errors
def assignments(request, year, semester, subject):
    params = {
        "year_name": YEAR_NAMES[year],
        "year": year,
        "semester": semester,
        "subject": subject,
        "semester_name": semester_name[semester],
        "subject_pdfs": _subject_resource_pdf_files(
            subject,
            "others_pdf",
            "assignments_pdf",
        ),
        "pdf_folder_url": _pdf_folder_url("others_pdf", "assignments_pdf"),
        "resource_title": "Assignments",
        "resource_route": "assignments",
        "empty_message": "No assignments right now - even the pencil is resting.",
    }
    return render(request, 'pages/assignments.html', params)


@handle_drive_storage_errors
def nested_pyq_exam(request, year, semester, subject, sub_details, exam_type):
    exam_pages = {
        "mid": "Mid Semester",
        "end": "End Semester",
    }
    display_name = exam_pages.get(exam_type)
    if display_name is None:
        raise Http404("Unknown exam type")

    if semester not in (1, 2):
        raise Http404("Unknown semester")

    collection = "midsem" if exam_type == "mid" else "endsem"
    season = {1: "odd", 2: "even"}[semester]
    params = {
        "year_name": YEAR_NAMES[year],
        "year": year,
        "semester": semester,
        "semester_name": semester_name[semester],
        "subject": subject,
        "sub_details": sub_details,
        "exam_type": display_name,
        "subject_pdfs": _subject_pyq_files(collection, season, subject),
        "pdf_folder_url": _pdf_folder_url("pyqs", collection, season),
    }
    print("being rendered")
    template_name = (
        "nestedPYQ_FromSub/mid_sem.html"
        if exam_type == "mid"
        else "nestedPYQ_FromSub/end_sem.html"
    )
    return render(request, template_name, params)


# def nestedPYQs(request, year, semester, subject, sub_details):
#     params = {
#         "year_name": YEAR_NAMES[year],
#         "year": year,
#         "semester" : semester,
#         "subject" : subject,
#         "semester_name" : semester_name[semester],
#         "sub_details" : sub_details
#     }

#     # return render(request, 'nestedPYQs.html', params)
#     return HttpResponse("Nested PYQs page is under construction. Please check back later.")
    

    
