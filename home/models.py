from django.db import models

# class Year(models.Model):
#     name = models.CharField(max_length=50)  # e.g., "1st Year", "2nd Year"

#     def __str__(self):
#         return self.name

# class Semester(models.Model):
#     year = models.ForeignKey(Year, on_delete=models.CASCADE, related_name='semesters')
#     name = models.CharField(max_length=50)  # e.g., "Semester 1", "Semester 2"

#     def __str__(self):
#         return f"{self.year.name} - {self.name}"

# class Subject(models.Model):
#     semester = models.ForeignKey(Semester, on_delete=models.CASCADE, related_name='subjects')
#     name = models.CharField(max_length=100)  # e.g., "Data Structures"
#     code = models.CharField(max_length=20, blank=True)

#     def __str__(self):
#         return self.name

# class StudyMaterial(models.Model):
#     subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='materials')
#     title = models.CharField(max_length=200)
#     pdf_file = models.FileField(upload_to='pdfs/%Y/%m/')
#     uploaded_at = models.DateTimeField(auto_now_add=True)

#     def __str__(self):
#         return self.title
