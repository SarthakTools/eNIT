from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from home import drive_storage


class AcademicUrlTests(TestCase):
    def test_year_page_links_to_semesters_under_selected_year(self):
        response = self.client.get('/year/2/')

        self.assertEqual(response.status_code, 200)                                                                                                                                                                                                                                     
        self.assertContains(response, 'First Semester')
        self.assertContains(response, 'Second Semester')
        self.assertNotContains(response, '/year/2/sem1/')
        self.assertNotContains(response, '/year/2/sem2/')

    def test_first_year_semester_page_uses_selected_year(self):
        response = self.client.get('/year/1/sem1/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['year'], 1)
        self.assertEqual(response.context['year_name'], 'First Year')
        self.assertEqual(response.context['semester_name'], 'First Semester')
        self.assertContains(response, 'First Year')

    def test_selected_subjects_appear_in_requested_order(self):
        cases = (
            (
                '/year/1/sem1/',
                (
                    'Engineering Mathematics',
                    'Computer Programming',
                    'Engineering Mechanics',
                    'Engineering Physics',
                    'Basic Electrical &amp; Electronics',
                    'Engineering Chemistry',
                    'Professional Communication',
                    'Ecology and Environment',
                    'Engineering Graphics',
                ),
            ),
            (
                '/year/1/sem2/',
                (
                    'Engineering Mathematics',
                    'Data Structure and Algorithms',
                    'Engineering Physics',
                    'Basic Electrical &amp; Electronics',
                    'Engineering Chemistry',
                    'Professional Communication',
                    'Ecology and Environment',
                    'Engineering Graphics',
                ),
            ),
        )

        for path, labels in cases:
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 200)
                positions = [
                    response.content.index(label.encode())
                    for label in labels
                ]
                self.assertEqual(positions, sorted(positions))

    def test_second_semester_subject_links_use_second_semester_codes(self):
        response = self.client.get('/year/1/sem2/')
        first_semester_response = self.client.get('/year/1/sem1/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(first_semester_response.status_code, 200)
        self.assertContains(response, 'Data Structure and Algorithms')
        self.assertNotContains(response, 'Computer Programming')
        self.assertContains(first_semester_response, 'Computer Programming')
        self.assertNotContains(first_semester_response, 'Data Structure and Algorithms')
        self.assertContains(
            response,
            reverse('subject', kwargs={
                'year': 1,
                'semester': 2,
                'subject': 'CSC02',
            }),
        )
        self.assertContains(
            response,
            reverse('subject', kwargs={
                'year': 1,
                'semester': 2,
                'subject': 'MAC02',
            }),
        )
        self.assertContains(
            response,
            reverse('subject', kwargs={
                'year': 1,
                'semester': 2,
                'subject': 'XES51',
            }),
        )
        self.assertNotContains(response, 'subject=XEC01')
        self.assertNotContains(response, '/XEC01/')

    def test_higher_year_semester_returns_to_semester_selection(self):
        response = self.client.get('/year/2/sem1/')

        self.assertRedirects(response, '/year/2/')

    def test_subject_pyqs_path_does_not_match_exam_view(self):
        response = self.client.get('/year/1/sem1/PHC01/pyqs/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.resolver_match.view_name, 'sub_details')
        self.assertEqual(response.context['sub_details'], 'pyqs')

    def test_books_link_opens_page_and_shows_message_for_empty_subject(self):
        page_url = reverse('books', kwargs={
            'year': 1,
            'semester': 1,
            'subject': 'PHC01',
        })
        subject_response = self.client.get('/year/1/sem1/PHC01/')
        books_response = self.client.get(page_url)

        self.assertEqual(subject_response.status_code, 200)
        self.assertContains(subject_response, page_url)
        self.assertContains(subject_response, 'Others')
        self.assertEqual(books_response.status_code, 200)
        self.assertTemplateUsed(books_response, 'pages/books.html')
        self.assertContains(books_response, 'Books')
        self.assertContains(books_response, f'href="{page_url}"')
        self.assertContains(books_response, "coffee break")

    def test_books_page_lists_only_the_selected_subject_books(self):
        response = self.client.get('/year/1/sem1/XEC01/books/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Mechanics (1).pdf')
        self.assertContains(response, 'storage/books_pdf/')
        self.assertEqual(list(response.context['subject_pdfs']), ['XEC01'])
        self.assertNotContains(response, 'ENGLISH FOR ENGINEERS (3).pdf')

    def test_others_link_opens_blank_others_page(self):
        page_url = reverse('others', kwargs={
            'year': 1,
            'semester': 1,
            'subject': 'PHC01',
        })
        subject_response = self.client.get('/year/1/sem1/PHC01/')
        others_response = self.client.get(page_url)

        self.assertEqual(subject_response.status_code, 200)
        self.assertContains(subject_response, page_url)
        self.assertEqual(others_response.status_code, 200)
        self.assertTemplateUsed(others_response, 'pages/others.html')
        self.assertContains(others_response, 'Others')
        self.assertNotContains(others_response, 'Mid Semester')

    def test_notes_and_assignments_links_open_their_pages(self):
        subject_response = self.client.get('/year/1/sem1/PHC01/')
        sections = (
            ('notes', 'Notes', 'pages/notes.html'),
            ('assignments', 'Assignments', 'pages/assignments.html'),
        )

        for route_name, title, template_name in sections:
            with self.subTest(section=route_name):
                page_url = reverse(route_name, kwargs={
                    'year': 1,
                    'semester': 1,
                    'subject': 'PHC01',
                })
                response = self.client.get(page_url)

                self.assertContains(subject_response, page_url)
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, template_name)
                self.assertContains(response, title)

    def test_notes_page_lists_only_the_selected_subject_notes(self):
        response = self.client.get('/year/1/sem1/CSC01/notes/')

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'pages/notes.html')
        self.assertContains(response, '1 Basics of C.pdf')
        self.assertContains(response, 'storage/others_pdf/notes_pdf/')
        self.assertEqual(list(response.context['subject_pdfs']), ['CSC01'])
        self.assertIn('16 Structures.pdf', response.context['subject_pdfs']['CSC01'])
        self.assertTrue(response.context['custom_pdf_renderer'])
        self.assertContains(response, 'pdf.worker.min.js')
        self.assertContains(response, '<section id="bookViewer"')

    def test_mac01_notes_use_custom_pdf_renderer_for_subfolders(self):
        response = self.client.get('/year/1/sem1/MAC01/notes/')

        self.assertEqual(response.status_code, 200)
        self.assertIn('Calculus', response.context['subject_pdfs'])
        self.assertIn(
            'storage/others_pdf/notes_pdf/MAC01/',
            response.context['pdf_folder_url'],
        )
        self.assertContains(response, '<section id="bookViewer"')
        self.assertNotContains(response, '<iframe id="bookViewer"')

    def test_electrical_electronics_notes_categories_render_for_both_subject_codes(self):
        for requested_subject in ('XEC02', 'XECO2'):
            with self.subTest(subject=requested_subject):
                response = self.client.get(
                    f'/year/1/sem1/{requested_subject}/notes/'
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    list(response.context['subject_pdfs']),
                    ['Electrical', 'Electronics'],
                )
                self.assertContains(response, 'Electrical')
                self.assertContains(response, 'Electronics')
                self.assertContains(
                    response,
                    'storage/others_pdf/notes_pdf/XEC02/',
                )

    def test_notes_page_groups_pdfs_from_subject_subfolders(self):
        response = self.client.get('/year/1/sem2/MAC02/notes/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context['subject_pdfs']),
            [
                'Fourier Series & Transform',
                'Laplace Transform',
                'Linear Algebra',
                'ODE',
                'Probability',
            ],
        )
        self.assertIn(
            'Linear_Algebra_Notes.pdf',
            response.context['subject_pdfs']['Linear Algebra'],
        )
        self.assertIn(
            'storage/others_pdf/notes_pdf/MAC02/',
            response.context['pdf_folder_url'],
        )

    def test_assignments_page_shows_selected_subject_pdfs(self):
        for requested_subject in ('CSC01', 'CPC01'):
            with self.subTest(subject=requested_subject):
                response = self.client.get(
                    f'/year/1/sem1/{requested_subject}/assignments/'
                )

                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, 'pages/assignments.html')
                self.assertContains(response, 'Assg. 1.pdf')
                self.assertContains(response, 'storage/others_pdf/assignments_pdf/')
                self.assertEqual(list(response.context['subject_pdfs']), ['CSC01'])

    def test_exam_links_use_a_distinct_route(self):
        url = reverse('endMidSem', kwargs={
            'year': 1,
            'semester': 1,
            'subject': 'PHC01',
            'exam_type': 'Mid Semester',
        })

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'semester1/mid_sem1.html')

    def test_nested_pyqs_links_use_custom_exam_templates(self):
        response = self.client.get('/year/1/sem1/PHC01/PYQs/')

        self.assertEqual(response.status_code, 200)
        for route_name, kwargs in (
            ('semester', {'year': 1, 'semester': 1}),
            ('subject', {'year': 1, 'semester': 1, 'subject': 'PHC01'}),
            ('sub_details', {
                'year': 1,
                'semester': 1,
                'subject': 'PHC01',
                'sub_details': 'PYQs',
            }),
        ):
            self.assertContains(response, f'href="{reverse(route_name, kwargs=kwargs)}"')
        self.assertNotContains(response, 'href="#"')
        self.assertContains(response, reverse('nested_pyq_exam', kwargs={
            'year': 1,
            'semester': 1,
            'subject': 'PHC01',
            'sub_details': 'PYQs',
            'exam_type': 'mid',
        }))
        self.assertContains(response, reverse('nested_pyq_exam', kwargs={
            'year': 1,
            'semester': 1,
            'subject': 'PHC01',
            'sub_details': 'PYQs',
            'exam_type': 'end',
        }))

    def test_custom_mid_semester_endpoint_shows_only_selected_subject_pdfs(self):
        response = self.client.get('/year/1/sem1/PHC01/PYQs/mid/')

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'nestedPYQ_FromSub/mid_sem.html')
        self.assertContains(response, '2025_PHC01_ODD.pdf')
        self.assertEqual(list(response.context['subject_pdfs']), ['PHC01'])
        self.assertContains(response, 'storage/pyqs/midsem/odd/')

    def test_custom_end_semester_endpoint_shows_only_selected_subject_pdfs(self):
        response = self.client.get('/year/1/sem1/PHC01/PYQs/end/')

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'nestedPYQ_FromSub/end_sem.html')
        self.assertContains(response, '2023_PHC01_ODD.pdf')
        self.assertEqual(list(response.context['subject_pdfs']), ['PHC01'])
        self.assertContains(response, 'storage/pyqs/endsem/odd/')

    def test_custom_exam_endpoint_resolves_subject_folder_names(self):
        cases = (
            ('CPC01', 1, 'mid', 'CSC01', '2025_CSC01_ODD.pdf', 'midsem/odd/'),
            ('XEC01', 1, 'mid', 'XECO1', '2026_XEC01_ODD.pdf', 'midsem/odd/'),
            ('XEC01', 1, 'end', 'XEC01', '2025_XEC01_ODD.pdf', 'endsem/odd/'),
            ('CSC01', 1, 'mid', 'CSC01', '2025_CSC01_ODD.pdf', 'midsem/odd/'),
            ('CSC02', 2, 'mid', 'CSC02', '2025_CSC02_EVEN.pdf', 'midsem/even/'),
        )

        for subject, semester, exam_type, folder_name, pdf_name, pdf_path in cases:
            with self.subTest(subject=subject, semester=semester, exam_type=exam_type):
                response = self.client.get(
                    f'/year/1/sem{semester}/{subject}/PYQs/{exam_type}/'
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    list(response.context['subject_pdfs']),
                    [folder_name],
                )
                self.assertContains(response, pdf_name)
                self.assertContains(response, f'storage/pyqs/{pdf_path}')

    def test_existing_even_semester_pages_discover_pdfs(self):
        cases = (
            ('Mid Semester', 'semester2/midsem2.html', 'CSC02'),
            ('End Semester', 'semester2/endsem2.html', 'CSC02'),
        )
        expected_files = [
            '2025_CSC02_EVEN.pdf',
            '2024_CSC02_EVEN.pdf',
            '2023_CSC02_EVEN.pdf',
        ]

        for exam_type, template_name, subject in cases:
            with self.subTest(exam_type=exam_type):
                url = reverse('endMidSem', kwargs={
                    'year': 1,
                    'semester': 2,
                    'subject': subject,
                    'exam_type': exam_type,
                })
                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, template_name)
                for pdf_file in expected_files:
                    self.assertContains(response, pdf_file)
                self.assertContains(response, 'storage/pyqs/')
                self.assertContains(response, 'even/')


class GoogleDriveStorageTests(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    @patch("home.drive_storage._list_files")
    def test_drive_listing_caches_only_requested_nested_folders(self, list_files):
        list_files.side_effect = [
            {"files": [{
                "id": "notes-folder",
                "name": "others_pdf",
                "mimeType": drive_storage.DRIVE_FOLDER_MIME_TYPE,
            }]},
            {"files": [{
                "id": "notes-subfolder",
                "name": "notes_pdf",
                "mimeType": drive_storage.DRIVE_FOLDER_MIME_TYPE,
            }]},
            {"files": [{
                "id": "file-id",
                "name": "Example.pdf",
                "mimeType": "application/pdf",
            }]},
        ]

        with self.settings(
            GOOGLE_DRIVE_API_KEY="test-key",
            GOOGLE_DRIVE_STORAGE_FOLDER_ID="root-id",
        ):
            files = drive_storage.get_children(("others_pdf", "notes_pdf"))
            drive_storage.get_children(("others_pdf", "notes_pdf"))

        self.assertEqual(
            [file["name"] for file in files],
            ["Example.pdf"],
        )
        self.assertEqual(list_files.call_count, 3)

    @patch("home.drive_storage.urlopen")
    @patch("home.drive_storage._list_files")
    def test_drive_file_route_streams_only_indexed_files(
        self,
        list_files,
        urlopen,
    ):
        list_files.return_value = {"files": [{
            "id": "file-id",
            "name": "Example notes.pdf",
            "mimeType": "application/pdf",
        }]}
        upstream = urlopen.return_value
        upstream.headers = {"Content-Type": "application/pdf"}
        upstream.getcode.return_value = 200
        upstream.read.side_effect = [b"%PDF-data", b""]

        with self.settings(
            GOOGLE_DRIVE_API_KEY="test-key",
            GOOGLE_DRIVE_STORAGE_FOLDER_ID="root-id",
        ):
            response = self.client.get(
                reverse(
                    "drive_file",
                    kwargs={"relative_path": "storage/Example notes.pdf"},
                )
            )
            response_body = b"".join(response.streaming_content)
            missing_response = self.client.get(
                reverse(
                    "drive_file",
                    kwargs={"relative_path": "storage/missing.pdf"},
                )
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("filename*=UTF-8''Example%20notes.pdf", response["Content-Disposition"])
        self.assertEqual(response_body, b"%PDF-data")
        self.assertEqual(missing_response.status_code, 404)

    @patch("home.drive_storage.urlopen")
    @patch("home.drive_storage._list_files")
    def test_drive_file_forwards_range_requests(
        self,
        list_files,
        urlopen,
    ):
        list_files.return_value = {"files": [{
            "id": "file-id",
            "name": "Large PDF.pdf",
            "mimeType": "application/pdf",
        }]}
        upstream = urlopen.return_value
        upstream.headers = {
            "Content-Range": "bytes 0-7/100",
            "Content-Length": "8",
            "Accept-Ranges": "bytes",
        }
        upstream.getcode.return_value = 206
        upstream.read.side_effect = [b"%PDF-data", b""]

        with self.settings(
            GOOGLE_DRIVE_API_KEY="test-key",
            GOOGLE_DRIVE_STORAGE_FOLDER_ID="range-root-id",
        ):
            response = self.client.get(
                reverse(
                    "drive_file",
                    kwargs={"relative_path": "storage/Large PDF.pdf"},
                ),
                HTTP_RANGE="bytes=0-7",
            )
            response_body = b"".join(response.streaming_content)

        request_headers = {
            name.lower(): value
            for name, value in urlopen.call_args[0][0].headers.items()
        }
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response["Content-Range"], "bytes 0-7/100")
        self.assertEqual(response_body, b"%PDF-data")
        self.assertEqual(request_headers["range"], "bytes=0-7")

    @patch("home.drive_storage._list_files")
    def test_nested_pyq_page_lists_only_the_selected_subject(self, list_files):
        folders = {
            "nested-root-id": [{
                "id": "pyqs-id",
                "name": "pyqs",
                "mimeType": drive_storage.DRIVE_FOLDER_MIME_TYPE,
            }],
            "pyqs-id": [{
                "id": "endsem-id",
                "name": "endsem",
                "mimeType": drive_storage.DRIVE_FOLDER_MIME_TYPE,
            }],
            "endsem-id": [{
                "id": "odd-id",
                "name": "odd",
                "mimeType": drive_storage.DRIVE_FOLDER_MIME_TYPE,
            }],
            "odd-id": [
                {
                    "id": "mac01-id",
                    "name": "MAC01",
                    "mimeType": drive_storage.DRIVE_FOLDER_MIME_TYPE,
                },
                {
                    "id": "csc01-id",
                    "name": "CSC01",
                    "mimeType": drive_storage.DRIVE_FOLDER_MIME_TYPE,
                },
            ],
            "mac01-id": [{
                "id": "mac01-file",
                "name": "2025_MAC01_ODD.pdf",
                "mimeType": "application/pdf",
            }],
        }
        list_files.side_effect = lambda folder_id, page_token=None: {
            "files": folders[folder_id]
        }

        with self.settings(
            GOOGLE_DRIVE_API_KEY="test-key",
            GOOGLE_DRIVE_STORAGE_FOLDER_ID="nested-root-id",
        ):
            response = self.client.get("/year/1/sem1/MAC01/PYQs/end/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["subject_pdfs"],
            {"MAC01": ["2025_MAC01_ODD.pdf"]},
        )
        self.assertEqual(list_files.call_count, 5)
