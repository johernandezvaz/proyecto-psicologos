from django.urls import path
from patients.views import analysis, notes, patient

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
    path('<int:pk>/analysis/ignore/', analysis.IgnoreTermView.as_view(), name='analysis_ignore_term'),
    # Perfil › Análisis: temas y términos ignorados del psicólogo
    path('analysis/', analysis.AnalysisSettingsView.as_view(), name='analysis_settings'),
    path('analysis/themes/create/', analysis.ThemeCreateView.as_view(), name='theme_create'),
    path('analysis/themes/<int:pk>/edit/', analysis.ThemeUpdateView.as_view(), name='theme_edit'),
    path('analysis/themes/<int:pk>/delete/', analysis.ThemeDeleteView.as_view(), name='theme_delete'),
    path('analysis/ignored/<int:pk>/restore/', analysis.IgnoredTermRestoreView.as_view(),
         name='ignored_term_restore'),
    # Rutas para notas
    path('<int:pk>/notes/', notes.NoteListView.as_view(), name='patient_notes'),
    path('<int:pk>/notes/create/', notes.NoteCreateView.as_view(), name='note_create'),
    path('notes/<int:pk>/', notes.NoteDetailView.as_view(), name='note_detail'),
    path('notes/<int:pk>/edit/', notes.NoteUpdateView.as_view(), name='note_edit'),
    path('notes/<int:pk>/archive/', notes.NoteArchiveView.as_view(), name='note_archive'),
    path('notes/<int:pk>/restore/', notes.NoteRestoreView.as_view(), name='note_restore'),
]