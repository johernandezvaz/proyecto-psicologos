from patients.views.patient import PatientListView, PatientCreateView, PatientDetailView, PatientUpdateView
from patients.views.notes import NoteListView, NoteCreateView, NoteUpdateView, NoteArchiveView, NoteRestoreView

__all__ = [
    'PatientListView', 'PatientCreateView', 'PatientDetailView', 'PatientUpdateView',
    'NoteListView', 'NoteCreateView', 'NoteUpdateView', 'NoteArchiveView', 'NoteRestoreView'
]
