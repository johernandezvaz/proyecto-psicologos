"""S2 · Aislamiento entre psicólogos.

La prueba más importante de la app: un psicólogo nunca puede ver ni modificar los pacientes,
el historial, la familia ni las notas de otro. Ni por la interfaz ni escribiendo URLs o
formularios a mano. Un registro ajeno debe responder 404, igual que uno que no existe.
"""
import shutil
import tempfile
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings
from django.urls import URLPattern, get_resolver, reverse

from patients.models import Note, Parent, Patient
from patients.permissions import PsychologistScopedMixin, owner_path, scope_to
from patients.tests.factories import PASSWORD, make_psychologist, make_record

TEMP_MEDIA = tempfile.mkdtemp(prefix='sf-test-media-')


def management(prefix, total, initial):
    return {
        f'{prefix}-TOTAL_FORMS': str(total), f'{prefix}-INITIAL_FORMS': str(initial),
        f'{prefix}-MIN_NUM_FORMS': '0', f'{prefix}-MAX_NUM_FORMS': '1000',
    }


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
@mock.patch('patients.services.word_cloud_service.WordCloudService')  # la nube de palabras no es parte de esta prueba
class IsolationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = make_psychologist('Ana')
        cls.beto = make_psychologist('Beto')
        cls.mine = make_record(cls.ana, first_name='Propia')
        cls.other = make_record(cls.beto, first_name='Ajena')

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.client.login(username=self.ana.email, password=PASSWORD)

    # ---------- Lectura ----------

    def test_patient_list_shows_only_own_patients(self, _cloud):
        response = self.client.get(reverse('patient_list'))
        self.assertContains(response, 'Propia')
        self.assertNotContains(response, 'Ajena')
        self.assertEqual(list(response.context['patients']), [self.mine['patient']])

    def test_search_does_not_reach_other_patients(self, _cloud):
        response = self.client.get(reverse('patient_list'), {'q': 'Ajena'})
        self.assertNotContains(response, 'Ajena Ejemplo')
        self.assertEqual(response.context['paginator'].count, 0)

    def test_dashboard_shows_only_own_data(self, _cloud):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.context['patient_count'], 1)
        self.assertNotContains(response, 'Ajena')
        self.assertNotIn(self.other['note'], list(response.context['recent_notes']))

    def test_other_record_is_404_on_every_tab(self, _cloud):
        url = reverse('patient_detail', args=[self.other['patient'].pk])
        for tab in ['', 'datos', 'historial', 'familia', 'notas']:
            with self.subTest(tab=tab):
                response = self.client.get(url, {'seccion': tab, 'archivadas': '1'})
                self.assertEqual(response.status_code, 404)
                self.assertNotContains(response, 'Nota confidencial', status_code=404)

    def test_other_patient_edit_pages_are_404(self, _cloud):
        url = reverse('patient_edit', args=[self.other['patient'].pk])
        for section in ['datos', 'historial', 'familia']:
            with self.subTest(section=section):
                self.assertEqual(self.client.get(url, {'seccion': section}).status_code, 404)

    def test_other_note_pages_are_404(self, _cloud):
        pk = self.other['patient'].pk
        note = self.other['note'].pk
        urls = [
            reverse('patient_notes', args=[pk]),
            reverse('note_create', args=[pk]),
            reverse('note_edit', args=[note]),
            reverse('note_archive', args=[note]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_own_pages_still_work(self, _cloud):
        """Control: el filtro no bloquea al dueño."""
        pk = self.mine['patient'].pk
        note = self.mine['note'].pk
        for url in [
            reverse('patient_detail', args=[pk]),
            reverse('patient_edit', args=[pk]) + '?seccion=familia',
            reverse('note_create', args=[pk]),
            reverse('note_edit', args=[note]),
            reverse('note_archive', args=[note]),
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    # ---------- Escritura ----------

    def test_cannot_edit_other_patient_data(self, _cloud):
        patient = self.other['patient']
        response = self.client.post(reverse('patient_edit', args=[patient.pk]), {
            'first_name': 'Cambiado', 'last_name': 'Ejemplo', 'birth_date': '2015-04-02', 'gender': 'F',
        })
        self.assertEqual(response.status_code, 404)
        patient.refresh_from_db()
        self.assertEqual(patient.first_name, 'Ajena')

    def test_cannot_edit_other_medical_history(self, _cloud):
        patient = self.other['patient']
        url = reverse('patient_edit', args=[patient.pk]) + '?seccion=historial'
        self.assertEqual(self.client.post(url, {'asthma_allergies': 'N'}).status_code, 404)
        patient.medical_history.refresh_from_db()
        self.assertEqual(patient.medical_history.asthma_allergies, 'A')

    def test_cannot_edit_or_delete_other_family(self, _cloud):
        patient = self.other['patient']
        parent = self.other['parent']
        data = {
            **management('parents', 1, 1), **management('siblings', 0, 0), **management('household', 0, 0),
            'parents-0-id': parent.pk, 'parents-0-patient': patient.pk,
            'parents-0-name': 'Cambiado', 'parents-0-DELETE': 'on',
        }
        url = reverse('patient_edit', args=[patient.pk]) + '?seccion=familia'
        self.assertEqual(self.client.post(url, data).status_code, 404)
        parent.refresh_from_db()
        self.assertEqual(parent.name, 'Madre de ejemplo')

    def test_cannot_hijack_other_family_member_through_own_patient(self, _cloud):
        """Enviar el id de un familiar ajeno dentro del formulario de un paciente propio no lo toca."""
        own = self.mine['patient']
        foreign_parent = self.other['parent']
        data = {
            **management('parents', 1, 1), **management('siblings', 0, 0), **management('household', 0, 0),
            'parents-0-id': foreign_parent.pk, 'parents-0-patient': own.pk, 'parents-0-name': 'Robado',
        }
        url = reverse('patient_edit', args=[own.pk]) + '?seccion=familia'
        before = Parent.objects.count()
        # El formset solo busca ids entre los familiares de `own`: el id ajeno se ignora sin tocar nada.
        self.client.post(url, data)
        foreign_parent.refresh_from_db()
        self.assertEqual(foreign_parent.name, 'Madre de ejemplo')
        self.assertEqual(foreign_parent.patient, self.other['patient'])
        self.assertEqual(Parent.objects.count(), before)
        self.assertFalse(Parent.objects.filter(name='Robado').exists())

    def test_cannot_create_note_for_other_patient(self, _cloud):
        before = Note.objects.count()
        response = self.client.post(
            reverse('note_create', args=[self.other['patient'].pk]),
            {'session_date': '2026-01-10', 'content': 'Intrusión'},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Note.objects.count(), before)

    def test_cannot_edit_other_note(self, _cloud):
        note = self.other['note']
        response = self.client.post(
            reverse('note_edit', args=[note.pk]),
            {'session_date': '2026-01-10', 'content': 'Cambiado'},
        )
        self.assertEqual(response.status_code, 404)
        note.refresh_from_db()
        self.assertEqual(note.content, 'Nota confidencial de prueba.')

    def test_cannot_archive_or_restore_other_notes(self, _cloud):
        active, archived = self.other['note'], self.other['archived']
        self.assertEqual(self.client.post(reverse('note_archive', args=[active.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('note_restore', args=[archived.pk])).status_code, 404)
        active.refresh_from_db()
        archived.refresh_from_db()
        self.assertFalse(active.is_archived)
        self.assertTrue(archived.is_archived)

    def test_new_patient_always_belongs_to_current_user(self, _cloud):
        """Aunque el formulario traiga otro psicólogo, el paciente queda a nombre de quien lo crea."""
        self.client.post(reverse('patient_create'), {
            'first_name': 'Nuevo', 'last_name': 'Ejemplo', 'birth_date': '2016-01-01', 'gender': 'M',
            'psychologist': self.beto.pk,
        })
        self.assertEqual(Patient.objects.get(first_name='Nuevo').psychologist, self.ana)


class AnonymousAccessTests(TestCase):
    """Sin sesión, ninguna pantalla clínica responde con datos: todas llevan al login."""

    @classmethod
    def setUpTestData(cls):
        cls.record = make_record(make_psychologist('Ana'))

    def test_every_clinical_url_redirects_to_login(self):
        pk = self.record['patient'].pk
        note = self.record['note'].pk
        urls = [
            reverse('dashboard'),
            reverse('patient_list'), reverse('patient_create'),
            reverse('patient_detail', args=[pk]), reverse('patient_edit', args=[pk]),
            reverse('patient_notes', args=[pk]), reverse('note_create', args=[pk]),
            reverse('note_edit', args=[note]), reverse('note_archive', args=[note]),
        ]
        login = reverse('login')
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response['Location'].startswith(login))

    def test_anonymous_post_changes_nothing(self):
        note = self.record['archived']
        response = self.client.post(reverse('note_restore', args=[note.pk]))
        self.assertEqual(response.status_code, 302)
        note.refresh_from_db()
        self.assertTrue(note.is_archived)


class ScopingContractTests(TestCase):
    """Garantías estructurales: que una vista nueva no se salte el filtro por descuido."""

    def test_every_patients_view_uses_the_scoping_mixin(self):
        resolver = get_resolver()
        views = []

        def collect(patterns):
            for entry in patterns:
                if isinstance(entry, URLPattern):
                    view_class = getattr(entry.callback, 'view_class', None)
                    if view_class and view_class.__module__.startswith('patients.'):
                        views.append(view_class)
                else:
                    collect(entry.url_patterns)

        collect(resolver.url_patterns)
        self.assertGreaterEqual(len(views), 9)
        for view_class in views:
            with self.subTest(view=view_class.__name__):
                self.assertTrue(
                    issubclass(view_class, PsychologistScopedMixin),
                    f'{view_class.__name__} debe heredar de PsychologistScopedMixin.',
                )

    def test_model_without_declared_owner_fails_loudly(self):
        from accounts.models import Psychologist
        with self.assertRaises(ImproperlyConfigured):
            owner_path(Psychologist)

    def test_scope_to_anonymous_returns_nothing(self):
        from django.contrib.auth.models import AnonymousUser
        make_record(make_psychologist('Ana'))
        self.assertFalse(scope_to(AnonymousUser(), Patient.objects.all()).exists())
