"""Paso 4 · Flujos principales: alta de paciente, notas y expediente.

Cada prueba lleva la clave del hallazgo de docs/ANALISIS_SISTEMA.md (§12) que evita que vuelva.
"""
import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from patients.constants import MEDICAL_HISTORY_QUESTIONS
from patients.models import Note, Patient
from patients.tests.factories import PASSWORD, make_psychologist, make_record

TEMP_MEDIA = tempfile.mkdtemp(prefix='sf-test-media-')


def management(prefix, total, initial=0):
    return {
        f'{prefix}-TOTAL_FORMS': str(total), f'{prefix}-INITIAL_FORMS': str(initial),
        f'{prefix}-MIN_NUM_FORMS': '0', f'{prefix}-MAX_NUM_FORMS': '1000',
    }


class LoggedInTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_psychologist('Ana')

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.client.login(username=self.user.email, password=PASSWORD)

    def messages_of(self, response):
        return [str(m) for m in response.context['messages']]


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class PatientCreationTests(LoggedInTestCase):
    """T2: el alta estaba bloqueada (faltaban addParent/addSibling y no se veían los errores)."""

    def test_minimal_patient_is_created(self):
        response = self.client.post(reverse('patient_create'), {
            'first_name': 'Mariana', 'last_name': 'López', 'birth_date': '2014-03-02', 'gender': 'F',
            'phone': '81 1234 5678',
        }, follow=True)
        patient = Patient.objects.get()
        self.assertRedirects(response, reverse('patient_detail', args=[patient.pk]))
        self.assertEqual(patient.psychologist, self.user)
        self.assertEqual(patient.phone, '81 1234 5678')
        self.assertIn('Paciente agregado. Completa su historial y familia cuando puedas.', self.messages_of(response))

    def test_family_is_not_required(self):
        """Antes se exigía al menos un padre o tutor para poder guardar."""
        self.client.post(reverse('patient_create'), {
            'first_name': 'Diego', 'last_name': 'Salas', 'birth_date': '2010-07-19', 'gender': 'M',
        })
        self.assertEqual(Patient.objects.count(), 1)

    def test_validation_errors_are_shown(self):
        response = self.client.post(reverse('patient_create'), {'last_name': 'López', 'birth_date': '2999-01-01'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Patient.objects.count(), 0)
        self.assertContains(response, 'data-error-summary')
        self.assertContains(response, 'La fecha de nacimiento no puede ser futura.')
        self.assertEqual({e['id'] for e in response.context['error_list']},
                         {'id_first_name', 'id_birth_date', 'id_gender'})

    def test_family_formsets_add_edit_and_remove_one_by_one(self):
        """Familiares con formsets: se agregan, editan y quitan uno por uno (T9, T10)."""
        patient = Patient.objects.create(psychologist=self.user, first_name='Ana', last_name='Núñez',
                                         birth_date='2015-04-02', gender='F')
        url = reverse('patient_edit', args=[patient.pk]) + '?seccion=familia'
        self.client.post(url, {
            **management('parents', 1), **management('siblings', 2), **management('household', 0),
            'parents-0-name': 'Rosa Díaz',  # sin fecha: antes causaba un error 500 (T10)
            'siblings-0-name': 'Luis', 'siblings-1-name': 'Pablo', 'siblings-1-has_addictions': 'on',
        })
        siblings = {s.name: s.has_addictions for s in patient.siblings.all()}
        self.assertEqual(siblings, {'Luis': False, 'Pablo': True})  # T9: cada checkbox con su hermano
        self.assertIsNone(patient.parents.get().birth_date)

        parent = patient.parents.get()
        luis, pablo = patient.siblings.get(name='Luis'), patient.siblings.get(name='Pablo')
        self.client.post(url, {
            **management('parents', 1, 1), **management('siblings', 2, 2), **management('household', 0),
            'parents-0-id': parent.pk, 'parents-0-patient': patient.pk, 'parents-0-name': 'Rosa Díaz Pérez',
            'siblings-0-id': luis.pk, 'siblings-0-patient': patient.pk, 'siblings-0-name': 'Luis',
            'siblings-1-id': pablo.pk, 'siblings-1-patient': patient.pk, 'siblings-1-name': 'Pablo',
            'siblings-1-DELETE': 'on',
        })
        # T10: se edita en su lugar (mismo id), no se borra y recrea.
        self.assertEqual(patient.parents.get().pk, parent.pk)
        self.assertEqual(patient.parents.get().name, 'Rosa Díaz Pérez')
        self.assertEqual(list(patient.siblings.values_list('name', flat=True)), ['Luis'])

    def test_invalid_family_member_saves_nothing(self):
        patient = Patient.objects.create(psychologist=self.user, first_name='Ana', last_name='Núñez',
                                         birth_date='2015-04-02', gender='F')
        response = self.client.post(reverse('patient_edit', args=[patient.pk]) + '?seccion=familia', {
            **management('parents', 1), **management('siblings', 0), **management('household', 1),
            'parents-0-name': 'Rosa', 'parents-0-birth_date': '2999-01-01', 'household-0-name': 'Abuela',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'La fecha no puede ser futura.')
        self.assertFalse(patient.parents.exists())
        self.assertFalse(patient.household_members.exists())


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class NoteTests(LoggedInTestCase):
    def setUp(self):
        super().setUp()
        self.patient = Patient.objects.create(psychologist=self.user, first_name='Ana', last_name='Núñez',
                                              birth_date='2015-04-02', gender='F')

    def test_new_note_page_opens(self):
        """T4: la página de nueva nota caía con NoReverseMatch."""
        response = self.client.get(reverse('note_create', args=[self.patient.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('patient_detail', args=[self.patient.pk]) + '?seccion=notas')

    def test_note_is_saved_once_with_success_message(self):
        """T13 (una sola vez) y T14 (el mensaje se ve)."""
        response = self.client.post(reverse('note_create', args=[self.patient.pk]), {
            'session_date': '2026-12-10', 'duration_minutes': '50', 'content': 'Refiere que duerme mejor.',
        }, follow=True)
        self.assertEqual(Note.objects.count(), 1)
        self.assertEqual(Note.objects.get().history.count(), 1)  # un solo guardado
        self.assertIn('Nota guardada.', self.messages_of(response))
        self.assertContains(response, 'Nota guardada.')  # el layout pinta los mensajes

    def test_flash_message_has_no_clinical_data(self):
        response = self.client.post(reverse('note_create', args=[self.patient.pk]), {
            'session_date': '2026-12-10', 'content': 'Contenido confidencial.',
        }, follow=True)
        for message in self.messages_of(response):
            self.assertNotIn('Ana', message)
            self.assertNotIn('confidencial', message)

    def test_empty_note_shows_error(self):
        response = self.client.post(reverse('note_create', args=[self.patient.pk]),
                                    {'session_date': '2026-12-10', 'content': '   '})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'La nota está vacía.')
        self.assertEqual(Note.objects.count(), 0)

    def test_note_with_only_an_image_is_saved_and_shown(self):
        response = self.client.post(reverse('note_create', args=[self.patient.pk]), {
            'session_date': '2026-12-10', 'content': '', 'image': self.image(),
        }, follow=True)
        self.assertIn('Nota guardada.', self.messages_of(response))
        note = Note.objects.get()
        self.assertEqual(note.content, '')
        self.assertTrue(note.image)
        for url in (reverse('patient_detail', args=[self.patient.pk]),
                    reverse('patient_detail', args=[self.patient.pk]) + '?seccion=notas'):
            self.assertContains(self.client.get(url), 'Nota sin texto, solo imagen.')
        self.assertContains(self.client.get(reverse('note_detail', args=[note.pk])), 'Imagen adjunta a la nota')

        # Al editar cuenta la imagen ya guardada, pero no se puede dejar la nota sin nada.
        edit = reverse('note_edit', args=[note.pk])
        self.assertEqual(self.client.post(edit, {'session_date': '2026-12-11', 'content': ''}).status_code, 302)
        response = self.client.post(edit, {'session_date': '2026-12-11', 'content': '', 'remove_image': 'on'})
        self.assertContains(response, 'La nota está vacía.')
        note.refresh_from_db()
        self.assertTrue(note.image)

    def test_image_and_text_are_shown_side_by_side(self):
        """El texto leído de la imagen va en la misma nota; al leerla, imagen y texto quedan juntos."""
        self.client.post(reverse('note_create', args=[self.patient.pk]), {
            'session_date': '2026-12-10', 'content': 'Durmió mejor esta semana.', 'image': self.image()})
        note = Note.objects.get()
        detail = self.client.get(reverse('note_detail', args=[note.pk]))
        self.assertContains(detail, 'image-transcription--paired')
        self.assertContains(detail, 'Durmió mejor esta semana.')
        # Sin imagen, la nota conserva su columna de lectura.
        note.image = None
        note.save()
        self.assertNotContains(self.client.get(reverse('note_detail', args=[note.pk])), 'image-transcription')

    def test_rejected_image_shows_only_its_own_error(self):
        response = self.client.post(reverse('note_create', args=[self.patient.pk]), {
            'session_date': '2026-12-10', 'content': '',
            'image': SimpleUploadedFile('nota.png', b'no es una imagen', 'image/png'),
        })
        self.assertIn('image', response.context['form'].errors)
        self.assertNotIn('content', response.context['form'].errors)
        self.assertEqual(Note.objects.count(), 0)

    @staticmethod
    def image():
        buffer = io.BytesIO()
        Image.new('RGB', (4, 4), 'white').save(buffer, 'PNG')
        return SimpleUploadedFile('nota.png', buffer.getvalue(), 'image/png')

    def test_edit_archive_and_restore(self):
        note = Note.objects.create(patient=self.patient, content='Primera versión.')
        self.client.post(reverse('note_edit', args=[note.pk]),
                         {'session_date': '2026-12-10', 'content': 'Segunda versión.'})
        self.client.post(reverse('note_archive', args=[note.pk]))
        self.client.post(reverse('note_restore', args=[note.pk]))
        note.refresh_from_db()
        self.assertEqual(note.content, 'Segunda versión.')
        self.assertFalse(note.is_archived)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class RecordTests(LoggedInTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.record = make_record(cls.user, first_name='Mariana')

    def url(self, tab=''):
        return reverse('patient_detail', args=[self.record['patient'].pk]) + (f'?seccion={tab}' if tab else '')

    def test_patient_name_is_shown(self):
        """T6: get_full_name no existe en Patient y el nombre salía vacío."""
        response = self.client.get(self.url())
        self.assertContains(response, 'Mariana Ejemplo')
        self.assertNotContains(response, '<title>Mariana')  # el nombre nunca va en el título

    def test_notes_are_shown(self):
        """T5: el expediente leía handwritten_notes / corrected_text y siempre salía vacío."""
        response = self.client.get(self.url('notas'))
        self.assertContains(response, 'Nota confidencial de prueba.')
        self.assertNotContains(response, 'Nota archivada de prueba.')
        self.assertContains(self.client.get(self.url('notas') + '&archivadas=1'), 'Nota archivada de prueba.')

    def test_all_nine_medical_questions_are_shown(self):
        """T3: medical_questions nunca llegaba al contexto."""
        self.assertEqual(len(MEDICAL_HISTORY_QUESTIONS), 9)
        for url in [self.url('historial'),
                    reverse('patient_edit', args=[self.record['patient'].pk]) + '?seccion=historial']:
            response = self.client.get(url)
            for question in MEDICAL_HISTORY_QUESTIONS:
                with self.subTest(url=url, question=question['id']):
                    self.assertContains(response, question['text'])

    def test_medical_history_can_be_saved_partially(self):
        patient = Patient.objects.create(psychologist=self.user, first_name='Diego', last_name='Salas',
                                         birth_date='2010-07-19', gender='M')
        self.client.post(reverse('patient_edit', args=[patient.pk]) + '?seccion=historial',
                         {'asthma_allergies': 'A', 'frequent_colds': 'P'})
        history = Patient.objects.get(pk=patient.pk).medical_history
        self.assertEqual((history.asthma_allergies, history.frequent_colds, history.epilepsy_seizures), ('A', 'P', ''))

    def test_every_tab_renders(self):
        for tab in ['resumen', 'datos', 'historial', 'familia', 'notas']:
            with self.subTest(tab=tab):
                self.assertEqual(self.client.get(self.url(tab)).status_code, 200)
