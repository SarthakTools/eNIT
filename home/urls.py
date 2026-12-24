from django.contrib import admin
from django.urls import path, include
from . import views

urlpatterns = [
    path('drive-storage/<path:relative_path>', views.drive_file, name='drive_file'),
    path('admin/', admin.site.urls),
    path('', views.index, name="index"),
    # path('temp/', views.temp, name="temp"),
    path('year/<int:year>/', views.year, name="year"),
    path('year/<int:year>/sem<int:semester>/', views.semester, name="semester"),
    path('year/<int:year>/sem<int:semester>/<str:subject>/', views.subjects, name="subject"),
    path('year/<int:year>/sem<int:semester>/<str:subject>/exam/<str:exam_type>/', views.endMidSem, name="endMidSem"),
    path('year/<int:year>/sem<int:semester>/<str:subject>/<str:sub_details>/<str:exam_type>/', views.nested_pyq_exam, name="nested_pyq_exam"),
    path('year/<int:year>/sem<int:semester>/<str:subject>/books/', views.books, name="books"),
    path('year/<int:year>/sem<int:semester>/<str:subject>/others/', views.others, name="others"),
    path('year/<int:year>/sem<int:semester>/<str:subject>/notes/', views.notes, name="notes"),
    path('year/<int:year>/sem<int:semester>/<str:subject>/assignments/', views.assignments, name="assignments"),
    path('year/<int:year>/sem<int:semester>/<str:subject>/<str:sub_details>/', views.sub_details, name="sub_details"),
    path('year/<int:year>/sem<int:semester>/<str:subject>/<str:sub_details>/<str:sub_sub_details>/', views.sub_details, name="sub_details"),
]
