"""U2: pestaña Notas con paginación de 10, búsqueda por texto (POST) y rango de fechas."""
from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse

from patients.models import AccessLog, Note
from patients.tests.factories import make_psychologist, make_record


class NotesTabTests(TestCase):
    def setUp(self):
        self.ana = make_psychologist('Ana')
        self.record = make_record(self.ana, 'Propia')
        self.patient = self.record['patient']
        self.url = reverse('patient_detail', args=[self.patient.pk]) + '?seccion=notas'
        self.client.force_login(self.ana)

    def add_notes(self, count, start=date(2026, 1, 1), content='Sesión de seguimiento {}.'):
        for i in range(count):
            Note.objects.create(patient=self.patient, session_date=start + timedelta(days=i),
                                content=content.format(i))

    def test_paginates_by_ten(self):
        self.add_notes(14)  # + 1 de make_record = 15 activas
        first = self.client.get(self.url)
        self.assertEqual(len(first.context['notes']), 10)
        self.assertEqual(first.context['notes_page'].paginator.num_pages, 2)
        second = self.client.get(self.url + '&pagina=2')
        self.assertEqual(len(second.context['notes']), 5)

    def test_text_search_ignores_accents_and_case_and_stays_out_of_url_and_title(self):
        Note.objects.create(patient=self.patient, content='Habló de su ANSIEDAD en la escuela.')
        Note.objects.create(patient=self.patient, content='Trabajamos la respiración.')
        response = self.client.post(self.url, {'q': 'ansiedad ESCUELA'})
        self.assertEqual([n.content for n in response.context['notes']], ['Habló de su ANSIEDAD en la escuela.'])
        self.assertContains(response, '<title>Expediente · SigmundFiles</title>', html=False)
        self.assertNotIn('ansiedad', response.request['QUERY_STRING'].lower())
        response = self.client.post(self.url, {'q': 'respiracion'})
        self.assertEqual(len(response.context['notes']), 1)

    def test_search_in_query_string_is_ignored(self):
        response = self.client.get(self.url + '&q=nadacoincide')
        self.assertEqual(len(response.context['notes']), 1)

    def test_date_range(self):
        self.add_notes(5, start=date(2026, 3, 1))
        response = self.client.get(self.url + '&desde=2026-03-02&hasta=2026-03-03')
        self.assertEqual(sorted(n.session_date for n in response.context['notes']),
                         [date(2026, 3, 2), date(2026, 3, 3)])
        self.assertContains(response, '2 notas encontradas')

    def test_inverted_range_shows_error(self):
        response = self.client.get(self.url + '&desde=2026-03-05&hasta=2026-03-01')
        self.assertContains(response, 'La fecha final es anterior a la inicial.')

    def test_text_search_paginates_with_post(self):
        self.add_notes(12, content='Tema recurrente {}.')
        response = self.client.post(self.url, {'q': 'recurrente', 'pagina': '2'})
        self.assertEqual(len(response.context['notes']), 2)
        self.assertContains(response, 'name="pagina" value="1"')

    def test_archived_notes_can_be_filtered_too(self):
        response = self.client.post(self.url + '&archivadas=1', {'q': 'archivada'})
        self.assertEqual(list(response.context['notes']), [self.record['archived']])

    def test_preview_is_truncated(self):
        Note.objects.create(patient=self.patient, content='x' * 2000)
        response = self.client.get(self.url)
        self.assertNotContains(response, 'x' * 700)

    def test_search_post_is_logged_and_isolated(self):
        self.client.post(self.url, {'q': 'nota'})
        self.assertTrue(AccessLog.objects.filter(action=AccessLog.VIEW).exists())
        self.client.force_login(make_psychologist('Beto'))
        self.assertEqual(self.client.post(self.url, {'q': 'nota'}).status_code, 404)

    def test_post_outside_notes_tab_redirects(self):
        url = reverse('patient_detail', args=[self.patient.pk]) + '?seccion=datos'
        self.assertEqual(self.client.post(url, {'q': 'x'}).status_code, 302)
