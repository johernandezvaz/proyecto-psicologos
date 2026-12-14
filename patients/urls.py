from django.urls import path
from patients.views import patient, notes

urlpatterns = [
    path('', patient.PatientListView.as_view(), name='patient_list'),
    path('create/', patient.PatientCreateView.as_view(), name='patient_create'),
    path('<int:pk>/', patient.PatientDetailView.as_view(), name='patient_detail'),
    path('<int:pk>/edit/', patient.PatientUpdateView.as_view(), name='patient_edit'),
    path('<int:pk>/archive/', patient.PatientArchiveView.as_view(), name='patient_archive'),
    path('<int:pk>/export/', patient.PatientExportView.as_view(), name='patient_export'),
    path('<int:pk>/history/<str:kind>/<int:history_id>/', patient.PatientHistoryImageView.as_view(),
         name='patient_history_image'),
    path('<int:pk>/restore/', patient.PatientRestoreView.as_view(), name='patient_restore'),
    # Rutas para notas
    path('<int:pk>/notes/', notes.NoteListView.as_view(), name='patient_notes'),
    path('<int:pk>/notes/create/', notes.NoteCreateView.as_view(), name='note_create'),
    path('notes/<int:pk>/', notes.NoteDetailView.as_view(), name='note_detail'),
    path('notes/<int:pk>/edit/', notes.NoteUpdateView.as_view(), name='note_edit'),
    path('notes/<int:pk>/archive/', notes.NoteArchiveView.as_view(), name='note_archive'),
    path('notes/<int:pk>/restore/', notes.NoteRestoreView.as_view(), name='note_restore'),
]